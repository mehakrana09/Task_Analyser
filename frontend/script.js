

const API_BASE = "http://127.0.0.1:8000/api/tasks";
const analyzeBtn = document.getElementById("analyze-btn");
const suggestBtn = document.getElementById("suggest-btn");
const addTaskBtn = document.getElementById("add-task-btn");
const clearListBtn = document.getElementById("clear-list-btn");

const titleInput = document.getElementById("title");
const dueInput = document.getElementById("due_date");
const hoursInput = document.getElementById("estimated_hours");
const importanceInput = document.getElementById("importance");
const depsInput = document.getElementById("dependencies");

const bulkInput = document.getElementById("bulk-input");
const useBulk = document.getElementById("use-bulk");
const strategyEl = document.getElementById("strategy");

const taskListEl = document.getElementById("task-list");
const taskCountEl = document.getElementById("task-count");
const cardsViewEl = document.getElementById("cardsView");
const matrixViewEl = document.getElementById("matrixView");
const resultsEl = document.getElementById("results"); // still used for cards
const rawEl = document.getElementById("raw-response");
const noResultsEl = document.getElementById("no-results");
const summaryEl = document.getElementById("summary");

const viewCardsBtn = document.getElementById("viewCardsBtn");
const viewMatrixBtn = document.getElementById("viewMatrixBtn");
const viewModeLabel = document.getElementById("viewModeLabel");

const themeToggle = document.getElementById("themeToggle");
const themeLabel = document.getElementById("themeLabel");

// Theme code (persisted)
const THEME_KEY = "sta_theme";
function applyTheme(theme){
  if (theme === "light"){
    document.documentElement.classList.add("light");
    themeToggle.checked = true;
    themeLabel.textContent = "Light";
  } else {
    document.documentElement.classList.remove("light");
    themeToggle.checked = false;
    themeLabel.textContent = "Dark";
  }
  localStorage.setItem(THEME_KEY, theme);
}
themeToggle.addEventListener("change", () => {
  applyTheme(themeToggle.checked ? "light" : "dark");
});
applyTheme(localStorage.getItem(THEME_KEY) || "dark");

// Tasks queue
let localTasks = [];
function genId(){ return 't_' + Math.random().toString(36).slice(2,9); }
function formatDate(iso){ if(!iso) return "No due date"; try{ return new Date(iso).toLocaleString(); } catch(e){ return iso; } }
function round(n){ return (typeof n === 'number' ? Math.round(n*100)/100 : n); }

function refreshTaskList(){
  taskListEl.innerHTML = "";
  taskCountEl.textContent = localTasks.length;
  if(localTasks.length === 0){
    const li = document.createElement("li"); li.className="muted"; li.textContent="No tasks in queue"; taskListEl.appendChild(li); return;
  }
  localTasks.forEach((t, idx) => {
    const li = document.createElement("li");
    li.innerHTML = `<div>
      <div style="font-weight:700">${t.title}</div>
      <div class="meta muted">${formatDate(t.due_date)} · ${t.importance ? 'Imp '+t.importance : 'Imp —'} · ${t.estimated_hours ? t.estimated_hours + 'h':''}</div>
    </div>`;
    const right = document.createElement("div");
    right.style.display="flex"; right.style.gap="8px";
    const viewBtn = document.createElement("button"); viewBtn.textContent="Details"; viewBtn.className="btn"; viewBtn.onclick = ()=> showTaskDetails(t);
    const removeBtn = document.createElement("button"); removeBtn.textContent="Remove"; removeBtn.className="btn"; removeBtn.onclick = ()=>{ localTasks.splice(idx,1); refreshTaskList(); };
    right.appendChild(viewBtn); right.appendChild(removeBtn);
    li.appendChild(right);
    taskListEl.appendChild(li);
  });
}

function showTaskDetails(task){
  const txt = [
    `Title: ${task.title}`,
    `Due: ${formatDate(task.due_date)}`,
    `Estimated hours: ${task.estimated_hours ?? "—"}`,
    `Importance: ${task.importance ?? "—"}`,
    `Dependencies: ${(task.dependencies && task.dependencies.length) ? task.dependencies.join(", ") : "None"}`,
    `ID: ${task.id || "n/a"}`
  ].join("\n");
  alert(txt);
}

function readSingleTask(){
  const title = titleInput.value.trim();
  if(!title) return null;
  const due_raw = dueInput.value;
  let due_iso = null;
  if (due_raw) due_iso = new Date(due_raw).toISOString();
  const hours = hoursInput.value ? Number(hoursInput.value) : null;
  const importance = importanceInput.value ? Number(importanceInput.value) : null;
  const deps = depsInput.value ? depsInput.value.split(",").map(s=>s.trim()).filter(Boolean) : [];
  return { id: genId(), title, due_date: due_iso, estimated_hours: hours, importance: importance, dependencies: deps };
}

