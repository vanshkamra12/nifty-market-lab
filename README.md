# NIFTY Market Lab

**Financial data engineering, synthetic ML evaluation, and inspectable model risk.**

[![Tests](https://github.com/vanshkamra12/nifty-market-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/vanshkamra12/nifty-market-lab/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB)
![Data](https://img.shields.io/badge/data-synthetic%20only-287360)
![License](https://img.shields.io/badge/license-MIT-blue)

### [Try the interactive demo →](https://vanshkamra.me/nifty-market-lab/)

An independently runnable public showcase derived from my private NIFTY F&O project. Explore a streaming market workspace, inspect why a quote is rejected, run a real parser-driven fault replay, and examine a frozen ML experiment with logistic regression and a small neural network. No broker account or private data is needed.

![Synthetic workspace with explicit quality checks and an ATM observation inspector](docs/assets/workspace.jpg)

## Three ways to review the work

| Track | What actually runs | Start here |
|---|---|---|
| **Data engineering** | Bounded frame decoding, faults, gaps, publisher drops and cache invalidation | [Scenario runner](marketlab/scenarios.py), [decoder](marketlab/reader.py), [architecture](docs/architecture.md) |
| **Applied ML** | Trained logistic/MLP models on generated operational telemetry; held-out and stress evaluation | [Model card](docs/model-card.md), [frozen method](docs/ml-method.md), [artifacts](experiments/stream-risk-v1) |
| **Quantitative finance** | Guarded Black–76 pricing and before-cost spread payoff arithmetic | [Pricing](marketlab/pricing.py), [invariant tests](tests/test_contracts.py), [historical case studies](docs/research.md) |

[Project contribution and AI assistance](docs/project-story.md) · [Resume bullets and interview walkthrough](docs/resume.md) · [Provenance](docs/provenance.md) · [Limitations](docs/limitations.md)

## The engineering question

A screen can look healthy while one quote is missing or crossed. A consumer can see no sequence gap while a publisher drops data. An attractive payoff diagram can exist without a trading edge. This project keeps those distinctions explicit.

In the browser, inject missing/crossed/stale quotes or an unknown clock. The ATM inspector shows bid, ask, local age, computed mid and the reason for rejection. Separate repeatable controls inject gaps, publisher drops and reconnects. A reconnect clears quotes and waits for an explicit fresh batch.

The browser is a **standalone JavaScript simulation**. It does not execute Python or contact a market feed. It fetches only the committed synthetic ML report from the same site. The CLI and offline ML pipeline exercise the actual Python decoder.

## The ML experiment

**Question:** can past observable telemetry predict a new stream disruption in the next 30 seconds?

- **Data:** 96 independently seeded ten-minute sessions; 2,154 eligible decisions. This is generated operational data, not real market history.
- **Partitions:** 48 training, 16 validation, 16 test and 16 prescribed stress sessions. Overlapping windows remain together; no random row-level split.
- **Comparisons:** prevalence, a fixed age rule, logistic regression, a `(32,16)` ReLU MLP and a shuffled-label control.
- **Evaluation:** training-only preprocessing, validation-only alert thresholds, AP/Brier, incident-aware recall, false alerts/hour and session-bootstrap intervals.
- **Evidence:** a frozen spec, transparent JSON weights, held-out predictions, environment, hashes, leakage checks and an independent stored-metric verifier.

**The larger model did not win.** On ordinary-holdout AP, the MLP did not beat the age rule or logistic model. Prevalence had better Brier scores than the learned models. Also retained: an optimiser warning; the age rule breaking its alert budget under stress (7.875 false alerts/hour against a budget of 6); and the shuffled-label control showing apparent stress ranking skill (AP 0.628 vs prevalence 0.580). These are simulator results, not real-feed or finance-domain validation. [Full results and limitations](docs/model-card.md).

## Run the core — standard library only

Python **3.12+**:

```bash
git clone https://github.com/vanshkamra12/nifty-market-lab.git
cd nifty-market-lab
python -m marketlab --steps 12
python -m marketlab --scenario resilience
```

The basic JSONL generator labels every row synthetic. The resilience scenario passes fragmented/coalesced frames through the decoder, demonstrates gaps separately from publisher drops, suppresses invalid mids, stops later callbacks after a protocol fault, and invalidates cached quotes before a new epoch.

To serve the browser demo:

```bash
python -m http.server 8000 --bind localhost --directory docs
# Open http://localhost:8000
```

## Reproduce the ML lab — optional dependencies

The benchmark runs from a source checkout; its spec and data are not bundled into the core wheel.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r experiments/stream-risk-v1/requirements.txt
python -m marketlab.ml_lab --output artifacts/reproduction --no-docs
```

Use a new empty directory. Canonical and partial results are protected. CPU/library differences can change fitted weights; no cross-platform bit-identical refit is promised. The original run and all warnings remain immutable.

Verify the stored public results without training or installing ML packages:

```bash
python scripts/check_ml_artifacts.py
```

This independently recomputes AP, Brier and prevalence from saved predictions and verifies artifact/source hashes.

## Tests and release checks

```bash
python -m pip install -e '.[dev,ml]'
python -m pytest -q
node --test tests/web.test.mjs
python scripts/check_publication.py
npm ci
npm run test:browser
```

Playwright requires its Chromium installation (`npx playwright install chromium`). CI runs the actual browser cases on GitHub; it also builds a wheel and tests its installation in a clean environment outside the checkout. Core tests can run with `.[dev]`; optional ML mechanics skip if dependencies are absent. CI never regenerates or retrains the frozen benchmark.

## Architecture and boundaries

```mermaid
flowchart LR
  S[Synthetic wire producer] --> P[Bounded Python decoder]
  P --> Q[Explicit quote checks and fault replay]
  P --> F[Past-only synthetic telemetry features]
  F --> M[Fixed logistic / MLP experiment]
  M --> R[Versioned results and JSON weights]
  R --> B[Separate browser workspace]
  T[Unit, browser and wheel checks] -. verify .-> Q
```

The historical platform's broker, archival, news and registry connectors remain private and disconnected here. Prior historical studies are case-study summaries, not publicly reproduced return series. **No real or paper order engine, price forecast, validated real-world monitoring service or profitable strategy is claimed.**

## What an interviewer can inspect

- Callback ordering, handshakes, explicit EOF, bounded buffering and fault persistence.
- Extreme-input contracts, positive option time value, parity and saturated spread payoffs.
- Session-separated evaluation, future-mutation tests, transparent neural inference and a failed-complexity lesson.
- Real browser acceptance, installed-wheel verification, source/artifact hashes and secret-pattern checks.

Built by **[Vansh Kamra](https://github.com/vanshkamra12)** using AI-assisted development. [Authorship disclosure](docs/project-story.md). MIT-licensed code and generated synthetic artifacts; educational use, not investment advice.
