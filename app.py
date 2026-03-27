import asyncio
import json
import random
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse

from agents import AGENTS, AGENT_MAP, MODEL, generate_response, check_ollama
from town import TownState


def _with_memory(agent_id: str, context: str) -> str:
    mem = town.get_memory_context(agent_id)
    return f"{mem}\n\n{context}" if mem else context


def _build_memory_entry(
    agent_id: str,
    votes: dict,
    event: dict,
    passed: bool,
    stats_before: dict,
    stats_after: dict,
) -> str:
    vote = votes.get(agent_id, "abstain").upper()
    result = "PASSED" if passed else "REJECTED"

    labels = {"crime": "Crime", "happiness": "Happiness", "budget": "Budget", "freedom": "Freedom"}
    deltas = []
    for key, label in labels.items():
        d = stats_after[key] - stats_before[key]
        if abs(d) >= 2:
            deltas.append(f"{label}{'+' if d > 0 else ''}{d}")
    stats_str = ", ".join(deltas) or "no major changes"

    allies = [AGENT_MAP[a]["name"] for a, v in votes.items() if v == votes.get(agent_id) and a != agent_id and a in AGENT_MAP]
    opponents = [AGENT_MAP[a]["name"] for a, v in votes.items() if v != votes.get(agent_id) and a != agent_id and a in AGENT_MAP]
    social = (f" Agreed with: {', '.join(allies)}." if allies else "") + \
             (f" Opposed by: {', '.join(opponents)}." if opponents else "")

    return (
        f"\"{event['headline']}\" — voted {vote} on '{event['proposed_change']['description']}' "
        f"({result}). Stats: {stats_str}.{social}"
    )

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
                context = _with_memory(agent["id"], (
                    f"Town event: {event['description']}\n"
                    f"Current laws: {town.get_laws_summary()}\n"
                    f"Town status: {town.get_stats_summary()}"
                ))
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
            proposal_text = await generate_response(
                proposer,
                _with_memory(proposer["id"], (
                    f"Event: {event['description']}\n"
                    f"Current laws: {town.get_laws_summary()}\n"
                    f"Proposed change: {event['proposed_change']['description']}\n"
                    f"Others said: {others_str}"
                )),
                f"Propose this in your own voice: '{event['proposed_change']['description']}'. 1-2 sentences."
            )

            await broadcast("proposal", {
                "agent_id": proposer["id"],
                "name": proposer["name"],
                "color": proposer["color"],
                "text": proposal_text,
                "law_change": event["proposed_change"],
            })
            if not await checked_sleep(1.5):
                break

            # ── PHASE: DEBATE ──────────────────────────────────────────────
            await broadcast("phase", {"phase": "debate", "label": "⚔️ DEBATE"})

            for agent in AGENTS:
                if not is_running:
                    break
                if agent["id"] == proposer["id"]:
                    continue
                await broadcast("typing", {"agent_id": agent["id"]})
                text = await generate_response(
                    agent,
                    _with_memory(agent["id"], (
                        f"Proposal by {proposer['name']}: {proposal_text}\n"
                        f"What's being voted on: {event['proposed_change']['description']}\n"
                        f"Your reaction earlier: {reactions.get(agent['id'], '')}"
                    )),
                    f"As {agent['name']}, argue FOR or AGAINST this proposal. 1-2 sentences."
                )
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
            await broadcast("vote_start", {"proposal": event["proposed_change"]["description"]})

            votes: dict[str, str] = {}
            for agent in AGENTS:
                if not is_running:
                    break
                await broadcast("typing", {"agent_id": agent["id"]})
                vote_text = await generate_response(
                    agent,
                    _with_memory(agent["id"], (
                        f"Vote on: {event['proposed_change']['description']}\n"
                        f"Proposed by {proposer['name']}: {proposal_text}\n"
                        f"Your stance: {reactions.get(agent['id'], '')}"
                    )),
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

            stats_before = dict(town.stats)
            if passed:
                town.apply_law(event["proposed_change"])
            town.update_stats(event, passed, event["proposed_change"])

            for agent in AGENTS:
                town.record_round(
                    agent["id"],
                    _build_memory_entry(agent["id"], votes, event, passed, stats_before, town.stats),
                )

            await broadcast("vote_result", {
                "passed": passed,
                "yes": yes_count,
                "no": no_count,
                "proposal": event["proposed_change"]["description"],
                "law_change": event["proposed_change"] if passed else None,
            })

            result_headline = (
                f"✅ PASSED ({yes_count}–{no_count}): {event['proposed_change']['description']}"
                if passed else
                f"❌ REJECTED ({yes_count}–{no_count}): {event['proposed_change']['description']}"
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
