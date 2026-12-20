# Architecture

```
React (Vite) UI
  ├─ Landing: hero, one-click sample pitches, rules + milestone explainer
  ├─ Match: score header, milestone track, chat, Bluff Drill, evidence / challenge / reply forms
  ├─ FaultlineMap: layered dependency DAG, claim selection, evidence cards
  └─ Report: claim groups, bluff reveal, contradiction audit, action plan
        │  /api/*
        ▼
FastAPI routes (app/main.py)
  ├─ /api/health            → provider + mode (live | demo)
  ├─ /api/sample-pitches    → three built-in sample pitches
  ├─ /api/game/start        → create match at score 20
  ├─ /api/game/{id}/pitch   → analyse_pitch: claims + dependency DAG + first objection
  ├─ /api/game/{id}/reply   → opponent next objection (rounds 1–8, Bluff Drill at round 2)
  ├─ /api/game/{id}/evidence→ evidence grader → scoring engine → claim state + fault propagation
  ├─ /api/game/{id}/challenge → challenge evaluator (can catch a pending bluff)
  ├─ /api/game/{id}/bluff   → call Bluff Drill (+6 / −3)
  ├─ /api/game/{id}/report  → groups, bluff reveal, contradiction audit, action plan
  └─ /api/game/{id}[/claims|/faultline] → game state, claims, graph
        ▼
Game service (app/services/game_service.py)
  ├─ AI helpers (app/ai/*)
  │    ├─ claim_extractor.py  → LLM JSON graph + validation + sample/generic fallbacks
  │    ├─ opponent.py         → objections, bluff generation, contradiction mapping, challenge check
  │    ├─ evidence_grader.py  → 0–5 grades, stance, explanation, what_would_raise (heuristic fallback)
  │    └─ action_planner.py   → claim-specific tasks (AI + deterministic fallback)
  ├─ Deterministic engine (app/engine/scoring_engine.py) → rubrics, caps, milestones, clamping
  └─ SQLite (app/database/connection.py)
```

## Principles
- **Python owns the score and match status.** The model may extract claims, suggest objections, grade evidence and draft action tasks, but points, caps, state transitions, fault propagation and win/loss are deterministic.
- **Faultline edges mean real dependency.** `source → target` means the target depends on the source. The graph is cleaned and validated (known IDs, allowed relations, no cycles, max 6 claims). A claim with outgoing dependents is a **core** claim. Failed or contradicted claims propagate an `at_risk` fault to all transitive dependents.
- **Claim states:** `unproven` (red), `partial` (amber), `strong` (teal), `contradicted` (purple). Evidence on a claim can repair, upgrade, downgrade or contradict it; the latest grading determines the state.
- **Structured evidence** is persisted per claim with source link, type, sample size, date, finding, points, breakdown and grader advice, and returned as evidence cards.
- **Demo mode:** every AI helper catches missing-key/API errors and falls back to deterministic offline logic so the entire match, including Bluff Drill and the report, works without `GROQ_API_KEY`. `/api/health` reports `mode: demo` vs `live`.

## Known limitations
- Offline evidence grading is a heuristic and does not verify sources.
- Offline claim extraction falls back to handcrafted graphs for sample pitches and sentence splitting for custom pitches.
- Offline challenge evaluation is keyword/heuristic based.
- The LLM is used through Groq's OpenAI-compatible endpoint; no second independent judge model is used.
