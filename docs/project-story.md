# Project story and contribution

**Owner:** Vansh Kamra. **Focus:** Indian index derivatives, financial data engineering and reproducible research.

The private project began with a practical problem: obtain a consistent view of an option chain, preserve observations and understand whether a displayed number can be trusted. It expanded into recording, stream diagnostics, research tooling and the operational work needed to protect collected data.

This public export focuses on the parts a reviewer can inspect and run without private accounts. The original bounded decoder and pricing helpers are the starting point. Public hardening, parser-driven scenarios and a separately frozen synthetic ML experiment make the export independently inspectable. The private source and infrastructure remain untouched.

## Work represented

- Defining the NIFTY F&O research and market-desk requirements.
- Developing the platform with AI coding assistants, reviewing outputs and iterating on discovered failures.
- Exploring option structures while confronting costs, information timing, insufficient power and negative findings.
- Preparing a portable, inspectable demonstration with clear boundaries and reproducible synthetic examples.

## AI assistance

Claude Code and OpenAI Codex assisted with code generation, document drafting, debugging, test design and reviews. The public showcase was also assembled with AI assistance. This is not a claim that every line was written manually or that an AI review replaces human review.

The public project now includes trained logistic and small MLP classifiers for synthetic operational telemetry. These were added as a reproducible evaluation exercise, with frozen partitions and retained unfavourable outcomes. They do not predict market prices or establish real-world operational performance. The development process remains AI-assisted. See the [model card](model-card.md) and [interview evidence](resume.md).

## Five-minute interview walkthrough

1. Open the demo and explain why its generated quotes are explicitly labelled synthetic.
2. Inject a missing ask and a crossed quote. Explain why neither produces a valid mid.
3. Inject a publisher drop without a sequence gap. Explain why the counters answer different questions.
4. Open the parser and callback-order tests. Show how a later frame cannot silently enter an earlier callback's state.
5. Move the payoff premium. Explain why exposure arithmetic and a demonstrated trading edge are different claims.
6. Discuss one negative research finding and what additional evidence would have been needed.
