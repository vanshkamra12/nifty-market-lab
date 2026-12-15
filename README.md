# NIFTY Market Lab

**Market-data engineering and options research, with uncertainty made visible.**

[![Tests](https://github.com/vanshkamra12/nifty-market-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/vanshkamra12/nifty-market-lab/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB)
![Demo](https://img.shields.io/badge/demo-synthetic%20only-287360)
![License](https://img.shields.io/badge/license-MIT-blue)

### [Open the interactive demo →](https://vanshkamra12.github.io/nifty-market-lab/)

A public, self-contained showcase of components from my private NIFTY F&O research platform. It combines a hardened stream decoder derived from the original project with a new synthetic market workspace, quote-quality checks and an options payoff sandbox. No account, token or market-data subscription is needed.

![Synthetic market workspace: generated index path, quote-quality scenarios and option chain](docs/assets/workspace.jpg)

## Start here

| If you want to… | Go to… |
| --- | --- |
| Try the product in a browser | [Interactive synthetic desk](https://vanshkamra12.github.io/nifty-market-lab/) |
| Understand the engineering | [Architecture and boundaries](docs/architecture.md) |
| Review actual extracted code | [Bounded frame decoder](marketlab/reader.py), [pricing helpers](marketlab/pricing.py) |
| Inspect failure handling | [Decoder tests](tests/test_reader.py), [quote and payoff tests](tests/test_models.py) |
| Understand the research | [Two research case studies](docs/research.md) |
| Understand authorship and provenance | [Project story](docs/project-story.md), [provenance](docs/provenance.md) |
| Know what is unfinished | [Capabilities and limitations](docs/limitations.md) |

## The problem

An option-chain screen can look healthy while individual quotes are missing, old or crossed. A gap-free consumer sequence can coexist with publisher-side drops. A strategy can have an attractive payoff diagram without an executable edge.

This project makes those distinctions inspectable rather than hiding them behind a single green status.

## What you can try

- **Replay a synthetic desk.** Generated index levels and Black–76 model option prices update locally. Seed 42 makes the browser path reproducible within that simulator.
- **Inject faults.** Remove an ask, cross a quote, increase its simulated age, inject a sequence gap, add publisher drops or start a new connection epoch.
- **Inspect the boundary.** Missing or invalid quotes do not produce a mid. Past stream gaps stay visible until reset.
- **Explore call spreads.** Adjust the net premium and compare mirrored bull/bear expiry payoffs. All values are before costs and taxes; no trading performance is implied.
- **Run the derived Python core.** Test fragmented input, bounded buffers, bad handshakes, sequence ordering, callback faults and truncated EOF.

The browser is a **standalone JavaScript simulation**. It does not invoke the Python decoder or connect to the private production system. The CLI exercises that decoder with synthetic frames.

## Run locally

Python **3.12 or newer**. The runtime uses only the standard library.

```bash
git clone https://github.com/vanshkamra12/nifty-market-lab.git
cd nifty-market-lab
python -m marketlab --steps 12
```

The JSON Lines output labels every observation `"synthetic": true`. Every fifth tick is crossed and every seventh tick has a missing ask, with missing-side injection taking precedence on overlaps.

To serve the browser demo:

```bash
python -m http.server 8000 --bind localhost --directory docs
# Open http://localhost:8000
```

Run the checks:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest -q
python scripts/check_publication.py
node --test tests/web.test.mjs  # Node.js 22+; no npm packages
```

## Architecture at a glance

```mermaid
flowchart LR
  S[Synthetic NDJSON producer] --> P[Extracted Python FramePump]
  P --> Q[Local quote checks]
  Q --> O[Explicit JSONL observations]
  B[Separate browser simulator] --> D[Interactive synthetic desk]
  T[Synthetic tests] -. falsify .-> P
  T -. verify invariants .-> Q
```

The original platform also contains ingestion, archival, news and research infrastructure. Those private connectors and datasets are intentionally outside this public export. The diagram describes what actually runs here.

## Research lessons

Two historical studies in the original project investigated call spreads across regimes and adding a put hedge to call buying. Their recorded verdicts were **INSUFFICIENT_POWER** and **NO_EDGE_FOUND**, respectively. They used historical closing-price proxies and do not establish an executable trading edge. [Trial/spec bindings and limits](docs/research.md).

The useful work was defining information availability, preserving missingness, accounting for costs and recognising when evidence could not support a conclusion. This showcase does not rerun either study or distribute its source market data.

## What this project demonstrates

**Python engineering:** incremental parsing, explicit failure semantics, deterministic fixtures and bounded state.

**Finance:** forward-based option pricing, put–call parity, spread exposure and payoff/cost distinctions.

**Research practice:** point-in-time design, prior-exposure disclosure, independent checks and honest negative results.

**Product communication:** an inspectable interface that distinguishes observation from acceptance.

This is **not a trained ML system**. AI coding assistants supported implementation, research organisation and reviews; there is no claimed predictive AI model. [Authorship and AI assistance](docs/project-story.md).

## Scope and status

| Component | Status in this repository |
| --- | --- |
| Frame decoder | Derived and hardened implementation, synthetic tests included |
| Black–76 price helpers | Derived functions with explicit numeric contracts and invariant tests |
| Quote checks and CLI | New portable showcase implementation |
| Browser workspace | New synthetic simulation, not a real feed |
| Historical studies | Case-study summaries only; private artifacts not exported |
| Live broker, news and cloud infrastructure | Disconnected; operational availability is not claimed |
| Full-day multi-strategy paper trading / real orders | Not implemented here |
| Trained ML forecasts / validated profitability | Not claimed |

Built by **[Vansh Kamra](https://github.com/vanshkamra12)** using AI-assisted development. MIT-licensed code. Synthetic examples only; not investment advice.
