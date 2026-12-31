# Supply feedback comparison v1

Before scoring we decided to keep the feedback planner opt-in. Test whether it improves
the cost of actual simulated decisions, counting both delay and intervention spend.
The primary contrast is one deteriorating region with selective verification versus
the chronological planner on the same delivery process. This combines a local
failure with missing answers that disproportionately hide mistakes. Look for a
positive paired mean with a 95% bootstrap interval above zero. Inspect every other
condition for regressions, especially reliable sources and absent verification.
No assumed production prevalence, pooled winner, tuning or release conclusion.

## What changes

Use the same audited initial report model, costs, eligibility, optimizer and two
reads per incident. Each scoped report creates a verification request. Its key
includes tenant, region, source and observation time. Reject conflicting answers.
A trusted server supplies receipt time and delivers checks before the next later
decision. Order the last four answered reports by observation time, pausing
permanently on three errors. A new audit is required to reopen. Keep up to 64
reports per source for this bounded experiment, then fail closed to shipment facts.

Use the last eight requests aged at least an hour. Weight is (2 + answered) /
(2 + due) times freshness. The two initial successes soften small denominators.
Full freshness lasts two hours from the newest verified observation, initially
the first report. It declines linearly to zero at eight hours. These are design
choices for hourly decisions. Actual carrier service levels are unknown. Move the
probability of clear conditions toward 1/3 with this weight in both query
selection and intervention choice. Keep the original chance of seeing each
signal. At zero use shipment facts alone for that region. If one read remains,
probe the least recently read eligible stale region after four hours since its
last recorded request. No probe can change the current decision.

## Frozen experiment

- 24 independent synthetic histories, audit seeds 108000–108023. For each use
  24 hourly incidents of 12 shipments, seeds 110000–110575 in order. Reuse
  these 576 incidents across conditions. Use the existing storm-v3 simulator
  with shared shocks. Separate development smoke stream 888.
- Accuracy stays at 90% or drops to 10% starting at hour six in one rotating
  region or all three. No shock flag, outcome, future check or timing goes
  to the agent. The evaluator schedules only requested reports after decisions.
- Feedback arrives after 30 minutes, 5.5 hours, variable delays, half at 5.5
  hours, never, or after a blackout (omit hours 0–11, timely thereafter).
  Selective delivery returns 90% of correct and 10% of incorrect reports.
  A separate intervention adds guaranteed timely verification on a deterministic
  roughly one-in-four sample of requests regardless of correctness. Compare that
  arm directly with selective delivery on the same candidate. Count additional
  requests and answers. No price or availability is assumed for that service.
- Compare with the existing chronological planner, shipment-only optimizer and
  always waiting. Report baseline minus candidate SIM, including startup, and
  resample paired 24-hour streams 5,000 times for pointwise mean intervals.
  Track changed plans, wins/losses, wrong reads, pauses, recovery and pending
  checks. Abort on unsafe or unresolved actions and unaccounted feedback.
  Synthetic reports exercise the structured observation boundary. No LLM calls,
  execution, live carrier integration, real savings or release evidence.
