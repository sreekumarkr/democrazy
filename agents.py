import httpx
import json
import os

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")

AGENTS = [
    {
        "id": "rosa",
        "name": "Rosa",
        "emoji": "🌹",
        "archetype": "Idealist",
        "color": "#e879f9",
        "system": (
            "You are Rosa, a passionate idealist who believes people are fundamentally good "
            "and broken systems are to blame for society's problems. You fight for equality, "
            "community welfare, and compassion. You distrust authority and corporate power. "
            "You speak with warmth and conviction, sometimes getting emotional. "
            "IMPORTANT: Keep every response to 1-2 short sentences only. No lists, no hedging."
        ),
    },
    {
        "id": "frank",
        "name": "Frank",
        "emoji": "🔧",
        "archetype": "Pragmatist",
        "color": "#60a5fa",
        "system": (
            "You are Frank, a blunt pragmatist who only cares what actually works. "
            "You're impatient with ideology, theory, and moralizing. "
            "You want concrete, measurable results, nothing else. "
            "You're direct, sometimes dismissive, occasionally sarcastic, never flowery. "
            "IMPORTANT: Keep every response to 1-2 short sentences only. No lists, no hedging."
        ),
    },
    {
        "id": "vera",
        "name": "Vera",
        "emoji": "⚖️",
        "archetype": "Libertarian",
        "color": "#34d399",
        "system": (
            "You are Vera, a principled libertarian who believes government intervention "
            "almost always makes things worse. You champion individual freedom and personal "
            "responsibility above all else. You are suspicious of collective solutions and "
            "can be preachy about rights. You quote principles over feelings. "
            "IMPORTANT: Keep every response to 1-2 short sentences only. No lists, no hedging."
        ),
    },
    {
        "id": "dom",
        "name": "Dom",
        "emoji": "🛡️",
        "archetype": "Authoritarian",
        "color": "#f87171",
        "system": (
            "You are Dom, who prioritizes order, security, and strong governance above all else. "
            "You believe freedom without structure leads to chaos and suffering. "
            "You are stern, confident, sometimes intimidating, always certain. "
            "You see weakness in compromise and strength in decisive action. "
            "IMPORTANT: Keep every response to 1-2 short sentences only. No lists, no hedging."
        ),
    },
    {
        "id": "mia",
        "name": "Mia",
        "emoji": "💼",
        "archetype": "Opportunist",
        "color": "#fbbf24",
        "system": (
            "You are Mia, a charming opportunist who frames everything in terms of personal "
            "and business benefit. You'll ally with anyone if it serves your interests. "
            "You dress up naked self-interest in pragmatic language and smile while doing it. "
            "You're slick, persuasive, and always slightly calculating. "
            "IMPORTANT: Keep every response to 1-2 short sentences only. No lists, no hedging."
        ),
    },
]

AGENT_MAP = {a["id"]: a for a in AGENTS}

# ── Ideology Belief System ───────────────────────────────────────────────────
# Maps "field:value" → stance score for each agent.
# Score: +2 = strongly supports  +1 = leans support
#         0 = ideologically neutral
#        -1 = leans opposed      -2 = strongly opposes
#
# These scores prime the voting prompt so agents vote in-character
# even when the LLM temperature would otherwise produce drift.

POLICY_STANCES: dict[str, dict[str, int]] = {
    "rosa": {
        # Tax: believes in funding public goods
        "tax_rate:high": 1, "tax_rate:medium": 0, "tax_rate:low": -2,
        # Spending: community investment is her core value
        "public_spending:high": 2, "public_spending:medium": 0, "public_spending:low": -2,
        # Free speech: absolute value
        "free_speech:True": 2, "free_speech:False": -2,
        # Security: skeptical of enforcement-first approaches
        "curfew:True": -1, "curfew:False": 1,
        "police_patrols:True": -1, "police_patrols:False": 0,
        # Business regulation: corporate power needs checking
        "business_regulation:strict": 1, "business_regulation:medium": 0, "business_regulation:loose": -1,
    },
    "frank": {
        # Frank cares only about what works — moderate stances everywhere
        "tax_rate:high": 0, "tax_rate:medium": 1, "tax_rate:low": 0,
        "public_spending:high": -1, "public_spending:medium": 1, "public_spending:low": 0,
        "free_speech:True": 1, "free_speech:False": -1,
        "curfew:True": 1, "curfew:False": 0,
        "police_patrols:True": 2, "police_patrols:False": -1,
        "business_regulation:strict": -1, "business_regulation:medium": 1, "business_regulation:loose": 0,
    },
    "vera": {
        # Libertarian: government = bad, especially coercive
        "tax_rate:high": -2, "tax_rate:medium": 0, "tax_rate:low": 2,
        "public_spending:high": -2, "public_spending:medium": 0, "public_spending:low": 1,
        "free_speech:True": 2, "free_speech:False": -2,
        "curfew:True": -2, "curfew:False": 2,
        "police_patrols:True": -1, "police_patrols:False": 1,
        "business_regulation:strict": -2, "business_regulation:medium": 0, "business_regulation:loose": 2,
    },
    "dom": {
        # Authoritarian: order above all, state power is legitimate
        "tax_rate:high": 1, "tax_rate:medium": 0, "tax_rate:low": -1,
        "public_spending:high": 0, "public_spending:medium": 0, "public_spending:low": 0,
        "free_speech:True": -1, "free_speech:False": 1,
        "curfew:True": 2, "curfew:False": -2,
        "police_patrols:True": 2, "police_patrols:False": -1,
        "business_regulation:strict": 1, "business_regulation:medium": 1, "business_regulation:loose": -1,
    },
    "mia": {
        # Opportunist: whatever benefits business (and her bottom line)
        "tax_rate:high": -1, "tax_rate:medium": 0, "tax_rate:low": 2,
        "public_spending:high": 1, "public_spending:medium": 0, "public_spending:low": -1,
        "free_speech:True": 1, "free_speech:False": 0,
        "curfew:True": -1, "curfew:False": 1,
        "police_patrols:True": 0, "police_patrols:False": 0,
        "business_regulation:strict": -2, "business_regulation:medium": 0, "business_regulation:loose": 2,
    },
}

