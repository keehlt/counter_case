from app.engine.scoring_engine import (
    clamp_score,
    evidence_points,
    milestone_for,
    next_milestone,
    score_breakdown,
)


def test_full_evidence_breakdown_is_4_3_2():
    grade = {"relevance": 5, "specificity": 5, "verifiability": 5}
    breakdown = score_breakdown(grade)
    assert [(item["label"], item["points"], item["max"]) for item in breakdown] == [
        ("Relevant", 4, 4),
        ("Specific", 3, 3),
        ("Verifiable", 2, 2),
    ]
    assert evidence_points(grade) == 9


def test_zero_evidence_scores_zero():
    grade = {"relevance": 0, "specificity": 0, "verifiability": 0}
    assert evidence_points(grade) == 0


def test_breakdown_totals_are_used_when_present():
    grade = {"relevance": 5, "specificity": 5, "verifiability": 5, "breakdown": score_breakdown({"relevance": 2, "specificity": 1, "verifiability": 0})}
    assert evidence_points(grade) == sum(item["points"] for item in grade["breakdown"])


def test_score_clamping():
    assert clamp_score(110) == 100
    assert clamp_score(-2) == 0


def test_milestones_match_the_rulebook():
    assert milestone_for(20)["key"] == "fragile"
    assert milestone_for(49)["key"] == "fragile"
    assert milestone_for(50)["key"] == "improving"
    assert milestone_for(69)["key"] == "improving"
    assert milestone_for(70)["key"] == "defendable"
    assert milestone_for(84)["key"] == "defendable"
    assert milestone_for(85)["key"] == "investor"
    assert milestone_for(100)["key"] == "investor"
    assert next_milestone(32) == {"key": "improving", "label": "Improving case", "at": 50, "points_needed": 18}
    assert next_milestone(72) == {"key": "investor", "label": "Investor-ready evidence", "at": 85, "points_needed": 13}
    assert next_milestone(90) is None
