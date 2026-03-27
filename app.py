import asyncio
import json
import random
import re
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse

from agents import AGENTS, AGENT_MAP, MODEL, generate_response, check_ollama
from town import TownState

# ── Free-form proposal helpers ───────────────────────────────────────────────
_LAW_OPTIONS = {
    "tax_rate":            ["low", "medium", "high"],
    "curfew":              ["on", "off"],
    "police_patrols":      ["on", "off"],
    "free_speech":         ["on", "off"],
    "public_spending":     ["low", "medium", "high"],
    "business_regulation": ["loose", "medium", "strict"],
}
_BOOL_FIELDS = {"curfew", "police_patrols", "free_speech"}
_PROPOSAL_OPTIONS = "\n".join(
    f"  {k} = {' | '.join(v)}" for k, v in _LAW_OPTIONS.items()
)


def _parse_proposal(text: str) -> dict | None:
    m = re.search(r'PROPOSE:\s*(\w+)\s*=\s*(\w+)', text, re.IGNORECASE)
    if not m:
        return None
    field, raw = m.group(1).lower(), m.group(2).lower()
    if field not in _LAW_OPTIONS:
        return None
    if field in _BOOL_FIELDS:
        if raw in ("on", "true", "yes"):
            value = True
        elif raw in ("off", "false", "no"):
            value = False
        else:
            return None
    else:
        if raw not in _LAW_OPTIONS[field]:
            return None
        value = raw
    descriptions = {
        "tax_rate":            f"Set tax rate to {value}",
        "curfew":              f"{'Impose' if value else 'Lift'} the curfew",
        "police_patrols":      f"{'Enable' if value else 'Disable'} police patrols",
        "free_speech":         f"{'Restore' if value else 'Restrict'} free speech",
        "public_spending":     f"Set public spending to {value}",
        "business_regulation": f"Set business regulation to {value}",
    }
    return {"field": field, "value": value, "description": descriptions[field]}

app = FastAPI(title="TownMind")

# ── Global state ────────────────────────────────────────────────────────────
town = TownState()
event_queues: list[asyncio.Queue] = []
simulation_task: asyncio.Task | None = None
is_running = False


# ── SSE helpers ─────────────────────────────────────────────────────────────
async def broadcast(event_type: str, data: dict):
    msg = f"data: {json.dumps({'type': event_type, **data})}\n\n"
    for q in list(event_queues):
        try:
            q.put_nowait(msg)
        except asyncio.QueueFull:
            pass


async def checked_sleep(seconds: float) -> bool:
    """Sleep in small chunks, return False immediately if sim stops."""
    step = 0.25
    elapsed = 0.0
    while elapsed < seconds:
        if not is_running:
            return False
        await asyncio.sleep(min(step, seconds - elapsed))
        elapsed += step
    return True


