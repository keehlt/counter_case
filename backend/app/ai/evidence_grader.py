import re

from app.ai.llm_client import ask_json

STOPWORDS = {
    "about", "after", "again", "against", "almost", "also", "among", "because", "before", "being",
    "between", "could", "doing", "during", "every", "from", "further", "have", "having", "their",
    "there", "these", "they", "this", "those", "through", "under", "until", "where", "which",
    "while", "with", "would", "your", "ours", "will", "that", "than", "then", "them", "into",
    "more", "most", "some", "such", "only", "over", "very", "just", "each", "much", "many",
}

PRIMARY_SOURCE_TYPES = {
    "primary survey", "customer interviews", "a/b test or pilot", "company data",
    "academic study", "government data", "internal notes",
}

NEGATIVE_PATTERNS = (
    r"\bcontradict", r"\bfalse\b", r"\bdoes not\b", r"\bdid not\b", r"\bdo not\b",
    r"\bwon't\b", r"\bwill not\b", r"\bnever\b", r"\bno one\b", r"\b0 of\b", r"\bzero\b",
    r"\bunwilling\b", r"\brefused\b", r"\bnot true\b", r"\bopposite\b",
)


def format_evidence(evidence) -> str:
    if isinstance(evidence, str):
        return f"Finding: {evidence.strip()}"
    parts = [
        f"Finding: {str(evidence.get('finding', '')).strip()}",
        f"Source type: {str(evidence.get('source_type', 'Not stated')).strip()}",
        f"Source link: {str(evidence.get('source_link', 'Not provided')).strip()}",
        f"Sample size: {str(evidence.get('sample_size', 'Not stated')).strip()}",
        f"Date: {str(evidence.get('evidence_date', 'Not stated')).strip()}",
    ]
    return "\n".join(parts)


def _words(text: str):
    return {w.lower() for w in re.findall(r"[A-Za-z]{4,}", text or "") if w.lower() not in STOPWORDS}


def _has_number(value) -> bool:
    return bool(re.search(r"\d", str(value or "")))


def _fallback_grade(claim: str, evidence) -> dict:
    if isinstance(evidence, str):
        evidence = {"finding": evidence}
    finding = str(evidence.get("finding", "")).strip()
    source_link = str(evidence.get("source_link", "")).strip()
    source_type = str(evidence.get("source_type", "")).strip()
    sample_size = str(evidence.get("sample_size", "")).strip()
    evidence_date = str(evidence.get("evidence_date", "")).strip()

    claim_words = _words(claim)
    finding_words = _words(finding)
    overlap = claim_words & finding_words
    coverage = len(overlap) / max(1, len(claim_words))
    if not overlap:
        relevance = 1
    elif coverage < 0.2:
        relevance = 2
    elif coverage < 0.35:
        relevance = 3
    elif coverage < 0.5:
        relevance = 4
    else:
        relevance = 5

    findings_lower = finding.lower()
    # Specificity rewards concrete detail in the finding itself, not merely having filled a date field.
    numbers_in_finding = re.findall(r"\d[\d,]*(?:\.\d+)?", finding)
    specificity = 0
    if len(finding.split()) >= 8:
        specificity += 1
    if numbers_in_finding:
        specificity += 1
    if _has_number(sample_size):
        specificity += 1
    if re.search(r"\b(week|weekly|month|monthly|day|daily|last \d+|over \d+|per)\b", findings_lower):
        specificity += 1
    if len(numbers_in_finding) >= 2 or re.search(r"[₹$%]|\brs\.?\b", finding, re.I):
        specificity += 1
    specificity = min(5, specificity)

    # Verifiability rewards a real link plus independently checkable source metadata.
    verifiability = 0
    if re.match(r"https?://", source_link, re.I):
        verifiability += 2
    if source_type.lower() in PRIMARY_SOURCE_TYPES:
        verifiability += 1
    if _has_number(sample_size):
        verifiability += 1
    if evidence_date:
        verifiability += 1
    verifiability = min(5, verifiability)

    stance = "supports"
    if any(re.search(pattern, findings_lower) for pattern in NEGATIVE_PATTERNS):
        stance = "contradicts"
    elif relevance <= 1:
        stance = "mixed"

    weakest = min(
        (("relevance", relevance), ("specificity", specificity), ("verifiability", verifiability)),
        key=lambda item: (item[1], {"verifiability": 0, "specificity": 1, "relevance": 2}[item[0]]),
    )[0]

    suggestions = []
    if relevance <= 3:
        suggestions.append("Tie the finding directly to the claim and say whether it supports or contradicts it.")
    if specificity <= 3:
        suggestions.append("Add the exact number, customer segment and time period behind the finding (for example, \"41 of 60 hostellers ordered twice in the last 7 days\").")
    if verifiability <= 3:
        if not re.match(r"https?://", source_link, re.I):
            suggestions.append("Paste a public link to the raw survey sheet, report or dataset so a reviewer can check it.")
        elif source_type.lower() not in PRIMARY_SOURCE_TYPES:
            suggestions.append("Replace the secondary mention with the primary source: survey data, interview notes, a pilot log or a dataset.")
        else:
            suggestions.append("Attach the sample size, fieldwork date and page or section so a reviewer can locate the exact result.")
    if suggestions and weakest == "specificity" and len(suggestions) > 1:
        suggestions[0], suggestions[1] = suggestions[1], suggestions[0]
    if not suggestions:
        suggestions = ["Keep the raw source attached and repeat the test with a larger sample to confirm the result."]

    return {
        "relevance": relevance,
        "specificity": specificity,
        "verifiability": verifiability,
        "stance": stance,
        "explanation": (
            f"Heuristic grade (AI grader unavailable): the finding shares {len(overlap)} key "
            f"term(s) with the claim, and the source details give verifiability {verifiability}/5. "
            "Sources are not independently verified."
        ),
        "what_would_raise": suggestions[:3],
        "fallback_used": True,
    }


