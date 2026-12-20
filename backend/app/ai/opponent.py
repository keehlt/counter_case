from app.ai.llm_client import ask_chat, ask_json

SYSTEM_PROMPT = """You are CounterCase, a rigorous but fair AI opponent for startup pitches and project proposals.
Challenge the actual idea, not the person. Use the conversation history and do not repeat generic objections.
Probe market demand, customer behaviour, unit economics, feasibility, competition, distribution and execution.
Ask exactly one difficult, answerable question per turn. Be concise (roughly 55-105 words).
Do not invent statistics, sources, customer research or facts. Clearly label assumptions as assumptions.
Acknowledge a strong defence when it is genuinely supported, then move to the next weakest assumption.
If the user contradicts an earlier answer, point out the exact inconsistency respectfully and ask them to resolve it.
Never claim that evidence links were independently verified."""

FALLBACK_QUESTIONS = {
    "demand": (
        "You claim: \"{claim}\" What concrete behaviour — not interest — have real potential customers "
        "shown, and what did they pay for the alternative last month?"
    ),
    "cost": (
        "You claim: \"{claim}\" What is the actual per-unit cost today, including the largest hidden cost, "
        "and which supplier quote or test produced that number?"
    ),
    "feasibility": (
        "You claim: \"{claim}\" What is the smallest real-world test you have run, and what failed or surprised you?"
    ),
    "competition": (
        "You claim: \"{claim}\" Why would a customer switch from what they use today, and what would make them switch back?"
    ),
    "distribution": (
        "You claim: \"{claim}\" Which specific channel has already produced a real commitment, and at what cost per customer?"
    ),
}


def _claims_context(claims):
    if not claims:
        return "No claims have been mapped yet."
    return "\n".join(f"- {claim['id']} [{claim.get('category', 'general')}]: {claim['text']}" for claim in claims)


def _choose_claim(claims, round_no=0):
    if not claims:
        return None
    # Rotate from the second claim when possible so round 1 does not simply repeat the pitch.
    index = (round_no + 1) % len(claims) if len(claims) > 1 else 0
    return claims[index]


def _fallback_response(claims, round_no=0):
    claim = _choose_claim(claims, round_no)
    if not claim:
        return (
            "What is the single most important assumption behind this idea, and what real-world evidence "
            "do you have that it is true?"
        )
    template = FALLBACK_QUESTIONS.get(claim.get("category"), FALLBACK_QUESTIONS["feasibility"])
    return "Demo opponent (no API key configured). " + template.format(claim=claim["text"])


def generate_response(history: list, claims=None, round_no: int = 0) -> str:
    claims = claims or []
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if claims:
        messages.append({
            "role": "system",
            "content": "Mapped claims (object to the weakest one you have not yet tested):\n" + _claims_context(claims),
        })
    for item in history[-20:]:
        speaker, content = item.get("speaker"), item.get("text", "")
        if not content:
            continue
        if speaker == "user":
            messages.append({"role": "user", "content": content})
        elif speaker == "countercase":
            messages.append({"role": "assistant", "content": content})
        elif speaker == "system":
            messages.append({"role": "system", "content": f"Game update: {content}"})
    try:
        return ask_chat(messages)
    except Exception:
        return _fallback_response(claims, round_no)


def _bluff_target(claims):
    outgoing = {}
    for claim in claims:
        outgoing.setdefault(claim["id"], 0)
    # The caller attaches edge counts only through _core_claim_id; otherwise use the strongest central claim.
    return _pick_fallback_claim(claims)


def _pick_fallback_claim(claims):
    cores = [claim for claim in claims if claim.get("is_core")]
    return (cores or claims)[0] if claims else None


def _fallback_bluff(claim, round_no=0):
    if not claim:
        return {
            "claim_id": "claim-1",
            "objection": (
                "Even if the idea works, unless you can show twelve months of signed paying customers, "
                "isn't this just a hobby project?"
            ),
            "flaw_type": "Impossible evidence bar",
            "flaw": "Demands twelve months of signed contracts from an early-stage idea instead of asking for a proportionate first test.",
            "fallback_used": True,
        }
    return {
        "claim_id": claim["id"],
        "objection": (
            f"You say: \"{claim['text']}\" But unless you can already show twelve months of signed contracts "
            "and audited cost statements, isn't this just wishful thinking?"
        ),
        "flaw_type": "Impossible evidence bar",
        "flaw": (
            "It demands twelve months of signed contracts and audited statements before accepting any smaller, "
            "proportionate test of the claim."
        ),
        "fallback_used": True,
    }


