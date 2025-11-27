from django.test import TestCase
from .scoring import compute_urgency, compute_effort_score, build_graph, detect_cycles, compute_scores_for_tasks
from datetime import datetime, timedelta, timezone
import json

class ScoringTests(TestCase):
    def test_urgency_past_and_future(self):
        now = datetime.now(timezone.utc)
        past = now - timedelta(days=5)
        future = now + timedelta(days=10)
        up, notep = compute_urgency(past, now)
        uf, notef = compute_urgency(future, now)
        self.assertTrue(up >= 0.0 and up <= 1.0)
        self.assertTrue(uf >= 0.0 and uf <= 1.0)
        # past due should be >= future (since past is more urgent)
        self.assertTrue(up >= uf)

    def test_effort_inversion(self):
        small, _ = compute_effort_score(1)
        big, _ = compute_effort_score(8)
        self.assertTrue(small > big)  # 1h should score higher (quick win)

    def test_cycle_detection_and_dependency_score(self):
        tasks = [
            {"id": "A", "title": "A", "dependencies": ["C"]},
            {"id": "B", "title": "B", "dependencies": ["A"]},
            {"id": "C", "title": "C", "dependencies": ["B"]},
        ]
        nodes, adj = build_graph(tasks)
        cycles, nodes_in_cycles = detect_cycles(nodes, adj)
        self.assertTrue(len(cycles) >= 1)
        # compute_scores_for_tasks should include cycles info in meta
        scored, meta = compute_scores_for_tasks(tasks)
        self.assertIn("circular_dependencies", meta)
        self.assertTrue(len(meta["circular_dependencies"]) >= 1)
