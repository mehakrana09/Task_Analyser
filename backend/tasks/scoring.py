from datetime import datetime, timedelta, timezone
import math
from collections import defaultdict, deque

TODAY = lambda: datetime.now(timezone.utc)

# Default weight presets
STRATEGIES = {
    "smart_balance": {"wU": 0.35, "wI": 0.35, "wE": 0.15, "wD": 0.15},
    "fastest_wins": {"wU": 0.1, "wI": 0.2, "wE": 0.6, "wD": 0.1},
    "high_impact": {"wU": 0.15, "wI": 0.7, "wE": 0.1, "wD": 0.05},
    "deadline_driven": {"wU": 0.7, "wI": 0.2, "wE": 0.0, "wD": 0.1},
}

MAX_HORIZON_DAYS = 30.0  # horizon for urgency scaling

def normalize_importance(importance):
    if importance is None:
        importance = 5
    # importance is 1-10 -> map to 0-1
    return max(0.0, min(1.0, (importance - 1) / 9.0))

def compute_urgency(due_dt, now=None, max_horizon_days=MAX_HORIZON_DAYS):
    now = now or TODAY()
    if not due_dt:
        # no due date -> low urgency
        return 0.0, "no due date"
    # ensure timezone-aware
    if due_dt.tzinfo is None:
        due_dt = due_dt.replace(tzinfo=timezone.utc)
    days = (due_dt - now).total_seconds() / 86400.0
    if days < 0:
        # past due: boost urgency; past-due by n days -> urgency > 1 up to +1
        boost = min(abs(days) / max_horizon_days, 1.0)
        val = 1.0 + boost
        explanation = f"past due by {int(abs(days))} days"
    else:
        # closer due date -> higher urgency
        ratio = max(0.0, 1.0 - (days / max_horizon_days))
        val = ratio
        explanation = f"due in {int(math.ceil(days))} days"
    # clamp to [0,1] (we will allow internal >1 but clamp for score)
    val_clamped = max(0.0, min(1.0, val))
    return val_clamped, explanation

def compute_effort_score(estimated_hours):
    if estimated_hours is None:
        estimated_hours = 2.0
        note = "no estimate, assumed 2h"
    else:
        note = f"estimated {estimated_hours}h"
    # inverse mapping: smaller hours -> higher score
    # use a smooth inverse using log to avoid harsh drops
    try:
        val = 1.0 / (1.0 + math.log1p(estimated_hours))
    except Exception:
        val = 0.5
    # normalize val to [0,1] — theoretical max is 1/(1+0)=1
    val_clamped = max(0.0, min(1.0, val))
    return val_clamped, note

def build_graph(tasks):
    """
    Build adjacency list for dependency graph.
    Interpret 'dependencies' as: task A lists B in dependencies -> A depends on B.
    For scoring of "blockers", we want edges B -> A (B blocks A), so that number of reachable
    nodes from B equals how many tasks B blocks (transitively).
    Returns:
      nodes: set of task ids
      adjacency: dict {node: [neighbors]}
    """
    nodes = set()
    adj = defaultdict(list)
    # assume each task has 'id' (if not, assign temporary)
    id_lookup = {}
    for t in tasks:
        tid = t.get("id") or t.get("title")
        id_lookup[tid] = t
        nodes.add(tid)
    for t in tasks:
        tid = t.get("id") or t.get("title")
        deps = t.get("dependencies") or []
        # A depends on B -> edge B -> A
        for d in deps:
            if d not in nodes:
                # It's okay: missing dependency refers to non-present task; ignore but note
                continue
            adj[d].append(tid)
    return nodes, adj

def detect_cycles(nodes, adj):
    """
    Detect cycles using DFS coloring.
    Returns list of cycles (each cycle is a list of nodes) and a set of nodes in any cycle.
    """
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {n: WHITE for n in nodes}
    parent = {}
    cycles = []
    nodes_in_cycles = set()

    def dfs(u):
        color[u] = GRAY
        for v in adj.get(u, []):
            if color[v] == WHITE:
                parent[v] = u
                dfs(v)
            elif color[v] == GRAY:
                # found cycle, recover path
                cycle = [v]
                cur = u
                while cur != v and cur in parent:
                    cycle.append(cur)
                    cur = parent[cur]
                cycle.append(v)
                cycle.reverse()
                cycles.append(cycle)
                nodes_in_cycles.update(cycle)
        color[u] = BLACK

    for n in nodes:
        if color[n] == WHITE:
            parent.clear()
            dfs(n)

    return cycles, nodes_in_cycles

