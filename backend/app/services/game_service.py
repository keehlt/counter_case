import uuid

from app.ai.action_planner import plan_next_steps
from app.ai.claim_extractor import analyse_pitch
from app.ai.evidence_grader import grade_evidence
from app.ai.opponent import detect_contradiction, evaluate_challenge, generate_bluff_objection, generate_response
from app.database.connection import load_game, save_game
from app.engine.scoring_engine import (
    MILESTONES,
    STARTING_SCORE,
    TARGET_SCORE,
    clamp_score,
    evidence_points,
    milestone_for,
    next_milestone,
    score_breakdown,
)

MAX_ROUNDS = 8
BLUFF_ROUND = 2
BLUFF_BONUS = 6
BLUFF_PENALTY = 3
CHALLENGE_BONUS = 3

STATUS_LABELS = {
    "unproven": "Unproven",
    "partial": "Partially supported",
    "strong": "Strongly supported",
    "contradicted": "Contradicted / needs clarification",
}


def _get(game_id):
    game = load_game(game_id)
    if not game:
        raise KeyError(game_id)
    return game


def _decorate(game):
    game["milestone"] = milestone_for(game["score"])
    game["next_milestone"] = next_milestone(game["score"])
    game["milestones"] = MILESTONES
    game["target_score"] = TARGET_SCORE
    game["max_rounds"] = MAX_ROUNDS
    game["bluff_round"] = BLUFF_ROUND
    game["bluff_bonus"] = BLUFF_BONUS
    game["bluff_penalty"] = BLUFF_PENALTY
    game["challenge_bonus"] = CHALLENGE_BONUS
    return game


def _finalize(game):
    _propagate_faults(game)
    _decorate(game)
    save_game(game)
    return game


def _claim_by_id(game, claim_id):
    return next((claim for claim in game["claims"] if claim["id"] == claim_id), None)


def _apply_graph_metadata(game):
    incoming = {claim["id"]: [] for claim in game["claims"]}
    outgoing = {claim["id"]: [] for claim in game["claims"]}
    for edge in game["edges"]:
        if edge["source"] in outgoing and edge["target"] in incoming:
            outgoing[edge["source"]].append(edge["target"])
            incoming[edge["target"]].append(edge["source"])
    for claim in game["claims"]:
        claim["supports"] = outgoing[claim["id"]]
        claim["depends_on"] = incoming[claim["id"]]
        claim["is_core"] = bool(outgoing[claim["id"]])


def _propagate_faults(game):
    """When a core claim fails, every claim downstream depends on it becomes at risk."""
    claims = game.get("claims", [])
    outgoing = {claim["id"]: [] for claim in claims}
    for edge in game.get("edges", []):
        if edge["source"] in outgoing:
            outgoing[edge["source"]].append(edge["target"])
    texts = {claim["id"]: claim["text"] for claim in claims}

    for claim in claims:
        claim["at_risk"] = False
        claim["fault_origins"] = []
        claim["risk_reason"] = ""

    failed = [claim for claim in claims if claim.get("failed") or claim.get("status") == "contradicted"]
    origin_map = {}
    at_risk_ids = set()
    for origin in failed:
        stack = list(outgoing.get(origin["id"], []))
        seen = set()
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            at_risk_ids.add(node)
            origin_map.setdefault(node, [])
            if origin["id"] not in origin_map[node]:
                origin_map[node].append(origin["id"])
            stack.extend(outgoing.get(node, []))

    for claim in claims:
        if claim["id"] in at_risk_ids:
            claim["at_risk"] = True
            claim["fault_origins"] = origin_map.get(claim["id"], [])
            origins = ", ".join(f"{oid} (\"{_short_text(texts.get(oid, ''))}\")" for oid in claim["fault_origins"])
            claim["risk_reason"] = (
                f"At risk: this claim depends on {origins}, which failed an evidence check. "
                "Repair the upstream claim or the chain stays weak."
            )


