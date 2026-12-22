# Research case studies: evidence before a trading claim

These are summaries of previously recorded private-project studies, not new experiments or independently reproducible public return series. No market data, individual trade ledger, frozen spec body or result artifact is distributed here. Readers cannot fully reproduce the historical findings from this public repository. The runnable demonstrations use only synthetic data.

## 1. Call spreads across market states

**Question:** do bull or bear call spreads behave differently in regimes defined using information available before entry?

**Binding:** historical Trial 11 / H9, frozen spec hash `13c54851e59e31dd`. The original project records registration and completion on 2026-11-23 and an independent AI-assisted numerical review on 2026-12-03.

**Recorded verdict:** `INSUFFICIENT_POWER`. The summaries do not establish a profitable strategy. Historical data was previously exposed, and this was not a fresh prospective validation.

**Engineering and methodological challenge:** keep coverage/selection separate from outcome access. A daily file can contain decision inputs and later settlement fields together. Reading the entire file before a pre-outcome freeze breaks a strict access boundary even if the selection code never explicitly uses its exit column.

**Lesson:** define permitted field access, commit the selection population and audit reads. Statistical scarcity cannot be repaired by relabelling the same small sample as conclusive.

**Limits recorded in the independent AI-assisted review:** some conventions shared with original code; study-boundary completeness and some coverage/lot-rule flags were not independently checked. Numerical confirmation does not validate real execution.

## 2. Call buying with a put hedge

**Question:** in pre-entry bullish states, does adding a put to a call improve the comparison relative to call buying alone? A call-spread comparison also provided context.

**Binding:** historical Trial 12 / H10, frozen spec hash `2f960c74e54e411b`. The original project records registration and completion on 2026-11-24, and principal calculations confirmed with notes on 2026-11-30.

**Recorded verdict:** `NO_EDGE_FOUND`. This is historical closing-price-proxy research, not evidence that a retail order could realise the same prices.

**Methodological challenge:** a hedged portfolio can look better simply because some budget was moved out of a losing original position. The hedge's own contribution must be distinguished from that dilution effect.

**Lesson:** compare exposures explicitly, preserve the put leg's own contribution and avoid claiming equal contractual risk when exercise charges invalidate a simple payoff cap.

**Limits recorded in the independent AI-assisted review:** charge-law interpretations and boundary completeness were not independently established; some descriptive downside outputs were not recomputed. The public payoff chart deliberately excludes all costs and taxes and makes no contractual maximum-loss promise.

## From research platform to ML

The separate public [synthetic ML experiment](model-card.md) implements a future operational-disruption target, past-only features, session-level partitions, training-only preprocessing, baselines and stress evaluation. It does not extend or rerun the historical market studies. Real market forecasting would still need licensed data, dated costs and prospective validation; this simulator does not supply those.

## What is reproducible here

Synthetic parser faults, quote-state semantics, put–call parity and spread payoff identities are tested locally. They verify engineering and elementary model properties. They do not reproduce the historical studies or validate the realism of the synthetic quote generator.
