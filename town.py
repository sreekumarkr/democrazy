import random

INITIAL_LAWS = {
    "tax_rate": "medium",          # low / medium / high
    "curfew": False,               # True / False
    "police_patrols": False,       # True / False
    "free_speech": True,           # True / False
    "public_spending": "medium",   # low / medium / high
    "business_regulation": "medium",  # loose / medium / strict
}

INITIAL_STATS = {
    "crime": 48,
    "happiness": 50,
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

# ── Crisis Event Templates ───────────────────────────────────────────────────
# Triggered when a stat stays in the danger zone for CRISIS_ROUNDS_NEEDED
# consecutive rounds. These override normal weighted event selection.
CRISIS_ROUNDS_NEEDED = 3

CRISIS_EVENT_TEMPLATE: dict[str, dict] = {
    "crime": {
        "id": "crime_crisis",
        "headline": "CRISIS: Town Descends Into Lawlessness",
        "description": (
            "Three consecutive weeks of record violence. Shops are boarding up, families are "
            "leaving. The National Guard is being discussed in hushed tones at council."
        ),
        "icon": "🚨",
        "proposed_change": {
            "field": "police_patrols",
            "value": True,
            "description": "Deploy emergency police patrols immediately",
        },
        "proposer_bias": "dom",
    },
    "budget": {
        "id": "budget_crisis_escalated",
        "headline": "CRISIS: Municipal Government Faces Insolvency",
        "description": (
            "The town cannot make payroll next week. Water treatment, fire, and emergency "
            "services are hours from shutdown. This is no longer a warning — it is an emergency."
        ),
        "icon": "💀",
        "proposed_change": {
            "field": "tax_rate",
            "value": "high",
            "description": "Emergency tax hike to HIGH",
        },
        "proposer_bias": "frank",
    },
    "happiness": {
        "id": "happiness_crisis",
        "headline": "CRISIS: Civil Unrest Erupts Across the Town",
        "description": (
            "Three weeks of despair have snapped public patience. Windows are shattered, "
            "cars are burning. The town council is meeting in an undisclosed location."
        ),
        "icon": "🔥",
        "proposed_change": {
            "field": "public_spending",
            "value": "high",
            "description": "Emergency boost to public welfare spending",
        },
        "proposer_bias": "rosa",
    },
    "freedom": {
        "id": "freedom_crisis",
        "headline": "CRISIS: Underground Resistance Declares Open Defiance",
        "description": (
            "Three weeks of suppression have created a resistance movement that cannot be "
            "ignored. International press is watching. The town's reputation is at stake."
        ),
        "icon": "✊",
        "proposed_change": {
            "field": "free_speech",
            "value": True,
            "description": "Restore civil liberties immediately",
        },
        "proposer_bias": "vera",
    },
}

# Danger thresholds per stat (direction, threshold)
_DANGER: dict[str, tuple[str, int]] = {
    "crime":     ("gt", 75),
    "budget":    ("lt", 20),
    "happiness": ("lt", 25),
    "freedom":   ("lt", 20),
}


def _in_danger(stat: str, value: int) -> bool:
    direction, threshold = _DANGER[stat]
    return value > threshold if direction == "gt" else value < threshold


class TownState:
    def __init__(self):
        self.laws = dict(INITIAL_LAWS)
        self.stats = dict(INITIAL_STATS)
        self.last_event_id: str | None = None

        # Episodic memory: rolling record of the last 5 rounds
        self.history: list[dict] = []

        # Crisis escalation: counts consecutive rounds each stat stayed in danger
        self.crisis_counters: dict[str, int] = {k: 0 for k in _DANGER}

    # ── Episodic Memory ──────────────────────────────────────────────────────

    def record_round(
        self,
        round_num: int,
        headline: str,
        proposal: str,
        passed: bool,
        stats_before: dict,
    ) -> None:
        """
        Append a structured round record to the episodic memory.
        stat_deltas is computed from stats_before vs. current (post-update) stats.
        """
        stat_deltas = {k: self.stats[k] - stats_before[k] for k in self.stats}
        self.history.append({
            "round": round_num,
            "headline": headline,
            "proposal": proposal,
            "passed": passed,
            "stat_deltas": stat_deltas,
        })
        if len(self.history) > 5:
            self.history.pop(0)

    def get_memory_context(self) -> str:
        """
        Format the last 3 history records as a concise context string
        for injection into agent prompts.
        """
        if not self.history:
            return ""
        lines = ["[Town memory — recent rounds]:"]
        for rec in self.history[-3:]:
            outcome = "PASSED" if rec["passed"] else "REJECTED"
            notable = [
                f"{k}: {'+' if v >= 0 else ''}{v}"
                for k, v in rec["stat_deltas"].items()
                if abs(v) >= 4
            ]
            delta_str = ", ".join(notable) if notable else "minor fluctuations"
            lines.append(
                f"  Rd {rec['round']}: {rec['headline']} "
                f"→ {outcome} ({rec['proposal']}) | {delta_str}"
            )
        return "\n".join(lines)

    # ── Event Generation ─────────────────────────────────────────────────────

    def generate_event(self) -> dict:
        """
        Select the next event. Crisis events take priority when a stat has been
        in its danger zone for CRISIS_ROUNDS_NEEDED consecutive rounds.
        Falls back to weighted random selection from EVENT_TEMPLATES.
        """
        # Crisis escalation check — highest priority
        for stat in _DANGER:
            if (
                self.crisis_counters[stat] >= CRISIS_ROUNDS_NEEDED
                and _in_danger(stat, self.stats[stat])
            ):
                template = CRISIS_EVENT_TEMPLATE[stat]
                if template["id"] != self.last_event_id:
                    self.last_event_id = template["id"]
                    return template

        # Normal weighted selection
        eligible = [
            e for e in EVENT_TEMPLATES
            if e["condition"](self.stats) and e["weight"](self.stats) > 0
        ]
        if not eligible:
            eligible = EVENT_TEMPLATES

        weights = [max(e["weight"](self.stats), 0.01) for e in eligible]
        total = sum(weights)
        norm = [w / total for w in weights]

        # Avoid repeating the last event
        candidates = [(e, w) for e, w in zip(eligible, norm) if e["id"] != self.last_event_id]
        if not candidates:
            candidates = list(zip(eligible, norm))

        events, probs = zip(*candidates)
        total2 = sum(probs)
        probs = [p / total2 for p in probs]

        event = random.choices(events, weights=probs)[0]
        self.last_event_id = event["id"]
        return event

    # ── Law & Stat Mutation ──────────────────────────────────────────────────

    def apply_law(self, law_change: dict) -> None:
        if law_change and "field" in law_change:
            self.laws[law_change["field"]] = law_change["value"]

    def update_stats(self, event: dict, passed: bool, law_change: dict) -> None:
        """
        Evolve town stats based on current laws, cross-stat interactions,
        and bounded randomness. Also updates crisis_counters.
        """
        s = self.stats
        l = self.laws

        # ── Direct law effects ───────────────────────────────────────────────
        if l["curfew"]:
            s["crime"] = max(0, s["crime"] - 6)
            s["freedom"] = max(0, s["freedom"] - 5)
            s["happiness"] = max(0, s["happiness"] - 3)
        else:
            s["crime"] = min(100, s["crime"] + 2)

        if l["police_patrols"]:
            s["crime"] = max(0, s["crime"] - 9)
            s["budget"] = max(0, s["budget"] - 4)

        if l["tax_rate"] == "high":
            s["budget"] = min(100, s["budget"] + 9)
            s["happiness"] = max(0, s["happiness"] - 6)
        elif l["tax_rate"] == "low":
            s["budget"] = max(0, s["budget"] - 6)
            s["happiness"] = min(100, s["happiness"] + 6)
        else:
            s["budget"] = min(100, s["budget"] + 2)

        if l["public_spending"] == "high":
            s["happiness"] = min(100, s["happiness"] + 9)
            s["budget"] = max(0, s["budget"] - 9)
        elif l["public_spending"] == "low":
            s["happiness"] = max(0, s["happiness"] - 4)
            s["budget"] = min(100, s["budget"] + 3)

        if l["free_speech"]:
            s["freedom"] = min(100, s["freedom"] + 3)
            s["happiness"] = min(100, s["happiness"] + 2)
        else:
            s["freedom"] = max(0, s["freedom"] - 8)
            s["happiness"] = max(0, s["happiness"] - 3)

        if l["business_regulation"] == "loose":
            s["budget"] = min(100, s["budget"] + 4)
            s["happiness"] = min(100, s["happiness"] + 2)
        elif l["business_regulation"] == "strict":
            s["budget"] = max(0, s["budget"] - 2)

        # ── Cross-stat interactions ──────────────────────────────────────────
        # Suppression spiral: low freedom fuels underground crime
        if s["freedom"] < 30:
            s["crime"] = min(100, s["crime"] + int((30 - s["freedom"]) / 8))

        # Desperation effect: extreme unhappiness breeds lawlessness
        if s["happiness"] < 20:
            s["crime"] = min(100, s["crime"] + 5)

        # Order dividend: very low crime allows social trust to rebuild
        if s["crime"] < 15:
            s["happiness"] = min(100, s["happiness"] + 3)

        # Fiscal drag: budget surplus + spending neglect → stagnation & resentment
        if s["budget"] > 70 and l["public_spending"] == "low":
            s["budget"] = max(0, s["budget"] - 3)
            s["happiness"] = max(0, s["happiness"] - 2)

        # Freedom dividend: open societies attract investment and talent
        if s["freedom"] > 75:
            s["budget"] = min(100, s["budget"] + 3)

        # ── Randomness ───────────────────────────────────────────────────────
        for key in s:
            s[key] = max(0, min(100, s[key] + random.randint(-4, 4)))

        # ── Update crisis counters (post-randomness final values) ────────────
        for stat in _DANGER:
            if _in_danger(stat, s[stat]):
                self.crisis_counters[stat] += 1
            else:
                self.crisis_counters[stat] = 0  # stat recovered; reset streak

    # ── Summary Helpers ──────────────────────────────────────────────────────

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