def _short_text(value, limit=72):
    text = " ".join(str(value or "").split())
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"


def _update_status(game):
    if game["status"] == "created":
        return
    if game["score"] >= TARGET_SCORE:
        game["status"] = "won"
    elif game["round"] >= MAX_ROUNDS:
        game["status"] = "lost"


def _mark_pending_bluff_missed(game):
    drill = game.get("bluff_drill")
    if drill and drill.get("status") == "pending":
        drill["status"] = "missed"


def _round_claim(game):
    claims = game["claims"]
    if not claims:
        return None
    index = (game.get("round", 0) + 1) % len(claims) if len(claims) > 1 else 0
    return claims[index]


def _append_ai_response(game):
    """Append the next objection; on BLUFF_ROUND the one planted bluff is used."""
    claims = game.get("claims", [])
    bluff_used = bool(game.get("bluff_used"))
    if claims and game.get("round") == BLUFF_ROUND and not bluff_used:
        bluff = generate_bluff_objection(game["messages"], claims)
        claim = _claim_by_id(game, bluff["claim_id"]) or claims[0]
        response = bluff["objection"]
        is_bluff = True
        game["bluff_used"] = True
        game["bluff_drill"] = {
            "round": game["round"],
            "claim_id": claim["id"],
            "claim_text": claim["text"],
            "objection": response,
            "flaw_type": bluff["flaw_type"],
            "flaw": bluff["flaw"],
            "status": "pending",
            "called_round": None,
            "called_via": None,
            "player_note": "",
        }
        claim_id = claim["id"]
    else:
        response = generate_response(game["messages"], claims=claims, round_no=game.get("round", 0))
        claim = _round_claim(game)
        claim_id = claim["id"] if claim else None
        is_bluff = False

    game["messages"].append({"speaker": "countercase", "text": response})
    game["last_objection"] = {
        "claim_id": claim_id,
        "objection": response,
        "round": game.get("round", 0),
        "is_bluff": is_bluff,
        "bluff_call_resolved": False,
    }
    game["last_bluff_call"] = None
    return response


def create_game(player_name):
    game = {
        "id": str(uuid.uuid4()),
        "player_name": (player_name or "").strip() or "Player",
        "pitch": "",
        "score": STARTING_SCORE,
        "round": 0,
        "status": "created",
        "claims": [],
        "edges": [],
        "messages": [],
        "last_objection": None,
        "last_evidence": None,
        "last_bluff_call": None,
        "evidence_history": [],
        "contradictions": [],
        "challenge_history": [],
        "bluff_drill": None,
        "bluff_calls": [],
        "bluff_used": False,
    }
    return _finalize(game)


def submit_pitch(game_id, pitch):
    game = _get(game_id)
    if game["status"] != "created":
        return _decorate(game)
    game["pitch"] = pitch.strip()
    analysis = analyse_pitch(game["pitch"])
    id_map = {claim["id"]: f"claim-{index + 1}" for index, claim in enumerate(analysis["claims"])}
    game["claims"] = [
        {
            "id": id_map[claim["id"]],
            "text": claim["text"],
            "category": claim.get("category", "feasibility"),
            "status": "unproven",
            "evidence_count": 0,
            "evidence_cards": [],
            "failed": False,
            "failed_evidence_attempts": 0,
            "best_evidence_points": 0,
            "contradiction_note": "",
            "at_risk": False,
            "fault_origins": [],
            "risk_reason": "",
        }
        for claim in analysis["claims"]
    ]
    game["edges"] = [
        {
            "source": id_map[edge["source"]],
            "target": id_map[edge["target"]],
            "relation": edge.get("relation", "supports"),
            "rationale": edge.get("rationale", ""),
        }
        for edge in analysis["edges"]
        if edge["source"] in id_map and edge["target"] in id_map
    ]
    _apply_graph_metadata(game)
    game["messages"].append({"speaker": "user", "text": game["pitch"]})
    _append_ai_response(game)
    game["status"] = "playing"
    _update_status(game)
    return _finalize(game)


