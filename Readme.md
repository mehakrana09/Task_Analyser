# Task Analyser

This project pairs a Django REST backend with a lightweight HTML/JS frontend to help you prioritize tasks intelligently. The backend exposes two endpoints—`POST /api/tasks/analyze/` and `GET/POST /api/tasks/suggest/`—and the frontend lets you add tasks individually, paste bulk JSON, review card-based results, or switch to an Eisenhower Matrix view for quick triage.

---

## Setup Instructions

### Backend (Django + DRF)
1. **Install dependencies**
   ```bash
   cd backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. **Apply migrations & run**
   ```bash
   python manage.py migrate
   python manage.py runserver
   ```
   The API will be available at `http://127.0.0.1:8000/api/tasks/`.

### Frontend (Static Files)
1. No build step is required. Open `frontend/index.html` in a modern browser.
2. Ensure the backend is running on `127.0.0.1:8000`. If you deploy elsewhere, update `API_BASE` inside `frontend/script.js`.

---

## Project Structure

task-analyzer/
├─ backend/
│  ├─ manage.py
│  ├─ task_analyzer/
│  │  ├─ settings.py
│  │  └─ urls.py
│  └─ tasks/
│     ├─ scoring.py         # core scoring logic
│     ├─ views.py           # /analyze/ and /suggest/
│     ├─ serializers.py
│     └─ tests.py           # unit tests for scoring
└─ frontend/
   ├─ index.html
   ├─ styles.css
   └─ script.js

---


## Algorithm Explanation (≈400 words)

The priority model combines urgency, importance, effort, and dependency impact into a weighted score between 0 and 100. Tasks are first normalized so each component lives in the `[0, 1]` range. Urgency is derived from the due date. If a task lacks a due date, it starts with a low urgency value. Otherwise, the number of days until (or past) the deadline is compared to a 30‑day horizon. Tasks due sooner approach 1.0, while past-due tasks receive an urgency boost to signify escalated risk. This mirrors the intuition that deadlines looming in the immediate future deserve attention even if their user-defined importance is moderate.

Importance is user-supplied on a 1–10 scale and linearly normalized. Missing values default to 5 (mid-scale) but still allow customization when users have stronger opinions. Effort aims to highlight “quick wins.” Instead of a harsh inverse, the score uses `1 / (1 + log1p(hours))` so small estimates quickly surface without completely penalizing deep work. Dependencies capture how many downstream tasks are blocked. The dependency graph points from prerequisite to dependent tasks, and each node receives a score based on the size of its reachable set. Cycles zero out the dependency bonus to avoid runaway scores from circular references.

These four components are mixed via weight presets (e.g., `smart_balance`, `fastest_wins`, `high_impact`, `deadline_driven`). Users can also pass custom weights; the backend normalizes any provided combination to keep the sum near one. After multiplying each component by its weight, the raw score is clamped between 0 and 1, converted to a percentage, and assigned a qualitative priority (“High,” “Medium,” “Low”). The same scoring core powers both endpoints: `/analyze/` returns the entire sorted list plus per-task explanations, while `/suggest/` focuses on the top three tasks and mirrors the explanations in a human-friendly sentence.

Finally, metadata is produced alongside the results, including the chosen strategy, normalized weights, timestamps, and any detected circular dependencies. The frontend relays this metadata in a summary line so users know which heuristic produced the current ranking. Because each component retains its raw value, the UI can visualize urgency vs. importance, drive the Eisenhower Matrix, and animate per-component bars without re-computing anything client-side. This division of labor keeps the algorithm authoritative on the server while still enabling playful, interactive representations in the browser.

---

## Design Decisions & Trade-offs
1. **Server-side scoring, client-side visualization** – Keeping the algorithm on the backend ensures parity across clients and makes testing simpler. The frontend focuses on explorable views (cards + matrix) at the cost of extra JS, but this separation keeps the score canonical.
2. **Flexible weight strategies** – Named presets provide sensible defaults while custom weights unlock advanced tuning. The trade-off is a small amount of validation/normalization logic, but users gain more control without editing code.
3. **Static frontend (no framework)** – Vanilla HTML/CSS/JS lowers setup friction and keeps the app easy to run locally. The trade-off is more manual DOM work, yet it avoids bundler overhead and makes customization approachable.
4. **Eisenhower Matrix thresholds** – High/low urgency and importance are split at 0.5. This binary threshold is easy to reason about but could be refined with user-controlled cutoffs in the future.

---

## Time Breakdown
| Task | Hours |
| --- | --- |
| Backend review & weight normalization | 1.0 |
| Frontend rework (cards, theme toggle, task list) | 2.5 |
| Eisenhower Matrix integration | 1.5 |
| QA, styling polish, documentation | 1.0 |
| **Total** | **6.0** |

---

## Bonus Challenges
- **Eisenhower Matrix View**: The frontend can toggle between classic cards and a quadrant-based matrix (Do First / Schedule / Delegate / Eliminate). Tasks are placed by comparing urgency and importance component scores, with live counts per quadrant.

---

## Future Improvements
1. **User accounts & persistence** – Store tasks per user in the database, enabling saved lists, history, and collaboration.
2. **Adaptive weighting** – Let the algorithm learn preferred weights from user behavior (e.g., which tasks actually get completed first).
3. **Advanced effort modeling** – Incorporate confidence intervals or probabilistic estimates, and penalize uncertain tasks differently.
4. **Calendar & notification hooks** – Bi-directional sync with calendar providers plus reminders when a task’s urgency crosses thresholds.
5. **Mobile-friendly editor** – Convert the local task list into swipeable cards with inline editing to streamline quick updates.

---

Happy prioritizing! Feel free to extend the scoring strategies, plug in analytics, or embed the Eisenhower matrix in your own workflow.