# ── Simulation loop ─────────────────────────────────────────────────────────
async def run_simulation():
    global is_running

    await broadcast("status", {"running": True})
    round_num = 0

    while is_running:
        try:
            round_num += 1
            await broadcast("round", {"round": round_num})

            # ── PHASE: EVENT ───────────────────────────────────────────────
            event = town.generate_event()
            await broadcast("phase", {"phase": "event", "label": "📰 EVENT"})
            await broadcast("event", {
                "headline": event["headline"],
                "description": event["description"],
                "icon": event["icon"],
            })
            await broadcast("news", {"text": event["headline"], "icon": event["icon"]})
            if not await checked_sleep(1.5):
                break

            # ── PHASE: REACTIONS ───────────────────────────────────────────
            await broadcast("phase", {"phase": "reaction", "label": "💬 REACTIONS"})
            reactions: dict[str, str] = {}

            for agent in AGENTS:
                if not is_running:
                    break
                await broadcast("typing", {"agent_id": agent["id"]})
                context = (
                    f"Town event: {event['description']}\n"
                    f"Current laws: {town.get_laws_summary()}\n"
                    f"Town status: {town.get_stats_summary()}"
                )
                text = await generate_response(
                    agent, context,
                    f"As {agent['name']}, react to this event in 1-2 sentences."
                )
                reactions[agent["id"]] = text
                await broadcast("speech", {
                    "agent_id": agent["id"],
                    "name": agent["name"],
                    "color": agent["color"],
                    "text": text,
                    "phase": "reaction",
                })
                if not await checked_sleep(0.6):
                    break

            if not is_running:
                break

            # ── PHASE: PROPOSAL ────────────────────────────────────────────
            await broadcast("phase", {"phase": "proposal", "label": "📜 PROPOSAL"})
            proposer_id = event.get("proposer_bias", random.choice(AGENTS)["id"])
            proposer = AGENT_MAP.get(proposer_id, random.choice(AGENTS))
            await broadcast("typing", {"agent_id": proposer["id"]})

            others_str = "; ".join(
                f"{AGENT_MAP[aid]['name']}: {r}"
                for aid, r in reactions.items()
                if aid != proposer["id"]
            )
            raw_proposal = await generate_response(
                proposer,
                (
                    f"Event: {event['description']}\n"
                    f"Current laws: {town.get_laws_summary()}\n"
                    f"Others said: {others_str}"
                ),
                (
                    "Propose ONE law change that fits your character and this situation.\n"
                    "Your FIRST line must be exactly: PROPOSE: field=value\n"
                    f"Valid fields:\n{_PROPOSAL_OPTIONS}\n"
                    "Then 1-2 sentences in your voice explaining why."
                ),
            )

            active_change = _parse_proposal(raw_proposal) or event["proposed_change"]
            proposal_text = re.sub(
                r'(?i)^PROPOSE:\s*\w+\s*=\s*\w+\s*\n?', '', raw_proposal
            ).strip() or active_change["description"]

            await broadcast("proposal", {
                "agent_id": proposer["id"],
                "name": proposer["name"],
                "color": proposer["color"],
                "text": proposal_text,
                "law_change": active_change,
            })
            if not await checked_sleep(1.5):
                break

            # ── PHASE: DEBATE ──────────────────────────────────────────────
            await broadcast("phase", {"phase": "debate", "label": "⚔️ DEBATE"})
            debate_log: list[str] = []

            for agent in AGENTS:
                if not is_running:
                    break
                if agent["id"] == proposer["id"]:
                    continue
                await broadcast("typing", {"agent_id": agent["id"]})

                prior = "\n".join(f"- {e}" for e in debate_log[-2:])
                context = (
                    f"Proposal by {proposer['name']}: {proposal_text}\n"
                    f"What's being voted on: {active_change['description']}\n"
                    f"Your reaction earlier: {reactions.get(agent['id'], '')}"
                )
                if prior:
                    context += f"\nWhat others just argued:\n{prior}"

                text = await generate_response(
                    agent,
                    context,
                    (
                        f"As {agent['name']}, argue FOR or AGAINST this proposal. 1-2 sentences."
                        + (" Respond directly to what was just said." if prior else "")
                    ),
                )
                debate_log.append(f"{agent['name']}: {text}")

                await broadcast("speech", {
                    "agent_id": agent["id"],
                    "name": agent["name"],
                    "color": agent["color"],
                    "text": text,
                    "phase": "debate",
                })
                if not await checked_sleep(0.6):
                    break

            if not is_running:
                break

            # ── PHASE: VOTING ──────────────────────────────────────────────
            await broadcast("phase", {"phase": "voting", "label": "🗳️ VOTING"})
            await broadcast("vote_start", {"proposal": active_change["description"]})

            votes: dict[str, str] = {}
            for agent in AGENTS:
                if not is_running:
                    break
                await broadcast("typing", {"agent_id": agent["id"]})
                vote_text = await generate_response(
                    agent,
                    (
                        f"Vote on: {active_change['description']}\n"
                        f"Proposed by {proposer['name']}: {proposal_text}\n"
                        f"Your stance: {reactions.get(agent['id'], '')}"
                    ),
                    "Start your reply with YES or NO (all caps), then give one short reason."
                )
                # Parse vote robustly
                upper = vote_text.strip().upper()
                vote = "yes" if upper.startswith("YES") else "no"
                votes[agent["id"]] = vote

                await broadcast("vote_cast", {
                    "agent_id": agent["id"],
                    "name": agent["name"],
                    "color": agent["color"],
                    "vote": vote,
                    "reason": vote_text,
                })
                if not await checked_sleep(0.4):
                    break

            if not is_running:
                break

            # ── RESULT ─────────────────────────────────────────────────────
            yes_count = sum(1 for v in votes.values() if v == "yes")
            no_count = len(votes) - yes_count
            passed = yes_count > no_count

            if passed:
                town.apply_law(active_change)
            town.update_stats(event, passed, active_change)

            await broadcast("vote_result", {
                "passed": passed,
                "yes": yes_count,
                "no": no_count,
                "proposal": active_change["description"],
                "law_change": active_change if passed else None,
            })

            result_headline = (
                f"✅ PASSED ({yes_count}–{no_count}): {active_change['description']}"
                if passed else
                f"❌ REJECTED ({yes_count}–{no_count}): {active_change['description']}"
            )
            await broadcast("news", {"text": result_headline, "icon": "🗳️"})
            await broadcast("state", {"laws": town.laws, "stats": town.stats})
            await broadcast("phase", {"phase": "idle", "label": "⏳ NEXT ROUND..."})

            if not await checked_sleep(4):
                break

        except asyncio.CancelledError:
            break
        except Exception as e:
            await broadcast("error", {"message": str(e)})
            if not await checked_sleep(3):
                break

    is_running = False
    await broadcast("status", {"running": False})
    await broadcast("phase", {"phase": "idle", "label": "⏸ IDLE"})