def _apply_evidence_grade(claim, grade, points):
    old_status = claim["status"]
    stance = grade.get("stance", "mixed")
    if stance == "contradicts":
        claim["status"] = "contradicted"
        claim["failed"] = True
        claim["contradiction_note"] = grade.get("explanation", "")[:600]
        return
    if points >= 7:
        claim["status"] = "strong"
        claim["failed"] = False
        claim["contradiction_note"] = ""
        return
    if points >= 3:
        if old_status == "unproven":
            claim["status"] = "partial"
            claim["failed"] = False
        # Partial evidence does not clear a contradiction, and weak evidence never downgrades a strong claim.
        return
    # 0–2 points: the evidence submission failed to support the claim.
    claim["failed_evidence_attempts"] = claim.get("failed_evidence_attempts", 0) + 1
    if old_status == "unproven" and claim.get("is_core"):
        claim["failed"] = True


def submit_evidence(game_id, claim_id, evidence):
    game = _get(game_id)
    if game["status"] != "playing":
        raise ValueError("Evidence can only be submitted during an active match.")
    claim = _claim_by_id(game, claim_id)
    if not claim:
        raise KeyError(claim_id)

    evidence = dict(evidence or {})
    grade = grade_evidence(claim["text"], evidence)
    breakdown = score_breakdown(grade)
    raw_points = sum(item["points"] for item in breakdown)
    grade["breakdown"] = breakdown
    grade["points"] = raw_points

    old_score = game["score"]
    # Evidence that contradicts the player's own claim cannot raise conviction.
    earnable_points = 0 if grade.get("stance") == "contradicts" else raw_points
    game["score"] = clamp_score(old_score + earnable_points)
    awarded = game["score"] - old_score

    claim["evidence_count"] = claim.get("evidence_count", 0) + 1
    claim["best_evidence_points"] = max(claim.get("best_evidence_points", 0), awarded)
    _apply_evidence_grade(claim, grade, raw_points)
    _apply_graph_metadata(game)
    _propagate_faults(game)

    card = {
        "id": f"ev-{uuid.uuid4().hex[:8]}",
        "claim_id": claim_id,
        "claim_text": claim["text"],
        "round": game["round"],
        "source_link": str(evidence.get("source_link", "")).strip(),
        "source_type": str(evidence.get("source_type", "")).strip(),
        "sample_size": str(evidence.get("sample_size", "")).strip(),
        "evidence_date": str(evidence.get("evidence_date", "")).strip(),
        "finding": str(evidence.get("finding", "")).strip(),
        "grade": grade,
        "breakdown": breakdown,
        "points_awarded": awarded,
    }
    claim.setdefault("evidence_cards", []).append(card)
    record = {**card, "evidence": evidence, "claim_status": claim["status"]}
    game["evidence_history"].append(record)

    breakdown_line = " · ".join(f"+{item['points']} {item['label']}" for item in breakdown)
    game["last_evidence"] = {
        "claim_id": claim_id,
        "claim_text": claim["text"],
        "claim_status": claim["status"],
        "points_awarded": awarded,
        "quality_points": raw_points,
        "stance": grade.get("stance", "mixed"),
        "breakdown": breakdown,
        "explanation": grade.get("explanation", ""),
        "what_would_raise": grade.get("what_would_raise", []),
        "evidence_card": card,
    }
    if grade.get("stance") == "contradicts":
        points_note = f"+0 points (evidence contradicts the claim; quality score would be {raw_points})"
    else:
        points_note = f"+{awarded} points ({breakdown_line})"
    game["messages"].append({
        "speaker": "system",
        "text": (
            f"Evidence graded for {claim_id} ({_short_text(claim['text'], 64)}): {points_note}. "
            f"Claim status: {STATUS_LABELS.get(claim['status'], claim['status'])}."
        ),
    })
    _update_status(game)
    _finalize(game)
    return {
        "game": game,
        "grade": grade,
        "breakdown": breakdown,
        "points_awarded": awarded,
        "evidence_card": card,
        "claim_status": claim["status"],
        "last_evidence": game["last_evidence"],
    }


