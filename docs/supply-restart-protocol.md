# Cautious restart experiment

Can faster verification after an idle period improve on the immediate error
penalty alone? Keep the optimizer, two-read ceiling, approval boundary and
[accuracy policy](supply-trust-factorial-protocol.md) fixed. Do not use the
previous quiet-period waiver. Freeze before scoring. Neither planner is live.

## Decision rule

Detect at least eight hours between decisions for the same audited source,
tenant and region. This matches the existing expiry of feedback weight.
The first assessment of a new audit starts normally. An incoming answer
does not reset the decision clock.

After a gap, set an affected source's action weight to zero. Keep optimizing
with available shipment facts and any other trusted regions. After locking
the plan, rank eligible restarting regions by total estimated delay hours
times hourly delay cost, summed over eligible shipments. Use up to two spare
reads, one per region, breaking ties by region. Wait at least four hours
between attempts for that source, including failed reads. The comparator
already has gradual decay and can probe one stale source per decision.

Allow fresh evidence to influence a later plan only after the trusted
verifier confirms a probe requested since the latest restart. The report
must be at most five minutes old when read and less than eight hours old at
verification. Missing, wrong, late pre-gap and duplicate confirmations
cannot reopen a lane. Retain accuracy penalties, the three-in-four pause,
audit expiry and request cap. Restoring normal scoring can still yield zero
weight. These timings are design choices for hourly simulated decisions.

## Comparisons

- Use 32 paired synthetic histories with audit seeds 150000–150031 and
  incident seeds 160000–160767. Development smoke index 888 is excluded.
  Each history has 24 decisions of 12 shipments. After six hourly warmup
  decisions with timely feedback, add nine hours of inactivity. Score the
  first returning decision and the next 17 separately.
- Keep all sources at 90% accuracy or drop one rotating region or all three
  to 10% at return. Cross with timely, 5.5-hour, 11.5-hour, variable, half
  at 5.5 hours, missing, selective and selective-plus-sample feedback.
  Reuse the [delivery rules](supply-trust-protocol.md) and same simulated
  worlds. Include uninterrupted timely traffic as an invariance check.
- Primary contrasts are the entire post-gap cost under timely healthy and
  timely all-region reversal conditions. Report penalty-only cost minus
  restart cost in SIM. Compare with shipment-only optimization as a second
  check. Resample complete paired histories 5,000 times for pointwise 95%
  intervals on mean differences. An interval crossing zero is inconclusive.
  No pooled winner. Inspect the other conditions for losses.
- Require identical pre-gap decisions, unchanged uninterrupted plans, exact
  shipment-only first actions after a global break, matched controls, fully
  accounted checks and no unsafe or unresolved actions. Count wrong reads,
  probes, source reopenings and action changes. A reopening means a source
  regained positive weight at least once. Verification expense is unpriced.
  This tests structured simulated feedback only, with no provider calls,
  deployment or change to release gates.