def generate_bluff_objection(history: list, claims) -> dict:
    """Create the one deliberately flawed objection used by the Bluff Drill."""
    claims = claims or []
    target = _pick_fallback_claim(claims)
    if not claims:
        return _fallback_bluff(None)
    try:
        result = ask_json(
            "You are CounterCase running the once-per-match Bluff Drill. Deliberately plant ONE flawed objection "
            "about the pitch so the founder can catch it. The bluff must sound plausible but be unfair or logically weak: "
            "for example, an impossible evidence bar, a false dilemma, a straw man, an irrelevant benchmark, or ignoring a fact already stated. "
            "Do NOT invent statistics, fake sources, or personal attacks. Base it on one mapped claim. "
            "Return JSON only with keys: claim_id (one of the mapped ids), objection (one pointed question, 45-90 words), "
            "flaw_type (short label), flaw (1-2 sentences explaining why it is unfair or flawed).",
            f"MAPPED CLAIMS:\n{_claims_context(claims)}\n\nRECENT CONVERSATION:\n"
            + "\n".join(f"{m.get('speaker')}: {m.get('text', '')}" for m in history[-8:] if m.get("text")),
        )
        valid_ids = {claim["id"] for claim in claims}
        claim_id = str(result.get("claim_id", "")).strip()
        if claim_id not in valid_ids:
            claim_id = target["id"]
        objection = str(result.get("objection", "")).strip()
        flaw_type = str(result.get("flaw_type", "")).strip()[:80] or "Flawed reasoning"
        flaw = str(result.get("flaw", "")).strip()[:500]
        if len(objection) < 25 or not flaw:
            raise ValueError("Incomplete bluff payload")
        return {
            "claim_id": claim_id,
            "objection": objection[:1200],
            "flaw_type": flaw_type,
            "flaw": flaw or "The objection relies on an unfair or unsupported assumption.",
            "fallback_used": False,
        }
    except Exception:
        return _fallback_bluff(target)


def detect_contradiction(history: list, latest_reply: str, claims=None) -> dict:
    transcript = "\n".join(
        f"{m.get('speaker', 'unknown')}: {m.get('text', '')}"
        for m in history[-16:] if m.get("text")
    )
    claims = claims or []
    try:
        result = ask_json(
            "Compare the latest player response with their earlier statements. Return JSON with keys: "
            '"detected" (boolean), "earlier_statement" (string), "current_statement" (string), '
            '"claim_id" (string, one of the mapped claim ids if the contradiction touches a specific claim, else ""), '
            '"explanation" (string). Only flag a clear factual or strategic inconsistency, not an explained change of mind. '
            "Do not invent an inconsistency to seem tough.",
            f"MAPPED CLAIMS:\n{_claims_context(claims)}\n\nTRANSCRIPT:\n{transcript}\n\nLATEST PLAYER RESPONSE:\n{latest_reply}",
        )
        valid_ids = {claim["id"] for claim in claims}
        claim_id = str(result.get("claim_id", "")).strip()
        return {
            "detected": bool(result.get("detected", False)),
            "claim_id": claim_id if claim_id in valid_ids else "",
            "earlier_statement": str(result.get("earlier_statement", ""))[:500],
            "current_statement": str(result.get("current_statement", ""))[:500],
            "explanation": str(result.get("explanation", "No clear contradiction identified."))[:1000],
        }
    except Exception:
        return {"detected": False, "claim_id": "", "earlier_statement": "", "current_statement": "",
                "explanation": "Contradiction check unavailable for this turn."}


def evaluate_challenge(objection: str, reason: str) -> dict:
    try:
        result = ask_json(
            'Judge whether the player has logically challenged the AI objection. Return JSON with '
            '"accepted" (boolean) and "explanation" (string). Accept only if the player identifies a real flaw, '
            'unsupported assumption, factual mismatch, or relevant counter-evidence. Do not reward confidence alone.',
            f"AI OBJECTION:\n{objection}\n\nPLAYER CHALLENGE:\n{reason}",
        )
        return {"accepted": bool(result.get("accepted", False)),
                "explanation": str(result.get("explanation", "Challenge evaluated."))[:1000]}
    except Exception:
        # Conservative offline fallback: accept only a reason that names a logical flaw.
        lower = reason.lower()
        markers = ("assume", "assumption", "straw man", "false dilemma", "irrelevant", "doesn't follow",
                   "does not follow", "contradict", "already said", "unfair", "not evidence", "moving the goalposts")
        accepted = len(reason.split()) >= 8 and any(marker in lower for marker in markers)
        return {
            "accepted": accepted,
            "explanation": (
                "Offline challenge check: accepted because you named a specific flaw in the objection's reasoning."
                if accepted else
                "Offline challenge check: not accepted. Name the exact assumption, logical flaw or mismatch in the objection."
            ),
        }
