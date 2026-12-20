import copy
import re

from app.ai.llm_client import ask_json
from app.content import SAMPLE_GRAPHS, SAMPLE_PITCHES

ALLOWED_CATEGORIES = {"demand", "cost", "feasibility", "competition", "distribution"}
ALLOWED_RELATIONS = {"requires", "enables", "drives", "supports"}

CATEGORY_WORDS = {
    "cost": ("cost", "price", "pricing", "margin", "cheap", "expensive", "fee", "₹", "$", "revenue", "per order", "per box"),
    "distribution": ("rider", "supplier", "delivery", "channel", "logistics", "reach", "partner", "supply"),
    "competition": ("competitor", "alternative", "unlike", "existing", "moat", "switch"),
    "demand": ("customer", "user", "student", "hosteller", "lecturer", "cafe", "buy", "pay", "adopt", "order", "demand", "market", "waitlist", "accept"),
    "feasibility": ("can ", "technology", "build", "app", "prototype", "operate", "accurate", "works", "privacy", "recognition", "compliance"),
}

PREREQUISITE_RANK = {"distribution": 0, "feasibility": 1, "cost": 2, "competition": 3, "demand": 4}


def _detect_category(text: str) -> str:
    lowered = text.lower()
    for category, words in CATEGORY_WORDS.items():
        if any(word in lowered for word in words):
            return category
    return "feasibility"


def _fallback_claims(pitch: str):
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", pitch.strip()) if len(p.strip()) >= 12]
    parts = parts or [pitch.strip()]
    claims = []
    for part in parts[:5]:
        text = part if part[-1] in ".!?" else f"{part}."
        claims.append({"id": f"c{len(claims) + 1}", "text": text, "category": _detect_category(part)})
    return claims


def _fallback_edges(claims):
    """Build a sensible prerequisite chain when the AI is unavailable."""
    ordered = sorted(
        range(len(claims)),
        key=lambda i: (PREREQUISITE_RANK.get(claims[i]["category"], 1), i),
    )
    edges = []
    for left, right in zip(ordered, ordered[1:]):
        source, target = claims[left], claims[right]
        edges.append({
            "source": source["id"],
            "target": target["id"],
            "relation": "supports",
            "rationale": f"{source['text'].rstrip('.')} is treated as a prerequisite for this claim.",
        })
    return edges


def _sample_graph_for(pitch: str):
    exact = pitch.strip().lower()
    for sample in SAMPLE_PITCHES:
        if sample["pitch"].strip().lower() == exact:
            graph = SAMPLE_GRAPHS[sample["id"]]
            return copy.deepcopy(graph), sample["id"]

    lowered = exact
    best = None
    for sample_id, graph in SAMPLE_GRAPHS.items():
        hits = sum(1 for keyword in graph["match"] if keyword in lowered)
        if hits >= 2 and (best is None or hits > best[0]):
            best = (hits, sample_id)
    if best:
        return copy.deepcopy(SAMPLE_GRAPHS[best[1]]), best[1]
    return None, None


def _path_exists(edges, start: str, goal: str) -> bool:
    adjacency = {}
    for edge in edges:
        adjacency.setdefault(edge["source"], []).append(edge["target"])
    stack = [start]
    seen = set()
    while stack:
        node = stack.pop()
        if node == goal:
            return True
        if node in seen:
            continue
        seen.add(node)
        stack.extend(adjacency.get(node, []))
    return False


def _clean_graph(claims, edges):
    """Keep only valid, acyclic edges and cap the graph at six dependencies."""
    valid_ids = {claim["id"] for claim in claims}
    clean_edges = []
    seen_pairs = set()
    for edge in edges:
        if not isinstance(edge, dict):
            continue
        source = str(edge.get("source", "")).strip()
        target = str(edge.get("target", "")).strip()
        if source not in valid_ids or target not in valid_ids or source == target:
            continue
        if (source, target) in seen_pairs:
            continue
        if _path_exists(clean_edges, target, source):
            continue
        relation = str(edge.get("relation", "supports")).lower().strip()
        if relation not in ALLOWED_RELATIONS:
            relation = "supports"
        clean_edges.append({
            "source": source,
            "target": target,
            "relation": relation,
            "rationale": str(edge.get("rationale", "")).strip()[:240] or "This prerequisite supports the dependent claim.",
        })
        seen_pairs.add((source, target))
        if len(clean_edges) >= 6:
            break
    return clean_edges


def analyse_pitch(pitch: str) -> dict:
    """Return testable claims plus directed dependency edges (source -> dependent target)."""
    try:
        result = ask_json(
            "You extract a dependency graph of testable claims from a startup pitch. Return JSON only: "
            '{"claims":[{"id":"c1","text":"...","category":"demand|cost|feasibility|competition|distribution"}],'
            '"dependencies":[{"source":"c4","target":"c3","relation":"requires|enables|drives|supports","rationale":"one short sentence"}]}. '
            "Extract 3 to 5 distinct claims that could be tested with evidence. Do not invent facts. "
            "A dependency source -> target means the TARGET DEPENDS ON the SOURCE: if the source fails, the target is weakened. "
            "Find real causal or prerequisite chains, for example: enough nearby riders -> low delivery cost -> low delivery fee -> weekly ordering. "
            "Prefer 2 to 5 meaningful edges; do not connect every claim in a meaningless list. Every edge must reference claim ids. "
            "The graph must be acyclic.",
            pitch,
        )
        raw_claims = result.get("claims", [])
        claims = []
        used_texts = set()
        for item in raw_claims[:5] if isinstance(raw_claims, list) else []:
            if not isinstance(item, dict):
                continue
            text = str(item.get("text", "")).strip()
            if len(text) < 8 or text.lower() in used_texts:
                continue
            category = str(item.get("category", "feasibility")).lower().strip()
            claims.append({
                "id": f"c{len(claims) + 1}",
                "text": text[:300],
                "category": category if category in ALLOWED_CATEGORIES else "feasibility",
                "_source_id": str(item.get("id", f"c{len(claims) + 1}")).strip(),
            })
            used_texts.add(text.lower())

        if 3 <= len(claims):
            id_map = {claim["_source_id"]: claim["id"] for claim in claims}
            raw_edges = result.get("dependencies", result.get("edges", []))
            clean_edges = []
            if isinstance(raw_edges, list):
                for edge in raw_edges[:10]:
                    if not isinstance(edge, dict):
                        continue
                    source = id_map.get(str(edge.get("source", "")).strip())
                    target = id_map.get(str(edge.get("target", "")).strip())
                    if source and target:
                        clean_edges.append({**edge, "source": source, "target": target})
            for claim in claims:
                claim.pop("_source_id", None)
            clean_edges = _clean_graph(claims, clean_edges)
            if not clean_edges:
                clean_edges = _fallback_edges(claims)
            return {"claims": claims, "edges": clean_edges, "source": "ai"}
    except Exception:
        pass

    sample_graph, _ = _sample_graph_for(pitch)
    if sample_graph:
        claims = sample_graph["claims"]
        edges = _clean_graph(claims, sample_graph["edges"])
        return {"claims": claims, "edges": edges, "source": "sample"}

    claims = _fallback_claims(pitch)
    edges = _clean_graph(claims, _fallback_edges(claims))
    return {"claims": claims, "edges": edges, "source": "fallback"}


def extract_claims(pitch: str):
    """Backward-compatible helper: return only the claim list."""
    return analyse_pitch(pitch)["claims"]
