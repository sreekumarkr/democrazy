# Democrazy

**Of the agents. By the agents. For the agents.**

A fully agentic, local AI simulation where five ideologically distinct citizens debate, propose laws, vote, and live with the consequences — in real time. No humans in the loop.

![Democrazy simulation](https://img.shields.io/badge/status-active-brightgreen) ![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue) ![License: MIT](https://img.shields.io/badge/license-MIT-yellow)

---

## What is this?

Every round, something goes wrong in town — a crime wave, a budget crisis, a civil liberties crackdown. Five AI citizens react, one proposes a law change, the others debate it, and all five vote. The town evolves based on what passes.

The citizens:

| | Name | Archetype | Core belief |
|---|---|---|---|
| 🌹 | Rosa | Idealist | People are good; broken systems are to blame |
| 🔧 | Frank | Pragmatist | Only results matter; ideology is noise |
| ⚖️ | Vera | Libertarian | Government is almost always the problem |
| 🛡️ | Dom | Authoritarian | Order above all; weakness invites chaos |
| 💼 | Mia | Opportunist | Everything is personal gain dressed up as policy |

---

## Agentic AI Architecture

Democrazy is built around five modern agent design patterns:

### 1. Episodic Memory
Each agent receives a rolling summary of the last 3 rounds — what happened, what was proposed, what passed, and how the stats changed. Agents reference past failures and outcomes in their arguments.

### 2. Threaded Multi-Agent Dialogue
During debate, each agent sees the full transcript of what previous speakers said and responds to it directly. The 4th debater is entering a real conversation, not giving an independent statement.

### 3. Ideology-Anchored Voting (BDI Architecture)
Each agent has a `POLICY_STANCES` belief matrix mapping law changes to a stance score (−2 to +2). A compass string is injected into every voting prompt so agents vote in-character. Vera will almost never support a curfew. Dom almost always will.

### 4. Structured JSON Voting
Votes are requested via Ollama's `format:"json"` parameter, returning typed `{"vote": "YES"/"NO", "reasoning": "..."}` objects. Falls back gracefully to text parsing if the model doesn't comply.

### 5. Crisis Escalation State Machine
Each stat tracks consecutive rounds in its danger zone. After 3 rounds, normal weighted event selection is overridden and an escalated crisis event fires — forcing agents to confront a deteriorating situation before it's too late.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python · FastAPI · asyncio |
| Frontend | Vanilla JS · HTML · CSS |
| AI Inference | Ollama (local) |
| Default model | `gemma3:4b` (configurable) |
| Real-time comms | Server-Sent Events (SSE) |
| HTTP client | httpx (async) |

---

## Getting Started

### Prerequisites
- Python 3.10+
- [Ollama](https://ollama.ai) running locally
- The model pulled: `ollama pull gemma3:4b`

### Run

```bash
git clone https://github.com/sreekumarkr/democrazy.git
cd democrazy
./run.sh
```

Then open [http://localhost:8000](http://localhost:8000) and press **Start**.

**Use a different model:**
```bash
OLLAMA_MODEL=llama3.2 ./run.sh
```

**On macOS — double-click to launch:**
```bash
chmod +x start_townmind.command
```
Then double-click `start_townmind.command` in Finder.

---

## How a Round Works

```
📰 EVENT          Something goes wrong (or right) in town
      ↓
💬 REACTIONS      All 5 agents react — aware of the last 3 rounds
      ↓
📜 PROPOSAL       One agent (biased by event type) proposes a law change
      ↓
⚔️  DEBATE         The other 4 argue — each responding to prior speakers
      ↓
🗳️  VOTE           All 5 vote YES/NO via structured JSON — ideology anchors the decision
      ↓
📊 OUTCOME        Law changes if majority passes · stats update · round recorded to memory
      ↓
      └──────────── next round (crisis check first)
```

### Town Stats

| Stat | Target |
|---|---|
| 🔫 Crime | Lower is better |
| 😊 Happiness | Higher is better |
| 💰 Budget | Higher is better |
| 🕊️ Freedom | Higher is better |

Stats affect each other: suppressed freedom fuels crime, extreme unhappiness breeds lawlessness, high freedom attracts economic activity.

### Active Laws

Tax rate · Curfew · Police patrols · Free speech · Public spending · Business regulation

---

## Project Structure

```
democrazy/
├── app.py                   # FastAPI server · simulation orchestration loop
├── agents.py                # 5 agents · POLICY_STANCES · generate_vote · stream_response
├── town.py                  # TownState · episodic memory · crisis escalation · stat physics
├── index.html               # Frontend (single file · Vanilla JS · SSE client)
├── run.sh                   # Launch script
├── start_townmind.command   # macOS double-click launcher
├── requirements.txt
├── gameplay-diagram.html    # Visual gameplay walkthrough
├── architecture-diagram.html# Technical architecture diagram
└── DOCS.md                  # Detailed documentation
```

---

## Configuration

| Variable | Default | Description |
|---|---|---|
| `OLLAMA_MODEL` | `gemma3:4b` | Any model available in your Ollama install |
| `OLLAMA_URL` | `http://localhost:11434` | Ollama server address |

---

## Diagrams

Open these in a browser for a visual walkthrough:

- `gameplay-diagram.html` — how the game works (non-technical)
- `architecture-diagram.html` — full system architecture (technical)

---

## License

MIT