def compute_blocker_scores(nodes, adj):
    """
    For each node, compute how many nodes it (transitively) reaches (i.e., how many tasks it blocks).
    Return dict {node: normalized_score_in_0_1}
    """
    # BFS/DFS from each node to count reachable nodes
    reach_counts = {}
    max_count = 0
    for n in nodes:
        visited = set()
        q = deque([n])
        while q:
            cur = q.popleft()
            for nb in adj.get(cur, []):
                if nb not in visited and nb != n:
                    visited.add(nb)
                    q.append(nb)
        count = len(visited)
        reach_counts[n] = count
        if count > max_count:
            max_count = count
    # normalize
    scores = {}
    for n, c in reach_counts.items():
        scores[n] = (c / max_count) if max_count > 0 else 0.0
    return scores

def compute_scores_for_tasks(raw_tasks, strategy="smart_balance", weights=None):
    """
    raw_tasks: list of dicts representing tasks with fields:
      id, title, due_date (datetime or None), estimated_hours, importance, dependencies (list)
    strategy: key into STRATEGIES (or custom weights passed in)
    weights: optional dict with wU,wI,wE,wD floats summing to ~1
    Returns:
      tasks_out: list of dicts: {id, title, score(0-100), priority(str), explanation(str), components: {...}}
      meta: {strategy, circular_dependencies: [...], notes: [...]}
    """
    now = TODAY()
    # Normalize / select weights
    if weights:
        # allow callers to pass partial or un-normalized weights;
        # we clamp to >=0 and normalize to sum ~= 1.0
        raw_w = {
            "wU": float(weights.get("wU", 0.0) or 0.0),
            "wI": float(weights.get("wI", 0.0) or 0.0),
            "wE": float(weights.get("wE", 0.0) or 0.0),
            "wD": float(weights.get("wD", 0.0) or 0.0),
        }
        total = sum(max(0.0, v) for v in raw_w.values())
        if total > 0:
            w = {k: max(0.0, v) / total for k, v in raw_w.items()}
        else:
            # fall back to strategy defaults if custom weights are all zero/invalid
            w = STRATEGIES.get(strategy, STRATEGIES["smart_balance"])
    else:
        w = STRATEGIES.get(strategy, STRATEGIES["smart_balance"])

    # Build graph based on dependencies
    nodes, adj = build_graph(raw_tasks)
    cycles, nodes_in_cycles = detect_cycles(nodes, adj)
    blocker_scores = compute_blocker_scores(nodes, adj)

    tasks_out = []
    notes = []
    max_raw_score = 0.0
    # compute per-task components
    for t in raw_tasks:
        tid = t.get("id") or t.get("title")
        title = t.get("title") or tid
        due_dt = t.get("due_date")
        est = t.get("estimated_hours")
        imp = t.get("importance")
        deps = t.get("dependencies") or []

        # component scores
        U, u_note = compute_urgency(due_dt, now)
        I = normalize_importance(imp)
        E, e_note = compute_effort_score(est)
        D = blocker_scores.get(tid, 0.0)

        if tid in nodes_in_cycles:
            # flag: in cycle — for safety, avoid giving dependency bonus
            D = 0.0
            notes.append(f"Task {tid} is in a circular dependency; dependency score set to 0")

        raw_score = w.get("wU", 0) * U + w.get("wI", 0) * I + w.get("wE", 0) * E + w.get("wD", 0) * D
        # clamp 0..1
        raw_score = max(0.0, min(1.0, raw_score))
        if raw_score > max_raw_score:
            max_raw_score = raw_score

        explanation_components = []
        explanation_components.append(u_note)
        explanation_components.append(e_note)
        if imp is None:
            explanation_components.append("importance missing -> default 5")
        else:
            explanation_components.append(f"importance {imp}/10")

        if deps:
            explanation_components.append(f"{len(deps)} explicit dependencies")
        else:
            explanation_components.append("no dependencies")

        tasks_out.append({
            "id": tid,
            "title": title,
            "components": {"U": U, "I": I, "E": E, "D": D},
            "raw_score": raw_score,
            "explanation": "; ".join(explanation_components),
        })

    # scale raw_score to 0-100
    for t in tasks_out:
        t["score"] = round(t["raw_score"] * 100.0, 2)
        # priority label
        if t["score"] >= 80:
            p = "High"
        elif t["score"] >= 60:
            p = "Medium"
        else:
            p = "Low"
        t["priority"] = p
        # remove raw_score if you prefer, keep for debugging
    # sort
    tasks_sorted = sorted(tasks_out, key=lambda x: x["score"], reverse=True)

    meta = {
        "strategy": strategy,
        "weights": w,
        "circular_dependencies": cycles,
        "notes": notes,
        "generated_at": now.isoformat(),
    }
    return tasks_sorted, meta
