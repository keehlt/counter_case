# Scoring rubric

## Match scoring (deterministic, Python-owned)
- Start at **20**. Win at **70**. Maximum **100**. The match ends after **8 rounds**; if the score is below 70 at the end, the match is lost.
- Milestones:
  - `20–49` **Fragile idea**
  - `50–69` **Improving case**
  - `70–84` **Defendable**
  - `85–100` **Investor-ready evidence**

## Evidence cards
Every evidence card requires structured fields: source link, source type, sample size, date and a one-line finding.

The AI grader rates three dimensions from 0–5, which are converted into capped points:

| Dimension | Question | Cap |
| --- | --- | --- |
| Relevant | Does the finding address the selected claim? | **+4** |
| Specific | Does it contain concrete, measurable detail (numbers, segment, time period)? | **+3** |
| Verifiable | Can a reviewer locate or independently check the source? | **+2** |

Display format: `+4 Relevant · +3 Specific · +2 Verifiable`. Maximum **9 points per card**. Every graded card also returns `What would raise this score?` advice.

### Claim state transitions
| Points on the card | Stance | Resulting claim state |
| --- | --- | --- |
| 7–9 | supports | Teal — **Strongly supported** |
| 3–6 | supports | Amber — **Partially supported** |
| 0–2 | supports | stays Red **Unproven**; if the claim is **core** (has outgoing dependents) it is marked **failed** |
| any | contradicts | Purple — **Contradicted / needs clarification**, 0 points awarded |

A **failed** claim propagates **at risk** (red glow) to every claim transitively downstream of it through the dependency graph (`source → target` = target depends on source). Adding strong evidence on the failed claim repairs it and clears the cascade.

### Other score events
- Bluff Drill correct call: **+6**
- Bluff Drill false call: **−3** (once per match when a bluff is pending; calling when there is no pending bluff is rejected)
- Catching a bluff through an accepted logical challenge also awards **+6** and marks the bluff caught (no double reward)
- Accepted logical challenge on a normal objection: small bonus per challenge evaluator
- Score is clamped to `0–100` after every event.

The rubric is tuned with human-reviewed examples. A source mention is not the same as source verification.

## Final report
The report lists claims in four groups (Strongly supported, Partially supported, Unproven, Contradicted), shows the resolved bluff drill, contradiction audit, and an action plan with one claim-specific task per claim produced by the action planner (AI-assisted with a deterministic fallback).