addTaskBtn.addEventListener("click", (e)=>{ e.preventDefault(); const t = readSingleTask(); if(!t){ alert("Please enter a title"); return; } localTasks.push(t); titleInput.value=""; dueInput.value=""; hoursInput.value=""; importanceInput.value=""; depsInput.value=""; refreshTaskList(); });
clearListBtn.addEventListener("click", (e)=>{ e.preventDefault(); if(!confirm("Clear all tasks?")) return; localTasks=[]; refreshTaskList(); });

// View toggles
viewCardsBtn.addEventListener("click", ()=>{ showCardsView(); });
viewMatrixBtn.addEventListener("click", ()=>{ showMatrixView(); });

function showCardsView(){
  cardsViewEl.style.display = ""; matrixViewEl.style.display = "none";
  viewModeLabel.textContent = "Cards";
}
function showMatrixView(){
  cardsViewEl.style.display = "none"; matrixViewEl.style.display = "";
  viewModeLabel.textContent = "Eisenhower Matrix";
}

// Build payload
function buildPayload(){
  const strat = strategyEl.value;
  if(useBulk.checked){
    const raw = bulkInput.value.trim();
    if(!raw) throw new Error("Bulk JSON is empty");
    let arr; try{ arr = JSON.parse(raw); } catch(e){ throw new Error("Bulk JSON parse error: "+e.message) }
    if(!Array.isArray(arr)) throw new Error("Bulk JSON must be an array");
    arr = arr.map(t=>({ id: t.id || genId(), title: t.title || "Untitled", due_date: t.due_date||null, estimated_hours: (t.estimated_hours===undefined?null:t.estimated_hours), importance:(t.importance===undefined?null:t.importance), dependencies: t.dependencies||[] }));
    return { strategy: strat, tasks: arr };
  } else {
    if(localTasks.length===0) throw new Error("Task queue is empty — add tasks first or use bulk input.");
    return { strategy: strat, tasks: localTasks };
  }
}

// Render cards (same style as before)
function renderCards(tasks, meta){
  cardsViewEl.innerHTML = "";
  rawEl.textContent = JSON.stringify({tasks, meta}, null, 2);
  summaryEl.textContent = `${tasks.length} tasks • strategy: ${meta.strategy || 'smart_balance'}`;
  noResultsEl.style.display = tasks.length ? 'none' : 'block';

  tasks.forEach(t => {
    const card = document.createElement("article"); card.className = "result-card";
    const top = document.createElement("div"); top.className = "card-top";
    const left = document.createElement("div");
    left.innerHTML = `<div class="title">${t.title}</div><div class="due muted">${t.explanation ? t.explanation.split(';')[0] : ''}</div>`;
    const right = document.createElement("div");
    right.innerHTML = `<div class="score">${t.score}</div>`;
    const pill = document.createElement("div"); pill.className = "pill " + (t.priority ? t.priority.toLowerCase() : 'low'); pill.textContent = t.priority || 'Low';
    right.appendChild(pill);
    top.appendChild(left); top.appendChild(right);
    card.appendChild(top);
    const exp = document.createElement("div"); exp.className="explanation"; exp.textContent = t.explanation || t.why || '';
    card.appendChild(exp);

    // components grid
    const grid = document.createElement("div"); grid.className = "components-grid";
    const keys = [
      {k:'U', label:'Urgency'}, {k:'I', label:'Importance'}, {k:'E', label:'Effort'}, {k:'D', label:'Dependencies'}
    ];
    keys.forEach(obj => {
      const comp = document.createElement("div"); comp.className="component";
      comp.innerHTML = `<span class="label">${obj.k} · ${obj.label}</span><div class="bar"><i></i></div><div class="value">0</div>`;
      grid.appendChild(comp);
    });
    card.appendChild(grid);

    setTimeout(()=> {
      const comps = t.components || {};
      const compEls = grid.querySelectorAll('.component');
      setBar(compEls[0], comps.U);
      setBar(compEls[1], comps.I);
      setBar(compEls[2], comps.E);
      setBar(compEls[3], comps.D);
    }, 50);

    const actions = document.createElement("div"); actions.className="card-actions";
    const detailsBtn = document.createElement("button"); detailsBtn.className="details-btn"; detailsBtn.textContent="View details";
    detailsBtn.onclick = ()=> { alert(JSON.stringify({id: t.id, title: t.title, score: t.score, priority: t.priority, components: t.components, explanation: t.explanation}, null, 2)); };
    actions.appendChild(detailsBtn);
    card.appendChild(actions);

    cardsViewEl.appendChild(card);
  });
}