def grade_evidence(claim: str, evidence) -> dict:
    """Grade structured evidence. Returns 0–5 raw ratings plus explanation and advice."""
    evidence_text = format_evidence(evidence)
    try:
        result = ask_json(
            "Evaluate one structured evidence card against one startup claim. Return JSON with keys: "
            '"relevance" (integer 0-5), "specificity" (integer 0-5), "verifiability" (integer 0-5), '
            '"stance" ("supports"|"mixed"|"contradicts"), "explanation" (2-3 sentences), '
            '"what_would_raise" (array of 1 to 3 short, concrete actions). '
            "Relevance: does the finding directly address the claim? Specificity: does it contain concrete numbers, "
            "a customer segment and a time period? Verifiability: does it give a checkable link, named source type, "
            "sample size and date? Do not claim that you opened or independently verified a link. "
            "A missing link, missing sample or vague assertion must lower the score. "
            "Use stance 'contradicts' only when the finding explicitly conflicts with the claim, and 'mixed' when it is too weak or tangential to decide. "
            "For what_would_raise, prioritise the weakest dimension and refer to the missing element that would add the most points.",
            f"CLAIM:\n{claim}\n\nEVIDENCE CARD:\n{evidence_text}",
        )
        values = [max(0, min(5, int(round(float(result[k]))))) for k in ("relevance", "specificity", "verifiability")]
        stance = str(result.get("stance", "mixed")).lower().strip()
        if stance not in {"supports", "mixed", "contradicts"}:
            stance = "mixed"
        advice = result.get("what_would_raise", [])
        if isinstance(advice, str):
            advice = [advice]
        advice = [str(item).strip()[:240] for item in advice if str(item).strip()][:3] if isinstance(advice, list) else []
        fallback = _fallback_grade(claim, evidence)
        if not advice:
            advice = fallback["what_would_raise"]
        return {
            "relevance": values[0],
            "specificity": values[1],
            "verifiability": values[2],
            "total": sum(values),
            "stance": stance,
            "explanation": str(result.get("explanation", "Evidence evaluated.")).strip()[:1200],
            "what_would_raise": advice,
            "fallback_used": False,
        }
    except Exception:
        fallback = _fallback_grade(claim, evidence)
        fallback["total"] = fallback["relevance"] + fallback["specificity"] + fallback["verifiability"]
        return fallback