def submit_reply(game_id, reply):
    game = _get(game_id)
    if game["status"] != "playing":
        return _decorate(game)
    _mark_pending_bluff_missed(game)
    game["round"] += 1
    reply_text = reply.strip()
    game["messages"].append({"speaker": "user", "text": reply_text})

    contradiction = detect_contradiction(game["messages"][:-1], reply_text, game["claims"])
    if contradiction.get("detected"):
        game["contradictions"].append({"round": game["round"], **contradiction})
        note = "Potential contradiction detected: " + contradiction.get("explanation", "Please clarify the inconsistency.")
        claim = _claim_by_id(game, contradiction.get("claim_id", ""))
        if claim:
            claim["status"] = "contradicted"
            claim["failed"] = True
            claim["contradiction_note"] = contradiction.get("explanation", "")[:600]
            note += f" Mapped to {claim['id']}."
        game["messages"].append({"speaker": "system", "text": note})
        _propagate_faults(game)

    _append_ai_response(game)
    _update_status(game)
    return _finalize(game)


def _mark_bluff_caught(game, round_no, via, note=""):
    drill = game.get("bluff_drill")
    if not drill:
        return None
    drill["status"] = "called_correctly"
    drill["called_round"] = round_no
    drill["called_via"] = via
    drill["player_note"] = (note or "")[:500]
    if game.get("last_objection"):
        game["last_objection"]["bluff_call_resolved"] = True
    return drill


def challenge_objection(game_id, reason):
    game = _get(game_id)
    if game["status"] != "playing":
        raise ValueError("You can only challenge an objection during an active match.")
    objection = game.get("last_objection") or {}
    objection_text = objection.get("objection", "")
    result = evaluate_challenge(objection_text, reason.strip())
    drill = game.get("bluff_drill")
    unresolved_bluff = bool(
        objection.get("is_bluff") and not objection.get("bluff_call_resolved")
        and drill and drill.get("status") == "pending"
    )
    already_caught = bool(objection.get("is_bluff") and objection.get("bluff_call_resolved"))
    caught_bluff = False
    awarded = 0

    if already_caught:
        result = {"accepted": False, "explanation": "You already caught this bluff. Save your challenge for the next genuine objection."}
    elif result["accepted"] and unresolved_bluff:
        caught_bluff = True
        _mark_bluff_caught(game, game["round"], "challenge", reason.strip())
        result["caught_bluff"] = True
        result["explanation"] = (
            f"You caught the planted bluff ({drill.get('flaw_type', 'flawed reasoning')}): "
            f"{drill.get('flaw', '')} {result.get('explanation', '')}"
        ).strip()
        awarded = BLUFF_BONUS
    elif result["accepted"]:
        awarded = CHALLENGE_BONUS

    old_score = game["score"]
    game["score"] = clamp_score(old_score + awarded)
    awarded = game["score"] - old_score
    result["points_awarded"] = awarded
    game["challenge_history"].append({"reason": reason.strip(), **result, "round": game["round"]})
    game["messages"].append({
        "speaker": "system",
        "text": f"Challenge {'accepted' if result['accepted'] else 'not accepted'}: {result['explanation']} (+{awarded} points).",
    })
    game["last_challenge"] = {**result, "round": game["round"]}
    _update_status(game)
    _finalize(game)
    return {"game": game, "challenge_result": result, "last_challenge": game["last_challenge"]}


