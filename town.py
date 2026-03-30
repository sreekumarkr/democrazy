import random
from collections import defaultdict

INITIAL_LAWS = {
    "tax_rate": "medium",          # low / medium / high
    "curfew": False,               # True / False
    "police_patrols": False,       # True / False
    "free_speech": True,           # True / False
    "public_spending": "medium",   # low / medium / high
    "business_regulation": "medium",  # loose / medium / strict
}

INITIAL_STATS = {
    "crime": 48,       # high enough to trigger crime_wave + police_demand immediately
    "happiness": 50,   # triggers deregulation, inequality
    "budget": 52,
    "freedom": 65,
}

EVENT_TEMPLATES = [
    {
        "id": "crime_wave",
        "condition": lambda s: s["crime"] > 45,
        "weight": lambda s: s["crime"] / 20,
        "headline": "Crime Wave Hits Downtown",
        "description": "Three muggings in one night. Citizens are afraid to go out. The police chief is under pressure.",
        "icon": "🔫",
        "proposed_change": {"field": "curfew", "value": True, "description": "Impose a 10PM curfew"},
        "proposer_bias": "dom",
    },
    {
        "id": "lift_curfew",
        "condition": lambda s: s["crime"] < 35,
        "weight": lambda s: (35 - s["crime"]) / 15,
        "headline": "Crime At Record Low — Is Curfew Still Needed?",
        "description": "Crime has fallen sharply. Business owners say the curfew is hurting their livelihoods.",
        "icon": "🌙",
        "proposed_change": {"field": "curfew", "value": False, "description": "Lift the curfew"},
        "proposer_bias": "vera",
    },
    {
        "id": "budget_crisis",
        "condition": lambda s: s["budget"] < 40,
        "weight": lambda s: (40 - s["budget"]) / 10,
        "headline": "Town Budget Nearly Depleted",
        "description": "The municipal treasury is running dry. Services could be cut within weeks.",
        "icon": "💸",
        "proposed_change": {"field": "tax_rate", "value": "high", "description": "Raise taxes to HIGH"},
        "proposer_bias": "frank",
    },
    {
        "id": "tax_revolt",
        "condition": lambda s: s["happiness"] < 45,
        "weight": lambda s: (45 - s["happiness"]) / 10,
        "headline": "Citizens Stage Tax Revolt at Town Hall",
        "description": "Hundreds gathered outside town hall. 'We're taxed into poverty,' one protester shouted.",
        "icon": "✊",
        "proposed_change": {"field": "tax_rate", "value": "low", "description": "Cut taxes to LOW"},
        "proposer_bias": "vera",
    },
    {
        "id": "free_speech",
        "condition": lambda s: s["freedom"] < 40,
        "weight": lambda s: (40 - s["freedom"]) / 15,
        "headline": "Underground Press Defies Censorship",
        "description": "Banned pamphlets are spreading faster than ever. Suppression appears to be backfiring.",
        "icon": "📰",
        "proposed_change": {"field": "free_speech", "value": True, "description": "Restore free speech protections"},
        "proposer_bias": "rosa",
    },
    {
        "id": "business_boom",
        "condition": lambda s: s["budget"] > 65,
        "weight": lambda s: s["budget"] / 40,
        "headline": "Local Businesses Report Record Profits",
        "description": "A wave of prosperity. Entrepreneurs say it's time to reinvest in the community.",
        "icon": "📈",
        "proposed_change": {"field": "public_spending", "value": "high", "description": "Raise public spending to HIGH"},
        "proposer_bias": "rosa",
    },
    {
        "id": "police_demand",
        "condition": lambda s: s["crime"] > 40,
        "weight": lambda s: s["crime"] / 30,
        "headline": "500 Signatures Demand More Police Patrols",
        "description": "A neighborhood watch coalition delivered a petition. 'We don't feel safe walking home,' said one resident.",
        "icon": "👮",
        "proposed_change": {"field": "police_patrols", "value": True, "description": "Enable regular police patrols"},
        "proposer_bias": "dom",
    },
    {
        "id": "austerity",
        "condition": lambda s: s["budget"] < 30,
        "weight": lambda s: (30 - s["budget"]) / 8,
        "headline": "Town Faces Austerity — Cut Spending?",
        "description": "The council is desperate. Social programs may be slashed unless something changes fast.",
        "icon": "📉",
        "proposed_change": {"field": "public_spending", "value": "low", "description": "Cut public spending to LOW"},
        "proposer_bias": "frank",
    },
    {
        "id": "deregulation",
        "condition": lambda s: s["happiness"] < 55,
        "weight": lambda s: 0.8,
        "headline": "Entrepreneurs Call for Deregulation",
        "description": "A coalition of small business owners argues red tape is killing jobs and stifling innovation.",
        "icon": "🏗️",
        "proposed_change": {"field": "business_regulation", "value": "loose", "description": "Loosen business regulations"},
        "proposer_bias": "mia",
    },
    {
        "id": "town_hall",
        "condition": lambda s: True,
        "weight": lambda s: 1.0,
        "headline": "Town Hall Meeting Draws Record Crowd",
        "description": "Everyone has opinions and nobody agrees. The mayor looks exhausted.",
        "icon": "🏛️",
        "proposed_change": {"field": "tax_rate", "value": "medium", "description": "Return tax rate to MEDIUM"},
        "proposer_bias": "frank",
    },
    {
        "id": "inequality",
        "condition": lambda s: s["happiness"] < 50 and s["budget"] > 50,
        "weight": lambda s: 1.2,
        "headline": "Inequality Report Shocks the Town",
        "description": "New data shows the gap between rich and poor has widened sharply. Social tensions are rising.",
        "icon": "⚠️",
        "proposed_change": {"field": "public_spending", "value": "high", "description": "Boost public spending to address inequality"},
        "proposer_bias": "rosa",
    },
]


