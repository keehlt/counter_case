"""Deterministic scoring rules. The language model never edits the score directly."""

MILESTONES = [
    {"key": "fragile", "label": "Fragile idea", "range": "20–49", "min": 20, "max": 49,
     "summary": "Core assumptions are still untested."},
    {"key": "improving", "label": "Improving case", "range": "50–69", "min": 50, "max": 69,
     "summary": "Some claims are gaining real support."},
    {"key": "defendable", "label": "Defendable", "range": "70–84", "min": 70, "max": 84,
     "summary": "The case clears the win threshold."},
    {"key": "investor", "label": "Investor-ready evidence", "range": "85–100", "min": 85, "max": 100,
     "summary": "The strongest claims are backed by checkable evidence."},
]

TARGET_SCORE = 70
STARTING_SCORE = 20

# The compact breakdown shown after every evidence submission. Maximum = 9 points.
DIMENSION_RULES = (
    {"key": "relevance", "label": "Relevant", "max": 4},
    {"key": "specificity", "label": "Specific", "max": 3},
    {"key": "verifiability", "label": "Verifiable", "max": 2},
)


def clamp_score(score: int) -> int:
    return max(0, min(100, int(score)))


def _scaled(raw_value, maximum):
    raw = max(0, min(5, int(raw_value or 0)))
    return int((raw / 5) * maximum + 0.5)


def score_breakdown(grade: dict) -> list:
    """Convert 0–5 grader ratings into capped, explainable points (4 + 3 + 2)."""
    return [
        {
            "key": rule["key"],
            "label": rule["label"],
            "points": _scaled(grade.get(rule["key"], 0), rule["max"]),
            "max": rule["max"],
            "raw": max(0, min(5, int(grade.get(rule["key"], 0) or 0))),
        }
        for rule in DIMENSION_RULES
    ]


def evidence_points(grade: dict) -> int:
    breakdown = grade.get("breakdown")
    if breakdown:
        return sum(int(item.get("points", 0)) for item in breakdown)
    return sum(item["points"] for item in score_breakdown(grade))


def milestone_for(score: int) -> dict:
    score = int(score)
    for milestone in reversed(MILESTONES):
        if score >= milestone["min"]:
            return dict(milestone)
    return dict(MILESTONES[0])


def next_milestone(score: int):
    score = int(score)
    for milestone in MILESTONES:
        if score < milestone["min"]:
            return {
                "key": milestone["key"],
                "label": milestone["label"],
                "at": milestone["min"],
                "points_needed": milestone["min"] - score,
            }
    return None
