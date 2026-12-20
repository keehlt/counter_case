from fastapi.testclient import TestClient

from app.main import app


def client():
    return TestClient(app)


def start_sample(c, index=0, name="Judge"):
    samples = c.get("/api/sample-pitches").json()["samples"]
    game = c.post("/api/game/start", json={"player_name": name}).json()
    return c.post(f"/api/game/{game['id']}/pitch", json={"pitch": samples[index]["pitch"]}).json()


def evidence_payload(claim_id, **overrides):
    payload = {
        "claim_id": claim_id,
        "source_link": "https://docs.google.com/spreadsheets/d/demo-rider-signups",
        "source_type": "Primary survey",
        "sample_size": "38 student riders",
        "evidence_date": "2026-12-14",
        "finding": "38 student riders signed up for peak-hour trial shifts near campus, and 31 completed at least one shift in the test week.",
    }
    payload.update(overrides)
    return payload


def test_health_and_sample_pitches():
    with client() as c:
        assert c.get("/api/health").json()["mode"] == "demo"
        samples = c.get("/api/sample-pitches").json()["samples"]
        assert [sample["title"] for sample in samples] == ["Campus food delivery", "AI attendance app", "Sustainable packaging"]


def test_sample_pitch_creates_dependency_graph():
    with client() as c:
        game = start_sample(c)
        assert game["score"] == 20
        assert game["milestone"]["key"] == "fragile"
        assert len(game["claims"]) == 5
        edges = {(edge["source"], edge["target"]) for edge in game["edges"]}
        assert ("claim-4", "claim-3") in edges  # riders enable low delivery cost
        assert ("claim-3", "claim-2") in edges  # low cost enables the low fee
        assert ("claim-2", "claim-1") in edges  # low fee drives weekly ordering
        assert next(claim for claim in game["claims"] if claim["id"] == "claim-4")["is_core"] is True
        assert all(claim["status"] == "unproven" for claim in game["claims"])


def test_weak_evidence_does_not_mark_claim_supported_and_propagates_fault():
    with client() as c:
        game = start_sample(c)
        weak = evidence_payload(
            "claim-4", source_link="none", source_type="Other", sample_size="?",
            finding="I think riders are available.",
        )
        result = c.post(f"/api/game/{game['id']}/evidence", json=weak).json()
        assert result["claim_status"] == "unproven"
        assert result["points_awarded"] <= 2
        assert sum(item["points"] for item in result["breakdown"]) <= 2
        assert len(result["last_evidence"]["what_would_raise"]) >= 1
        claims = {claim["id"]: claim for claim in result["game"]["claims"]}
        assert claims["claim-4"]["failed"] is True
        assert claims["claim-3"]["at_risk"] is True
        assert claims["claim-2"]["at_risk"] is True
        assert claims["claim-1"]["at_risk"] is True
        assert claims["claim-5"]["at_risk"] is False
        assert "claim-4" in claims["claim-3"]["risk_reason"]

        # Strong evidence repairs the upstream claim and clears the cascade.
        repaired = c.post(f"/api/game/{game['id']}/evidence", json=evidence_payload("claim-4")).json()
        assert repaired["claim_status"] == "strong"
        assert repaired["points_awarded"] >= 7
        assert all(claim["at_risk"] is False for claim in repaired["game"]["claims"])
        card = repaired["evidence_card"]
        assert card["sample_size"] == "38 student riders"
        assert card["source_type"] == "Primary survey"
        selected = next(claim for claim in repaired["game"]["claims"] if claim["id"] == "claim-4")
        assert selected["evidence_cards"][-1]["id"] == card["id"]


def test_evidence_states_and_contradiction():
    with client() as c:
        game = start_sample(c)
        partial = evidence_payload(
            "claim-4", source_link="none", source_type="Other", sample_size="not recorded",
            finding="Some student riders said they might be interested in peak-hour work.",
        )
        result = c.post(f"/api/game/{game['id']}/evidence", json=partial).json()
        assert result["claim_status"] == "partial"

        contradicted = evidence_payload(
            "claim-2", source_link="https://example.org/hosteller-survey", sample_size="60 hostellers",
            finding="A survey of 60 hostellers found they will not pay a ₹15 delivery fee and prefer free campus pickup.",
        )
        result = c.post(f"/api/game/{game['id']}/evidence", json=contradicted).json()
        assert result["claim_status"] == "contradicted"
        assert result["last_evidence"]["stance"] == "contradicts"
        assert result["points_awarded"] == 0
        assert result["game"]["last_evidence"]["what_would_raise"]


