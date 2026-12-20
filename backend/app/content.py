"""Demo content used by the one-click sample pitches and offline fallbacks."""

SAMPLE_PITCHES = [
    {
        "id": "campus-food-delivery",
        "title": "Campus food delivery",
        "tagline": "₹15 delivery for hostellers, run by nearby student riders.",
        "pitch": (
            "Students on our campus will order food delivery at least twice a week. "
            "A ₹15 delivery fee is low enough to win orders from hostellers. "
            "We can keep delivery cost under ₹10 per order. "
            "That depends on recruiting enough nearby student riders for peak hours. "
            "Campus density gives us 1,000+ weekly orders within a 2 km radius."
        ),
    },
    {
        "id": "ai-attendance-app",
        "title": "AI attendance app",
        "tagline": "Sub-five-minute setup for lecturers, 30-second roll call.",
        "pitch": (
            "Lecturers will adopt our AI attendance app if setup takes under five minutes. "
            "Face recognition can mark a 60-student class in under 30 seconds. "
            "Students will accept continuous camera-based attendance without a privacy backlash. "
            "Colleges will pay ₹20,000 per department per year for the tool. "
            "The app can run accurately on low-end classroom phones."
        ),
    },
    {
        "id": "sustainable-packaging",
        "title": "Sustainable packaging",
        "tagline": "Compostable takeaway boxes at a 10% premium for cafes.",
        "pitch": (
            "Cafes will switch to our compostable packaging at a 10% price premium. "
            "Our packaging costs less than ₹12 per box at 5,000-unit volumes. "
            "We can secure 5,000 units per month from a certified supplier. "
            "Compostable boxes keep food fresh and leak-free for 45 minutes. "
            "Customers will pay the premium once cafes label it clearly."
        ),
    },
]


# Dependency direction: source -> target means "target depends on source".
SAMPLE_GRAPHS = {
    "campus-food-delivery": {
        "match": ["hostellers", "delivery fee", "student riders"],
        "claims": [
            {"id": "c1", "text": "Students on campus will order food delivery at least twice a week.", "category": "demand"},
            {"id": "c2", "text": "A ₹15 delivery fee is low enough to win orders from hostellers.", "category": "demand"},
            {"id": "c3", "text": "Delivery can cost under ₹10 per order.", "category": "cost"},
            {"id": "c4", "text": "We can recruit enough nearby student riders for peak hours.", "category": "feasibility"},
            {"id": "c5", "text": "Campus density can bring 1,000+ weekly orders within a 2 km radius.", "category": "demand"},
        ],
        "edges": [
            {"source": "c4", "target": "c3", "relation": "enables", "rationale": "Enough nearby riders keeps each delivery short and cheap."},
            {"source": "c5", "target": "c3", "relation": "enables", "rationale": "Order density makes batched, low-cost routes possible."},
            {"source": "c3", "target": "c2", "relation": "enables", "rationale": "A sub-₹10 delivery cost is what allows a ₹15 fee."},
            {"source": "c2", "target": "c1", "relation": "drives", "rationale": "A low delivery fee makes twice-weekly ordering realistic for hostellers."},
        ],
    },
    "ai-attendance-app": {
        "match": ["attendance", "face recognition", "lecturers"],
        "claims": [
            {"id": "c1", "text": "Lecturers will adopt the app if setup takes under five minutes.", "category": "demand"},
            {"id": "c2", "text": "Face recognition can mark a 60-student class in under 30 seconds.", "category": "feasibility"},
            {"id": "c3", "text": "Students will accept camera-based attendance without a privacy backlash.", "category": "demand"},
            {"id": "c4", "text": "Colleges will pay ₹20,000 per department per year for the tool.", "category": "cost"},
            {"id": "c5", "text": "The app can run accurately on low-end classroom phones.", "category": "feasibility"},
        ],
        "edges": [
            {"source": "c2", "target": "c1", "relation": "enables", "rationale": "Fast automatic marking makes sub-five-minute setup credible."},
            {"source": "c3", "target": "c1", "relation": "requires", "rationale": "Lecturer adoption depends on students accepting camera-based attendance."},
            {"source": "c2", "target": "c4", "relation": "drives", "rationale": "Accurate automatic marking is the core value colleges would pay for."},
            {"source": "c3", "target": "c4", "relation": "requires", "rationale": "Privacy acceptance is a precondition for a paid college-wide rollout."},
            {"source": "c5", "target": "c2", "relation": "requires", "rationale": "Accurate recognition on low-end phones is required for the 30-second claim."},
        ],
    },
    "sustainable-packaging": {
        "match": ["compostable", "packaging", "per box"],
        "claims": [
            {"id": "c1", "text": "Cafes will switch to compostable packaging at a 10% price premium.", "category": "demand"},
            {"id": "c2", "text": "Our packaging costs under ₹12 per box at 5,000-unit volumes.", "category": "cost"},
            {"id": "c3", "text": "We can secure 5,000 units per month from a certified supplier.", "category": "distribution"},
            {"id": "c4", "text": "Compostable boxes keep food fresh and leak-free for 45 minutes.", "category": "feasibility"},
            {"id": "c5", "text": "Customers will accept the price premium when cafes label it clearly.", "category": "demand"},
        ],
        "edges": [
            {"source": "c3", "target": "c2", "relation": "enables", "rationale": "Supplier volume is what unlocks the sub-₹12 unit cost."},
            {"source": "c2", "target": "c1", "relation": "enables", "rationale": "A viable per-box cost is required before cafes can absorb a 10% premium."},
            {"source": "c4", "target": "c1", "relation": "requires", "rationale": "Cafes will not switch unless the packaging performs on freshness and leaks."},
            {"source": "c4", "target": "c5", "relation": "supports", "rationale": "Clear labelling only works if the box visibly performs."},
            {"source": "c5", "target": "c1", "relation": "drives", "rationale": "Cafe switching depends on diners paying the premium."},
        ],
    },
}
