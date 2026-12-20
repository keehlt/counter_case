import re

from app.ai.llm_client import ask_json

MONEY_RE = re.compile(r"(?:₹|Rs\.?\s?|INR\s?)\s?\d[\d,]*(?:\.\d+)?", re.I)


def _short(text: str, limit: int = 90) -> str:
    text = re.sub(r"\s+", " ", str(text or "").strip()).rstrip(".")
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"


def _audience(pitch: str) -> str:
    lower = (pitch or "").lower()
    if "hostel" in lower:
        return "hostel students"
    if "student" in lower:
        return "students"
    if "lecturer" in lower or "teacher" in lower:
        return "lecturers"
    if "cafe" in lower or "restaurant" in lower:
        return "cafe owners"
    if "patient" in lower:
        return "patients"
    if "farmer" in lower:
        return "farmers"
    if "customer" in lower or "user" in lower:
        return "potential customers"
    return "potential customers"


def _numbers_in(text: str):
    return re.findall(r"\d[\d,]*(?:\.\d+)?", text or "")


def _fallback_task(claim: dict, pitch: str) -> dict:
    text = claim["text"].strip()
    short = _short(text)
    lower = text.lower()
    pitch_lower = (pitch or "").lower()
    category = claim.get("category", "feasibility")
    audience = _audience(pitch)
    money = MONEY_RE.search(text)
    money_text = money.group(0).replace(" ", "") if money else ""
    is_contradicted = claim.get("status") == "contradicted"

    if category == "cost":
        if money_text:
            if "rider" in lower or "rider" in pitch_lower:
                task = (
                    f"Get written cost quotes from 3 nearby rider teams that meet the {money_text}-per-order ceiling, "
                    "then log actual delivery cost for one week."
                )
            elif "box" in lower or "packaging" in lower or "supplier" in pitch_lower:
                task = (
                    f"Get written quotes from 3 packaging suppliers that meet the {money_text}-per-box threshold "
                    "at 5,000 units, then run a one-week landed-cost test."
                )
            else:
                task = (
                    f"Get written quotes from 3 suppliers that meet the {money_text} threshold, "
                    "then run a one-week pricing and margin test with 10 real orders."
                )
        else:
            task = (
                f"Build a bottom-up unit-cost sheet for \"{short}\" and validate the two largest line items "
                "with written supplier quotes this week."
            )
        effort = "4 days"
    elif category == "distribution":
        if "supplier" in lower or "unit" in lower:
            task = (
                "Request a written quote and delivery schedule from 2 certified suppliers for 5,000 units per month; "
                "confirm lead time, deposit and quality-check terms."
            )
        else:
            task = (
                f"Contact 5 distribution partners for \"{short}\" and ask for a written one-week trial commitment; "
                "log response rate and cost per acquired customer."
            )
        effort = "5 days"
    elif category == "competition":
        task = (
            f"Call 5 {audience} who use an alternative today; ask what would make them switch and what would make them "
            "switch back. Record the exact price and reason for each."
        )
        effort = "3 days"
    elif category == "demand":
        if "privacy" in lower or ("camera" in lower and "accept" in lower):
            task = (
                "Test the camera-based attendance flow with 30 students; measure opt-out rate and run 10 short interviews "
                "about privacy concerns before pitching colleges."
            )
            effort = "1 week"
        elif "label" in lower or "premium" in lower:
            task = (
                "Run a one-week shelf test in 3 cafes with a clear compostable label and a 10% price premium; "
                "record how many customers still buy."
            )
            effort = "1 week"
        elif money_text:
            task = (
                f"Offer 10 {audience} a real order at {money_text} and record how many actually pay and repeat within one week; "
                "compare the result with the claim."
            )
            effort = "1 week"
        elif "density" in lower or "weekly orders" in lower or re.search(r"\b1,?000\b", lower):
            task = (
                "Ask 3 campus hostels or canteens for one week of anonymised order counts, then calculate the real "
                "weekly order density inside your 2 km delivery radius."
            )
            effort = "4 days"
        elif "twice" in lower or "order" in lower or "food" in lower or "delivery" in pitch_lower:
            task = (
                f"Interview 10 {audience} about their weekly food-delivery spend and order frequency; "
                "ask for last week's receipts and log how many ordered twice."
            )
            effort = "4 days"
        elif "pay" in lower or "adopt" in lower or "switch" in lower:
            task = (
                f"Run a one-week concierge test with 5 {audience}: ask for a real yes, a deposit or a signed trial, "
                "and record how many commit."
            )
            effort = "1 week"
        else:
            task = (
                f"Interview 10 {audience} about \"{short}\"; ask what they use today, what they paid last month, "
                "and whether they will commit to a one-week trial."
            )
            effort = "4 days"
    else:  # feasibility
        if "rider" in lower or "recruit" in lower:
            task = (
                "Recruit 5 nearby student riders for a two-week peak-hour trial and track fill rate for 20 posted shifts, "
                "including cancellations and cost per delivery."
            )
            effort = "1 week"
        elif "phone" in lower or "accurate" in lower or "recognition" in lower:
            task = (
                "Run an accuracy test on 10 low-end classroom phones across 60-student classes; report false positives, "
                "false negatives and average marking time."
            )
            effort = "1 week"
        elif "fresh" in lower or "leak" in lower or "45 minutes" in lower:
            task = (
                "Run a 45-minute leak and freshness test on 20 boxes across 3 cafe food types; score sogginess, "
                "leaks and temperature drop."
            )
            effort = "4 days"
        elif "setup" in lower or "minutes" in lower:
            task = (
                "Time 5 lecturers setting up the app from scratch without help; record minutes to first successful roll call "
                "and where each one got stuck."
            )
            effort = "3 days"
        else:
            task = (
                f"Run a one-week pilot of the riskiest step behind \"{short}\"; record success rate, time per run and failure modes."
            )
            effort = "1 week"

    if is_contradicted:
        task = "Resolve the contradiction first. " + task

    status = claim.get("status", "unproven")
    why = {
        "unproven": f"Turns {claim['id']} from unproven into checkable evidence.",
        "partial": f"Strengthens {claim['id']} from partial to strongly supported.",
        "strong": f"Stress-tests the strongest evidence behind {claim['id']}.",
        "contradicted": f"Clarifies the conflicting evidence on {claim['id']}.",
    }.get(status, f"Tests claim {claim['id']}.")

    return {"claim_id": claim["id"], "claim_text": text, "status": status, "task": task, "why": why, "effort": effort}