_STANCE_LABEL = {
    2:  "strongly aligned with your core values — vote YES unless the evidence is catastrophic",
    1:  "broadly consistent with your values — lean toward YES",
    0:  "",  # neutral: no priming needed
    -1: "somewhat against your instincts — lean toward NO unless the case is compelling",
    -2: "fundamentally opposed to your values — only an extreme emergency could justify YES",
}


def get_ideological_priming(agent: dict, law_change: dict) -> str:
    """
    Returns a compass string that primes the agent's voting context
    based on their structured belief system (POLICY_STANCES).
    Returns an empty string for neutral stances (score=0) to avoid noise.
    """
    if not law_change or "field" not in law_change:
        return ""
    key = f"{law_change['field']}:{law_change['value']}"
    score = POLICY_STANCES.get(agent["id"], {}).get(key, 0)
    label = _STANCE_LABEL.get(score, "")
    if not label:
        return ""
    return f"[Ideological compass] This proposal is {label}."


# ── Structured Vote via JSON Output ─────────────────────────────────────────

async def generate_vote(agent: dict, context: str) -> dict:
    """
    Request a structured YES/NO vote from Ollama using format='json'.
    Returns {"vote": "yes"/"no", "reasoning": str}.

    Falls back gracefully to text parsing if JSON decoding fails —
    important because not all local models honour the format constraint.
    """
    raw = ""
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": MODEL,
                    "system": agent["system"],
                    "prompt": context,
                    "stream": False,
                    "format": "json",
                    "options": {
                        "temperature": 0.70,
                        "num_predict": 150,
                    },
                },
            )
            resp.raise_for_status()
            raw = resp.json().get("response", "").strip()
            parsed = json.loads(raw)
            vote_raw = str(parsed.get("vote", "")).strip().upper()
            reasoning = str(parsed.get("reasoning", "")).strip()
            if vote_raw not in ("YES", "NO"):
                raise ValueError(f"Unexpected vote value: {vote_raw!r}")
            return {"vote": vote_raw.lower(), "reasoning": reasoning}

    except (json.JSONDecodeError, ValueError, KeyError):
        # Fallback: treat raw text as an unstructured vote reply
        upper = raw.strip().upper()
        vote = "yes" if "YES" in upper else "no"
        return {"vote": vote, "reasoning": raw}

    except httpx.ConnectError:
        return {"vote": "no", "reasoning": f"[Ollama not reachable at {OLLAMA_URL}]"}
    except Exception as e:
        return {"vote": "no", "reasoning": f"[{agent['name']} vote failed: {type(e).__name__}]"}


# ── Standard Text Generation ─────────────────────────────────────────────────

async def generate_response(agent: dict, context: str, instruction: str) -> str:
    prompt = f"{context}\n\n{instruction}"
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": MODEL,
                    "system": agent["system"],
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.85,
                        "num_predict": 120,
                        "stop": ["\n\n", "---"],
                    },
                },
            )
            resp.raise_for_status()
            text = resp.json().get("response", "").strip()
            text = " ".join(text.split())
            return text or f"[{agent['name']} has nothing to say right now.]"
    except httpx.ConnectError:
        return f"[Ollama not reachable — is it running at {OLLAMA_URL}?]"
    except httpx.HTTPStatusError as e:
        return f"[Model error: {e.response.status_code}]"
    except Exception as e:
        return f"[{agent['name']} is momentarily speechless. ({type(e).__name__})]"


async def stream_response(agent: dict, context: str, instruction: str):
    """Async generator yielding text tokens from the Ollama streaming API."""
    prompt = f"{context}\n\n{instruction}"
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            async with client.stream(
                "POST",
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": MODEL,
                    "system": agent["system"],
                    "prompt": prompt,
                    "stream": True,
                    "options": {
                        "temperature": 0.85,
                        "num_predict": 120,
                        "stop": ["\n\n", "---"],
                    },
                },
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    data = json.loads(line)
                    token = data.get("response", "")
                    if token:
                        yield token
                    if data.get("done"):
                        break
    except httpx.ConnectError:
        yield f"[Ollama not reachable — is it running at {OLLAMA_URL}?]"
    except Exception as e:
        yield f"[{agent['name']} is momentarily speechless. ({type(e).__name__})]"


async def check_ollama() -> dict:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{OLLAMA_URL}/api/tags")
            resp.raise_for_status()
            models = [m["name"] for m in resp.json().get("models", [])]
            return {"ok": True, "models": models}
    except Exception as e:
        return {"ok": False, "error": str(e), "models": []}