def call_bluff(game_id, note=""):
    game = _get(game_id)
    if game["status"] != "playing":
        raise ValueError("You can only call a bluff during an active match.")
    objection = game.get("last_objection")
    if not objection or objection.get("bluff_call_resolved"):
        raise ValueError("There is no open objection to call out. Wait for CounterCase's next question.")
    note = (note or "").strip()
    old_score = game["score"]

    if objection.get("is_bluff"):
        drill = game.get("bluff_drill") or {}
        _mark_bluff_caught(game, game["round"], "bluff_call", note)
        game["score"] = clamp_score(old_score + BLUFF_BONUS)
        awarded = game["score"] - old_score
        result = {
            "called": True,
            "correct": True,
            "points_awarded": awarded,
            "reward": BLUFF_BONUS,
            "round": game["round"],
            "explanation": (
                f"Correct call. CounterCase planted a bluff: {drill.get('flaw_type', 'flawed reasoning')}. "
                f"{drill.get('flaw', '')}"
            ).strip(),
        }
        game["bluff_calls"].append({**result, "note": note})
    else:
        game["score"] = clamp_score(old_score - BLUFF_PENALTY)
        delta = game["score"] - old_score
        objection["bluff_call_resolved"] = True
        result = {
            "called": True,
            "correct": False,
            "points_awarded": delta,
            "penalty": abs(delta),
            "round": game["round"],
            "explanation": (
                "Not a bluff. This objection is a fair challenge, so the false call costs "
                f"{abs(delta)} point(s). Re-read the assumption it targets before calling the next one."
            ),
        }
        game["bluff_calls"].append({**result, "note": note})

    game["last_bluff_call"] = result
    game["messages"].append({
        "speaker": "system",
        "text": (
            f"Bluff call {'correct' if result['correct'] else 'incorrect'}: "
            f"{'+' if result['points_awarded'] >= 0 else ''}{result['points_awarded']} points. {result['explanation']}"
        ),
    })
    _update_status(game)
    _finalize(game)
    return {"game": game, "bluff_result": result, "last_bluff_call": result}


def get_game(game_id):
    game = load_game(game_id)
    if not game:
        return None
    return _decorate(game)


def make_report(game_id):
    game = _decorate(_get(game_id))
    claims = game["claims"]
    strong = [claim for claim in claims if claim["status"] == "strong"]
    partial = [claim for claim in claims if claim["status"] == "partial"]
    contradicted = [claim for claim in claims if claim["status"] == "contradicted"]
    unproven = [claim for claim in claims if claim["status"] == "unproven"]

    bluff = dict(game["bluff_drill"]) if game.get("bluff_drill") else None
    if bluff and bluff.get("status") == "pending":
        bluff["status"] = "missed"
    action_plan = plan_next_steps(claims, game.get("pitch", ""))
    status_label = {"called_correctly": "Caught by the player", "missed": "Missed by the player"}

    return {
        "game_id": game_id,
        "player_name": game["player_name"],
        "pitch": game["pitch"],
        "score": game["score"],
        "milestone": milestone_for(game["score"]),
        "next_milestone": next_milestone(game["score"]),
        "target_score": TARGET_SCORE,
        "rounds_used": game["round"],
        "max_rounds": MAX_ROUNDS,
        "status": game["status"],
        "strong_claims": strong,
        "partial_claims": partial,
        "supported_claims": strong,
        "unproven_claims": unproven,
        "contradicted_claims": contradicted,
        "claims": claims,
        "edges": game["edges"],
        "evidence_history": game["evidence_history"],
        "contradictions": game.get("contradictions", []),
        "challenge_history": game.get("challenge_history", []),
        "action_plan": action_plan,
        "next_steps": [item["task"] for item in action_plan],
        "bluff_drill": ({
            **bluff,
            "was_caught": bluff.get("status") == "called_correctly",
            "status_label": status_label.get(bluff.get("status"), bluff.get("status", "")),
        } if bluff else None),
        "bluff_calls": game.get("bluff_calls", []),
        "disclaimer": (
            "This report summarizes what was defended in the game. Submitted links are not independently "
            "verified, heuristic checks are labelled, and this is not a prediction of business success."
        ),
    }