def plan_next_steps(claims: list, pitch: str) -> list:
    """Return one concrete, claim-specific validation task per claim."""
    claims = claims or []
    if not claims:
        return []
    fallback = [_fallback_task(claim, pitch) for claim in claims]
    try:
        result = ask_json(
            "You are a practical startup operator turning a pitch's unresolved claims into field tests. "
            "For EACH mapped claim, write ONE concrete task the founder can complete within 7 days on a tiny budget. "
            "Name the exact number of people or samples, the price or metric in the pitch when available, and the evidence to bring back. "
            "Never give generic advice like 'validate demand' or 'do more research'. "
            "Return JSON only: {\"tasks\":[{\"claim_id\":\"claim-1\",\"task\":\"...\",\"why\":\"one sentence\",\"effort\":\"e.g. 4 days\"}]}. "
            "Use every mapped claim id exactly once.",
            "PITCH:\n" + pitch + "\n\nCLAIMS:\n" + "\n".join(
                f"- {c['id']} [{c.get('category')}, {c.get('status')}]: {c['text']}" for c in claims
            ),
        )
        raw_tasks = result.get("tasks", [])
        by_id = {}
        if isinstance(raw_tasks, list):
            for item in raw_tasks:
                if not isinstance(item, dict):
                    continue
                claim_id = str(item.get("claim_id", "")).strip()
                task = str(item.get("task", "")).strip()
                if claim_id and len(task) >= 25:
                    by_id[claim_id] = {
                        "claim_id": claim_id,
                        "task": task[:500],
                        "why": str(item.get("why", "")).strip()[:240],
                        "effort": str(item.get("effort", "1 week")).strip()[:40],
                    }
        merged = []
        for base in fallback:
            ai_task = by_id.get(base["claim_id"])
            if ai_task:
                merged.append({**base, **ai_task})
            else:
                merged.append(base)
        return merged
    except Exception:
        return fallback