class TownState:
    MEMORY_DEPTH = 4

    def __init__(self):
        self.laws = dict(INITIAL_LAWS)
        self.stats = dict(INITIAL_STATS)
        self.last_event_id = None
        self._memories: dict = defaultdict(list)

    def record_round(self, agent_id: str, entry: str):
        mem = self._memories[agent_id]
        mem.append(entry)
        if len(mem) > self.MEMORY_DEPTH:
            mem.pop(0)

    def get_memory_context(self, agent_id: str) -> str:
        mem = self._memories[agent_id]
        if not mem:
            return ""
        return "Your memory of recent rounds:\n" + "\n".join(f"- {e}" for e in mem)

    def generate_event(self) -> dict:
        eligible = [e for e in EVENT_TEMPLATES if e["condition"](self.stats) and e["weight"](self.stats) > 0]
        if not eligible:
            eligible = EVENT_TEMPLATES  # fallback: all events

        weights = [max(e["weight"](self.stats), 0.01) for e in eligible]
        total = sum(weights)
        norm = [w / total for w in weights]

        # Avoid repeating the same event twice in a row
        candidates = [(e, w) for e, w in zip(eligible, norm) if e["id"] != self.last_event_id]
        if not candidates:
            candidates = list(zip(eligible, norm))

        events, probs = zip(*candidates)
        total2 = sum(probs)
        probs = [p / total2 for p in probs]

        event = random.choices(events, weights=probs)[0]
        self.last_event_id = event["id"]
        return event

    def apply_law(self, law_change: dict):
        if law_change and "field" in law_change:
            self.laws[law_change["field"]] = law_change["value"]

    def update_stats(self, event: dict, passed: bool, law_change: dict):
        """Evolve town stats based on current laws + some randomness."""
        s = self.stats
        l = self.laws

        # Curfew: reduces crime, hurts freedom & happiness
        if l["curfew"]:
            s["crime"] = max(0, s["crime"] - 6)
            s["freedom"] = max(0, s["freedom"] - 5)
            s["happiness"] = max(0, s["happiness"] - 3)
        else:
            s["crime"] = min(100, s["crime"] + 2)

        # Patrols: reduces crime, costs budget
        if l["police_patrols"]:
            s["crime"] = max(0, s["crime"] - 9)
            s["budget"] = max(0, s["budget"] - 4)

        # Tax effects
        if l["tax_rate"] == "high":
            s["budget"] = min(100, s["budget"] + 9)
            s["happiness"] = max(0, s["happiness"] - 6)
        elif l["tax_rate"] == "low":
            s["budget"] = max(0, s["budget"] - 6)
            s["happiness"] = min(100, s["happiness"] + 6)
        else:
            s["budget"] = min(100, s["budget"] + 2)

        # Public spending effects
        if l["public_spending"] == "high":
            s["happiness"] = min(100, s["happiness"] + 9)
            s["budget"] = max(0, s["budget"] - 9)
        elif l["public_spending"] == "low":
            s["happiness"] = max(0, s["happiness"] - 4)
            s["budget"] = min(100, s["budget"] + 3)

        # Free speech effects
        if l["free_speech"]:
            s["freedom"] = min(100, s["freedom"] + 3)
            s["happiness"] = min(100, s["happiness"] + 2)
        else:
            s["freedom"] = max(0, s["freedom"] - 8)
            s["happiness"] = max(0, s["happiness"] - 3)

        # Business regulation
        if l["business_regulation"] == "loose":
            s["budget"] = min(100, s["budget"] + 4)
            s["happiness"] = min(100, s["happiness"] + 2)
        elif l["business_regulation"] == "strict":
            s["budget"] = max(0, s["budget"] - 2)

        # Randomness
        for key in s:
            s[key] = max(0, min(100, s[key] + random.randint(-4, 4)))

    def get_laws_summary(self) -> str:
        l = self.laws
        parts = [
            f"Tax: {l['tax_rate']}",
            f"Curfew: {'yes' if l['curfew'] else 'no'}",
            f"Patrols: {'yes' if l['police_patrols'] else 'no'}",
            f"Free speech: {'yes' if l['free_speech'] else 'no'}",
            f"Spending: {l['public_spending']}",
            f"Business rules: {l['business_regulation']}",
        ]
        return ", ".join(parts)

    def get_stats_summary(self) -> str:
        s = self.stats
        return (
            f"Crime {s['crime']}/100, "
            f"Happiness {s['happiness']}/100, "
            f"Budget {s['budget']}/100, "
            f"Freedom {s['freedom']}/100"
        )