# ── Routes ──────────────────────────────────────────────────────────────────
@app.get("/")
async def root():
    return HTMLResponse((Path(__file__).parent / "index.html").read_text())


@app.get("/stream")
async def stream():
    queue: asyncio.Queue = asyncio.Queue(maxsize=100)
    event_queues.append(queue)

    async def generate():
        try:
            # Push initial state to new client
            init_payload = json.dumps({
                "type": "init",
                "agents": AGENTS,
                "laws": town.laws,
                "stats": town.stats,
                "running": is_running,
            })
            yield f"data: {init_payload}\n\n"

            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20)
                    yield msg
                except asyncio.TimeoutError:
                    yield 'data: {"type":"ping"}\n\n'
        except asyncio.CancelledError:
            pass
        finally:
            if queue in event_queues:
                event_queues.remove(queue)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@app.post("/start")
async def start():
    global simulation_task, is_running
    if not is_running:
        is_running = True
        simulation_task = asyncio.create_task(run_simulation())
    return {"status": "running"}


@app.post("/stop")
async def stop():
    global simulation_task, is_running
    is_running = False
    if simulation_task and not simulation_task.done():
        simulation_task.cancel()
        try:
            await simulation_task
        except asyncio.CancelledError:
            pass
    return {"status": "stopped"}


@app.post("/reset")
async def reset():
    global simulation_task, is_running, town
    is_running = False
    if simulation_task and not simulation_task.done():
        simulation_task.cancel()
    town = TownState()
    await broadcast("state", {"laws": town.laws, "stats": town.stats})
    await broadcast("reset", {})
    return {"status": "reset"}


@app.get("/config")
async def config():
    ollama = await check_ollama()
    return {
        "model": MODEL,
        "ollama_url": "http://localhost:11434",
        "ollama_ok": ollama["ok"],
        "available_models": ollama.get("models", []),
    }


@app.get("/state")
async def state():
    return {"laws": town.laws, "stats": town.stats, "running": is_running}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=False)
