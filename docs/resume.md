# Resume and interview evidence

These statements describe the public repository's implemented, inspectable work. Use only claims you can explain and demonstrate personally. The code and documentation were developed with AI assistance; no employment, degree or production-performance claim is implied.

## Project entry

**NIFTY Market Lab — Financial Data Engineering & Synthetic ML Evaluation**

Python · scikit-learn · NumPy · JavaScript · Playwright · GitHub Actions

[Demo](https://vanshkamra.me/nifty-market-lab/) · [Source](https://github.com/vanshkamra12/nifty-market-lab)

Choose two or three bullets suited to the role:

- Developed a bounded Python market-stream decoder and deterministic fault-replay harness with explicit reconnect/cache invalidation, missing-quote semantics and regression tests.
- Built a reproducible **synthetic** stream-disruption ML experiment comparing logistic regression and a two-hidden-layer neural network with baselines across 96 session-separated simulations.
- Evaluated calibration, ranking and incident alerts using training-only preprocessing, validation-only thresholds, held-out stress sessions and whole-session bootstrap uncertainty; retained model failures and negative-control limitations.
- Implemented CI checks for real browser flows, clean installed-wheel execution, source/artifact provenance and selected secret patterns.

Do not relabel synthetic decisions as real ticks, simulation AP as trading accuracy, or a small MLP as an LLM/deep-learning production platform. Do not claim profitable trading, model deployment, distributed training or independent human certification.

## Five-minute walkthrough

1. **0:00 — Problem.** Explain why a visually healthy screen is insufficient evidence of quote quality or stream completeness.
2. **0:45 — Product.** Inject a missing ask and inspect the rejected mid. Then inject publisher drops without a sequence gap.
3. **1:30 — State.** Reconnect, show cleared quotes and explain why an earlier epoch cannot silently carry into a new one.
4. **2:00 — ML design.** Explain the future-onset target, past-only features and why overlapping windows require whole-session splits.
5. **3:00 — Evaluation.** Compare MLP and simple baselines. Explain why AP and Brier can disagree, and why the negative control/stress result limits a strong skill claim.
6. **4:00 — Reproducibility.** Open model weights/manifest; run `python scripts/check_ml_artifacts.py` and a parser scenario.
7. **4:40 — Limits.** State that this is synthetic operational ML, with no market-return or deployment validation. Explain what prospective evidence a real deployment would need.

## Questions to prepare for

- Why is fitting preprocessing before a split a leak? Where is it prevented here?
- Why is row-level shuffling of overlapping windows inappropriate for validation?
- What does average precision measure? How is constant prevalence a useful reference?
- Why can a model rank cases reasonably but give poorly calibrated probabilities?
- Why use ReLU hidden layers and a sigmoid binary output? What objective does the classifier optimise?
- What does an MLP convergence warning mean, and why was the iteration cap not changed after observing holdouts?
- Why are interval estimates bootstrapped by session?
- What can a shuffled-label control establish, and why does its stress score deserve caution?
- Why is a two-leg payoff cap different from an all-in contractual loss guarantee?
- Which work was AI-assisted, and which technical decisions can you independently defend?