def test_evidence_requires_structured_fields():
    with client() as c:
        game = start_sample(c)
        response = c.post(f"/api/game/{game['id']}/evidence", json={"claim_id": "claim-1", "evidence": "a vague claim"})
        assert response.status_code == 422


def test_bluff_drill_false_call_then_catch_and_report():
    with client() as c:
        game = start_sample(c)
        # Round 1: ordinary objection; calling it a bluff is penalised.
        after_one = c.post(f"/api/game/{game['id']}/reply", json={"reply": "We asked students about how often they order."}).json()
        false_call = c.post(f"/api/game/{game['id']}/bluff", json={"note": "feels unfair"}).json()
        assert false_call["bluff_result"]["correct"] is False
        assert false_call["bluff_result"]["points_awarded"] == -3
        assert false_call["game"]["score"] == 17

        # Round 2: the one planted bluff appears.
        after_two = c.post(f"/api/game/{game['id']}/reply", json={"reply": "We also checked rider interest."}).json()
        assert after_two["last_objection"]["is_bluff"] is True
        drill = after_two["bluff_drill"]
        assert drill["status"] == "pending"
        assert drill["flaw_type"]

        caught = c.post(f"/api/game/{game['id']}/bluff", json={"note": "Impossible evidence bar."}).json()
        assert caught["bluff_result"]["correct"] is True
        assert caught["bluff_result"]["points_awarded"] == 6
        assert caught["game"]["bluff_drill"]["status"] == "called_correctly"
        assert c.post(f"/api/game/{game['id']}/bluff", json={}).status_code == 400

        report = c.get(f"/api/game/{game['id']}/report").json()
        assert report["bluff_drill"]["status"] == "called_correctly"
        assert report["bluff_drill"]["was_caught"] is True
        assert report["bluff_drill"]["flaw"]
        assert report["bluff_drill"]["flaw_type"]
        assert report["bluff_calls"][0]["correct"] is False


def test_challenging_a_bluff_also_catches_it_without_double_reward():
    with client() as c:
        game = start_sample(c, index=1)
        c.post(f"/api/game/{game['id']}/reply", json={"reply": "We will test setup time with lecturers."})
        c.post(f"/api/game/{game['id']}/reply", json={"reply": "We will test privacy with students."})
        challenged = c.post(
            f"/api/game/{game['id']}/challenge",
            json={"reason": "This objection assumes an impossible evidence bar and ignores that a small pilot is enough."},
        ).json()
        assert challenged["challenge_result"]["accepted"] is True
        assert challenged["challenge_result"]["caught_bluff"] is True
        assert challenged["challenge_result"]["points_awarded"] == 6
        assert challenged["game"]["bluff_drill"]["called_via"] == "challenge"
        assert c.post(f"/api/game/{game['id']}/bluff", json={}).status_code == 400
        assert c.post(f"/api/game/{game['id']}/challenge", json={"reason": "This objection assumes an unfair standard and is wrong."}).json()["challenge_result"]["accepted"] is False


def test_eight_rounds_produce_report_with_claim_specific_actions():
    with client() as c:
        game = start_sample(c, index=2)
        for index in range(8):
            game = c.post(f"/api/game/{game['id']}/reply", json={"reply": f"Follow-up pilot answer {index + 1} with more detail."}).json()
        assert game["status"] == "lost"
        assert game["round"] == 8
        report = c.get(f"/api/game/{game['id']}/report").json()
        assert report["action_plan"]
        assert len(report["action_plan"]) == len(report["claims"])
        assert all(item["task"] for item in report["action_plan"])
        assert any("5,000" in item["task"] or "supplier" in item["task"].lower() for item in report["action_plan"])
        assert report["bluff_drill"]["status"] == "missed"
        assert report["next_steps"] == [item["task"] for item in report["action_plan"]]
