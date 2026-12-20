# CounterCase

**Your idea's toughest opponent.** A playable AI debate opponent that makes founders defend their assumptions with real evidence. Pitch an idea, get a dependency map of its claims, answer hard objections, attach structured evidence, and leave with a claim-specific action plan.

## Stack
- Frontend: React + Vite (Astral Lagoon theme)
- Backend: Python + FastAPI
- Storage: SQLite
- LLM: Groq through the OpenAI-compatible Python SDK (optional — the app runs fully in demo mode without a key)

## Run locally

### Backend
```bash
cd backend
python3 -m venv .venv          # Windows: py -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # Windows: copy .env.example .env
# Optional: add GROQ_API_KEY to backend/.env for live AI mode
uvicorn app.main:app --reload
```

### Frontend (second terminal)
```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. API docs are at http://localhost:8000/docs.

Without `GROQ_API_KEY` the backend reports `mode: demo` and uses built-in offline fallbacks for the opponent, claim graph, evidence grader, challenge judge and action planner, so the whole demo works end to end.

### Environment variables (`backend/.env`)
| Variable | Default | Purpose |
| --- | --- | --- |
| `GROQ_API_KEY` | unset | Enables live model calls. Leave blank for demo mode. |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Groq model used for all AI helpers. |
| `DATABASE_PATH` | `countercase.db` | SQLite file path. |
| `FRONTEND_ORIGIN` | `http://localhost:5173` | CORS origin for the frontend. |

## How to play
1. Pick one of the one-click sample pitches (**Campus food delivery**, **AI attendance app**, **Sustainable packaging**) or type your own.
2. CounterCase breaks the pitch into claims and draws a **dependency map** (`source → target` means the target depends on the source). Claims are Red **Unproven**, Amber **Partially supported**, Teal **Strongly supported** or Purple **Contradicted / needs clarification**. If a core claim fails, every claim downstream of it glows red as **at risk**.
3. Each round you can **defend** in your own words, **attach a structured evidence card** to the selected claim (source link, source type, sample size, date, one-line finding), or **challenge** an objection.
4. Evidence is graded on `+4 Relevant · +3 Specific · +2 Verifiable` (max 9 per card) with a transparent breakdown and a `What would raise this score?` box.
5. **Bluff Drill:** once per match CounterCase plants one flawed objection. Call it for **+6**. A false call costs **−3**. Catching it with a logical challenge also counts. A missed bluff is revealed in the final report.
6. Reach **70** to win (**Defendable**); the match ends after 8 rounds. Milestones: `20–49 Fragile idea`, `50–69 Improving case`, `70–84 Defendable`, `85–100 Investor-ready evidence`.
7. The final report groups claims into **Strongly supported / Partially supported / Unproven / Contradicted**, reveals the bluff, audits contradictions, and gives one claim-specific action task per claim (e.g. `Interview 10 hostel students about weekly food-delivery spend`).

## Features
- Conversational AI pitch opponent with conversation history and structured 8-round match
- Meaningful claim extraction with a validated dependency graph (DAG) and per-claim evidence
- Transparent evidence scoring with breakdown, advice and four claim states
- Faultline map showing dependency direction, core claims and red downstream risk glow
- Bluff Drill: one planted flawed objection per match, with false-call penalty and report reveal
- Structured evidence cards stored and displayed on each claim
- One-click sample pitches with handcrafted dependency graphs
- Score milestones, progress meter and "points to next milestone"
- Claim-specific final action plan
- Deterministic score calculation in Python; AI only suggests and grades

## Tests
```bash
cd backend
python -m pytest -q
```
The test suite runs fully offline against the demo fallbacks. `backend/test_llm.py` is a manual smoke check you can run after adding `GROQ_API_KEY`.

## Notes
This is a demonstration prototype. Evidence sources are not independently verified, contradiction detection is heuristic/LLM-assisted, and the final report is not a prediction of business success.
