# TownMind — Documentation

A local AI political simulator. Five citizens with clashing personalities debate real issues, pass laws, and live with the consequences — all powered by a local Ollama model.

---

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run the server
python app.py

# Open in browser
http://localhost:8000
```

**Requirements:** Python 3.10+, [Ollama](https://ollama.com) running locally with `gemma3:4b` pulled.

```bash
ollama pull gemma3:4b
```

---

## How It Works

Each round follows the same loop:

```
Event → Reactions → Proposal → Debate → Vote → Law changes → Stats update → repeat
```

1. **Event** — A news event fires based on the current town stats (crime rising, budget low, protests, etc.)
2. **Reactions** — All 5 citizens respond to the event in character
3. **Proposal** — The most relevant citizen proposes a specific law change
4. **Debate** — The other 4 citizens argue for or against it
5. **Vote** — Each citizen votes YES or NO with a reason
6. **Result** — Majority wins. If passed, the law updates and stats shift accordingly

---

## The Citizens

| Name | Archetype | Core Belief | Color |
|------|-----------|-------------|-------|
| 🌹 Rosa | Idealist | People are good, systems are broken | Purple |
| 🔧 Frank | Pragmatist | Only what works matters | Blue |
| ⚖️ Vera | Libertarian | Less government, always | Green |
| 🛡️ Dom | Authoritarian | Order before freedom | Red |
| 💼 Mia | Opportunist | Whatever benefits me | Yellow |

Each citizen is a distinct system prompt sent to the Ollama model. Their personalities shape how they react, what they propose, and how they vote.

---

## Laws

Six laws govern the town at any time. Each can be changed by a successful vote.

| Law | Options | Effect |
|-----|---------|--------|
| Tax Rate | low / medium / high | Affects budget and happiness |
| Curfew | on / off | Reduces crime, hurts freedom and happiness |
| Police Patrols | on / off | Reduces crime, costs budget |
| Free Speech | on / off | Affects freedom and happiness |
| Public Spending | low / medium / high | Affects happiness and budget |
| Business Regulation | loose / medium / strict | Affects budget |

---

## Town Stats

Four stats track the state of the town, each from 0–100.

| Stat | Good when... | Affected by... |
|------|-------------|----------------|
| 🔫 Crime | Low | Curfew, police patrols, randomness |
| 😊 Happiness | High | Taxes, spending, free speech |
| 💰 Budget | High | Tax rate, spending level, patrols |
| 🕊 Freedom | High | Free speech, curfew |

Stats update every round based on current laws plus a small random drift (±4). This means even stable laws produce gradual change over time.

---

## Events

Events are weighted randomly based on current stats. Higher-urgency situations produce more relevant events.

| Event | Triggers when | Proposes |
|-------|---------------|---------|
| Crime Wave | Crime > 45 | Impose curfew |
| Crime At Record Low | Crime < 35 | Lift curfew |
| Budget Crisis | Budget < 40 | Raise taxes |
| Tax Revolt | Happiness < 45 | Cut taxes |
| Underground Press | Freedom < 40 | Restore free speech |
| Business Boom | Budget > 65 | Raise public spending |
| Police Demand | Crime > 40 | Enable patrols |
| Austerity | Budget < 30 | Cut public spending |
| Deregulation Push | Happiness < 55 | Loosen business rules |
| Town Hall Meeting | Always | Return taxes to medium |
| Inequality Report | Happiness < 50 and Budget > 50 | Boost public spending |

The same event never fires twice in a row.

---

## The UI

Three panels update in real time via Server-Sent Events (SSE).

**Left — Town Feed**
A reverse-chronological news ticker of every event headline and vote result.

**Center — Debate Chamber**
- Character portraits glow when speaking, pulse when thinking
- Vote badges (✓/✗) appear on each portrait during voting rounds
- Speech bubbles stream in as each agent responds
- A result strip shows the vote outcome at the bottom

**Right — Governance**
- Active laws with color-coded values (green = good, yellow = caution, red = concerning)
- Stat bars for Crime, Happiness, Budget, and Freedom
- Laws flash when they change

The phase indicator in the header tracks where the simulation is: EVENT → REACTIONS → PROPOSAL → DEBATE → VOTING → next round.

---

## Configuration

| Environment variable | Default | Description |
|---------------------|---------|-------------|
| `OLLAMA_MODEL` | `gemma3:4b` | Any model available in your Ollama install |
| `OLLAMA_URL` | `http://localhost:11434` | Ollama server address |

```bash
# Use a different model
OLLAMA_MODEL=llama3.2 python app.py

# Remote Ollama instance
OLLAMA_URL=http://192.168.1.10:11434 python app.py
```

---

## Project Structure

```
townmind/
├── app.py          # FastAPI server, SSE stream, simulation loop
├── town.py         # Town state, laws, stats, event engine
├── agents.py       # 5 agent personas, Ollama API calls
├── index.html      # Complete game UI (vanilla JS, no framework)
├── requirements.txt
└── run.sh          # Convenience launcher
```

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Serves the UI |
| GET | `/stream` | SSE event stream |
| POST | `/start` | Start the simulation |
| POST | `/stop` | Stop the simulation |
| POST | `/reset` | Reset town to initial state |
| GET | `/config` | Model info and Ollama status |
| GET | `/state` | Current laws and stats |
