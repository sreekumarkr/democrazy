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
            # Clean up any stray newlines into a single space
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
