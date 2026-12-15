# Synthetic stream-risk experiment: frozen method

This is a small educational ML experiment using generated operational telemetry. It does not forecast prices, establish a trading edge, validate a real feed or constitute original financial-market research. The existing periodic quote-fault demo is not its training dataset.

The machine-readable contract is [stream-risk-v1/spec.json](../experiments/stream-risk-v1/spec.json). Its hash is recorded before dataset generation and evaluation. The declared experiment is run once; unfavourable results and training warnings remain public.

## Data and information boundary

Generate 96 independent 600-second sessions: 48 training, 16 validation, 16 test and 16 prescribed stress sessions, with non-overlapping fixed seed ranges assigned before windows exist. Each session has stochastic arrivals, persistent bursts, bounded FIFO capacity and occasional independent failures. Overflow is publisher loss before sequence assignment; downstream loss produces sequence gaps. Stress sessions use lower capacity, more frequent bursts and more abrupt failures. These choices test simulator distribution shift, not real-world robustness.

Synthetic wire frames pass through the repository's actual `FramePump`. Features use only observable decoded ticks, local receipt timestamps, quote checks and statistics-counter increments. Generated queue contents, burst states, seeds, session identity and timestamps are excluded from model inputs. Local quote age measures simulated queue delay, not exchange latency. Features reset per independent connection; no cross-session state is retained.

Every ten seconds, after 60 seconds of history, forecast whether a sequence gap or publisher-drop increment will be observed in the next 30 seconds. A decision is eligible only if the preceding 30 seconds contain neither event. Windows without a complete future are discarded. Target timestamps describe when a loss becomes observable; they do not pretend to identify the unobserved moment of a downstream loss. The target is future disruption onset rather than the quote checker’s current label.

Features are event rate, interarrival standard deviation, mean and 90th-percentile quote age over 10/30/60 seconds; bad-quote fraction over 30 seconds; and gap/drop counts over 60 seconds. Training-only medians, explicit missing indicators and training-only standardisation support reproducible inference. No random row split is used: overlapping windows remain together in their original session.

## Fixed comparisons

Compare training prevalence, a fixed recent-age rule, regularised logistic regression and a `(32, 16)` ReLU MLP. The spec fixes every configuration. The MLP has no random internal validation or early-stopping split. A logistic model with training labels permuted once is a negative control. This control deliberately breaks feature/target association; it is not a separate market hypothesis.

There is no configuration search. Each model’s operating threshold is chosen on validation sessions alone to maximise episode-onset recall under six false alerts per session-hour, with fixed tie-breaks. Episodes, eligibility and the 60-second alert cooldown are defined in the spec. All ordinary test and stress scores use the frozen thresholds. No particular model is required to win.

## Evaluation and reproducibility

Report average precision beside positive prevalence, Brier score, eligible episode-onset recall, false alerts per session-hour, alert precision and correct-alert lead time. Row metrics and episode metrics answer different questions: overlapping positive windows do not count as separate incidents. Session-hour denominators include the full simulated session; coverage and eligible-incident counts are published. Whole-session bootstrap percentile intervals preserve within-session dependence. They describe uncertainty within this small simulator, not uncertainty about real feeds.

Publish the generated feature dataset, session metadata and observable incident times, held-out predictions, transparent JSON weights and preprocessing, results, environment and SHA-256 manifest. No pickle is used. A post-decision mutation check protects feature timing, and JSON inference is checked against fitted estimators. Training warnings, including incomplete optimiser convergence, are retained in the results.

The acceptance criterion is an inspectable, reproducible experiment with intact information boundaries and honest reporting. A weak model or unsuccessful negative control must be reported and investigated as a limitation; it must not trigger a regenerated favourable dataset.

## Implementation conventions recorded before the run

Process all ticks and the statistics frame at a decision timestamp before extracting its features. Every rolling interval uses `(t-window, t]`; population standard deviation uses only interarrival intervals whose two ticks are inside that interval. The 90th percentile uses sorted linear interpolation at position `0.9*(n-1)`. Gap/drop counts sum missing-message widths and observed counter increments, respectively. A quote is bad when the existing local quote checker returns any state other than `OBSERVED`, including stale quotes.

Each session has a fresh decoder, queue, counter baseline and alert cooldown. A source session has one connection epoch; there are no simulated reconnects in this experiment. Wire `recv_ts` values are integer epoch milliseconds; local receipt clocks and all age/features/horizons use seconds, with conversion before subtraction. All-missing training columns use an imputation median of zero. Missing-value flags are appended for all original columns; zero-variance columns have scale one. These conventions are fixed before any held-out results.

Undefined metrics and confidence limits are JSON `null`, with defined/undefined bootstrap-resample counts. Reports retain raw correct/false alert counts, total and eligible episodes, eligible decision count and stride-based eligible exposure, alongside full 600-second session exposure. Eligible exposure is descriptive sampling coverage, not a replacement for the false-alert denominator. Sudden failures need not have precursors; neither the stress false-alert budget nor a favourable shuffled-control outcome is guaranteed.

Artifacts identify RNG implementations/seeds, package versions, all resolved estimator parameters, class order `[0, 1]`, float64 precision, fitted preprocessing, source commit and source SHA-256 hashes. JSON inference is compared against fitted estimators in every split. The small mechanics tests use separate hand-built or eight-second fixtures and never run the frozen benchmark.

After installing the optional ML dependencies, run `python -m marketlab.ml_lab`. The command refuses to overwrite any generated artifact, including a partial run. To reproduce in a separate folder, use `python -m marketlab.ml_lab --output /tmp/stream-risk-reproduction --no-docs`. Only the canonical experiment folder can update the browser result, whose hash is included in the canonical manifest. Reproduction preserves the frozen method and seeds; it is not a new experiment or prospective validation. Runtime and process-memory fields can differ between machines.