// helper to set bar width and value
function setBar(el, value){
  const pct = Math.round((value||0)*100);
  const inner = el.querySelector('i');
  if(inner) inner.style.width = pct + '%';
  const valEl = el.querySelector('.value');
  if(valEl) valEl.textContent = pct;
}

// Render Eisenhower Matrix
function renderMatrix(tasks, meta){
  // empty quadrants
  const doEl = document.getElementById("q-do-first"); const schEl = document.getElementById("q-schedule");
  const delEl = document.getElementById("q-delegate"); const elimEl = document.getElementById("q-eliminate");
  [doEl, schEl, delEl, elimEl].forEach(e=> e.innerHTML = "");

  tasks.forEach(t => {
    const comps = t.components || {};
    const U = (typeof comps.U === 'number') ? comps.U : 0; // 0..1
    const I = (typeof comps.I === 'number') ? comps.I : 0;
    // Define thresholds: >=0.5 = high, <0.5 = low
    const highU = U >= 0.5;
    const highI = I >= 0.5;

    let targetEl = elimEl, countElId = "q-eliminate-count";
    if (highU && highI) { targetEl = doEl; countElId = "q-do-first-count"; }
    else if (!highU && highI) { targetEl = schEl; countElId = "q-schedule-count"; }
    else if (highU && !highI) { targetEl = delEl; countElId = "q-delegate-count"; }
    else { targetEl = elimEl; countElId = "q-eliminate-count"; }

    // create tile
    const tile = document.createElement("div"); tile.className = "q-task";
    const left = document.createElement("div"); left.className = "t-left";
    left.innerHTML = `<div class="t-title">${t.title}</div><div class="t-meta muted">${t.priority} · ${t.score}</div>`;
    const right = document.createElement("div"); right.innerHTML = `<div class="pill ${t.priority ? t.priority.toLowerCase() : 'low'}">${t.score}</div>`;
    tile.appendChild(left); tile.appendChild(right);

    // tooltip-ish hover showing U/I/E/D values
    tile.title = `U:${round(U)} I:${round(I)} E:${round((t.components&&t.components.E)||0)} D:${round((t.components&&t.components.D)||0)}`;

    // details on click
    tile.addEventListener("click", ()=> {
      alert(JSON.stringify({
        id: t.id, title: t.title, score: t.score, priority: t.priority, components: t.components, explanation: t.explanation
      }, null, 2));
    });

    targetEl.appendChild(tile);
  });

  // set counts
  document.getElementById("q-do-first-count").textContent = doEl.children.length;
  document.getElementById("q-schedule-count").textContent = schEl.children.length;
  document.getElementById("q-delegate-count").textContent = delEl.children.length;
  document.getElementById("q-eliminate-count").textContent = elimEl.children.length;

  rawEl.textContent = JSON.stringify({tasks, meta}, null, 2);
  summaryEl.textContent = `${tasks.length} tasks • strategy: ${meta.strategy || 'smart_balance'}`;
  noResultsEl.style.display = tasks.length ? 'none' : 'block';
}

// API calls
async function postAnalyze(){
  analyzeBtn.disabled = true; analyzeBtn.textContent="Analyzing...";
  try{
    const payload = buildPayload();
    const resp = await fetch(`${API_BASE}/analyze/`,{ method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(payload) });
    const data = await resp.json();
    if(!resp.ok) throw new Error(data.detail || 'Server error');
    // render as cards by default
    showCardsView();
    renderCards(data.tasks || [], data.meta || {});
  } catch(err){
    rawEl.textContent = "Error: " + err.message;
    alert("Analyze failed: " + err.message);
  } finally{
    analyzeBtn.disabled = false; analyzeBtn.textContent = "Analyze";
  }
}

async function getSuggest(){
  suggestBtn.disabled = true; suggestBtn.textContent="Suggesting...";
  try{
    let tasksArr = [];
    if(useBulk.checked){
      tasksArr = JSON.parse(bulkInput.value || "[]");
    } else {
      tasksArr = localTasks;
    }
    const encoded = encodeURIComponent(JSON.stringify(tasksArr));
    const strat = encodeURIComponent(strategyEl.value);
    const url = `${API_BASE}/suggest/?tasks=${encoded}&strategy=${strat}`;
    const resp = await fetch(url);
    const data = await resp.json();
    if(!resp.ok) throw new Error(data.detail || 'Server error');
    // render matrix by default for suggestions (quick view)
    showMatrixView();
    renderMatrix(data.suggestions || [], data.meta || {});
  } catch(err){
    rawEl.textContent = "Error: " + err.message;
    alert("Suggest failed: " + err.message);
  } finally{
    suggestBtn.disabled = false; suggestBtn.textContent = "Suggest";
  }
}

// wire events
analyzeBtn.addEventListener("click", postAnalyze);
suggestBtn.addEventListener("click", getSuggest);

// initial state
refreshTaskList();
showCardsView();
