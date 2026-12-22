# Architecture and failure boundaries

This repository is a selected public export, not a clone of the private deployment.

## Two independently runnable paths

**Python:** `python -m marketlab` generates deterministic synthetic NDJSON, feeds it through the derived `FramePump`, applies local quote checks and prints labelled observations. The public wire helper defines only a demo subset of the bus fields. No socket or broker is opened.

**Browser:** a static page uses its own seeded JavaScript generator and approximate Black–76 implementation. It illustrates an option chain, faults and payoff geometry. It does not execute the Python parser. Python and browser random sequences are different algorithms; the seed guarantees reproducibility within each implementation, not identical paths across them.

## Why the decoder matters

- **Handshake first:** data without a valid HELLO faults the connection.
- **Publisher identity:** `(pid, started_at)` identifies a connection epoch.
- **Bounded buffering:** a frame cannot exceed 16,384 bytes. This bounds pending frame memory, not the size of caller-owned input or callback state.
- **Event ordering:** the callback runs before the next frame in the same input chunk is decoded.
- **Receipt timestamps:** all frames completed by one call share that call's receipt times; this does not estimate exchange-to-user latency.
- **Sequence semantics:** increasing data sequences and gap width are tracked separately from statistics frames.
- **Fail closed:** protocol faults, callback errors, reentrant feeds and truncated EOF cannot silently resume. A new connection needs a new parser.
- **Local errors:** a malformed quote field can be reported on the observation without falsely classifying every instrument as corrupt.

The consumer must still respond to faults by invalidating state. A parser alone is not a reconnect manager, order engine or data-quality certification.

## Quality is layered

`marketlab.quality.check_quote` checks simulated local age, missing sides, finite positive prices and crossed quotes. `OBSERVED` means only that these local checks passed. It does not certify liquidity, matching contracts, depth, executable fills, session completeness or research eligibility. The two-second stale threshold is a demo setting, not a validated trading rule.

The browser preserves the distinction between sequence gaps and publisher ring drops. Injected counters stay visible until reset. Its reconnect scenario invalidates displayed quotes before the next generated update. These are explicit UI demonstrations; they are not production transport tests.

## Boundedness and observability

- Python parser: maximum incomplete frame 16 KiB; no retained event queue.
- Browser chart: latest 180 points.
- Browser journal: latest six entries.
- CLI: bounded `--steps` argument; records are accumulated up to that explicit cap before printing.
- No persistent browser storage, external scripts, analytics or live market requests. A same-origin request loads the committed synthetic ML report.

## The larger private platform

The source project includes broker ingestion, recording/compaction, quality audits, news integration and a research registry. Those systems motivate this showcase. Their operational status, connection details, private payloads and internal review history are not published. The original full-day paper-trading goal remains separate and is not represented as completed here.


### Decoder contract

The public decoder now normalises JSON recursion faults to `StreamProtocolError` and flags negative quantities as local data issues. Regression tests preserve fail-closed behaviour. These are documented public hardening changes; the original private project remains untouched. The observed-frame dataclass is frozen, but its `body` dictionary is mutable.

### Hosting

GitHub Pages deploys the `main` branch's `/docs` directory. Local serving requires `.mjs` to be delivered as JavaScript; if a custom OS MIME mapping interferes, correct that server mapping. No build step or server-side runtime is required for the hosted site.

## Offline synthetic ML path

The public stochastic telemetry simulator routes tick/statistics frames through `FramePump`, extracts past-only observable features, and compares fixed logistic/MLP classifiers to baselines. Complete sessions define train/validation/test/stress partitions before windows are constructed. Weights and preprocessing are JSON, never pickle. The browser displays a versioned report; it does not perform real-time model inference. [Frozen method](ml-method.md) · [Model card](model-card.md).
