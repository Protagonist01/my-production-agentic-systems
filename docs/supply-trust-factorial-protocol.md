# Supply trust experiment v2

Keep the planner opt-in. Freeze before scoring. Preserve the [v1
protocol](supply-trust-protocol.md), settlement history, shadow-only authority
and two-read limit. Change only two switches.

| Policy | Immediate error penalty | Protect quiet periods |
| --- | --- | --- |
| v1 | off | off |
| accuracy | on | off |
| quiet | off | on |
| both | on | on |

A mistake counts as a delivered check. Until a subsequent answer confirms a
later observation, compute trust as if this mistake were unanswered and halve
that weight per outstanding mistake. Even a late error therefore cannot boost
trust through freshness or coverage. Duplicate deliveries do nothing. A correct
older report cannot clear a newer error. Retain the latch at three errors out
of four verified observations, regardless of this shorter penalty.

Quiet protection waives freshness decay when all requests at least an hour old
have supporting answers. Inspect the entire bounded request history for this
condition, including overdue checks outside the eight-check coverage window.
With both switches on, outstanding errors do not supply support. The audit
expiry, request cap, pause and report expiry always take precedence. The 50%
penalty and one-success recovery are experimental design choices.

## Evaluation

24 paired simulated days, audit seeds 120000–120023, storm seeds
125000–125575. Each has 24 decisions of 12 shipments. Use index 888 for
development only. Reuse the same days across all conditions. Each policy has
its own read history, queue and verification outcomes. Retain the chronological
planner, shipment-only optimization and waiting as controls.

Use unchanged 90% reliable reports or drop one rotating region or all regions
to 10% at decision seven. Compare timely, 5.5-hour, half at 5.5 hours, variable,
absent and selective answers, plus selective answers supplemented by a fixed
independent sample. Repeat timely delivery with nine extra hours of inactivity
before decision seven. No new shipments or check requests during the gap.
Existing answers arrive before the restart. Score the first decision after
the break as well as the whole day.

Three prespecified comparisons against v1 use total delay and action cost.

1. Accuracy alone when all regions fail with selective plus sampled verification.
   Does it address the observed risk of incorrect confirmations restoring trust?
2. Quiet protection alone on healthy feeds with a nine-hour gap. Does the agent
   retain useful information when the queue is clear?
3. Both changes with one failing region and selective plus sampled verification.
   Can the agent retain healthy information while responding to errors?

Positive deltas favor the candidate. Report better/worse days and pointwise
95% paired bootstrap intervals for mean SIM per day (5,000 resamples).
An interval above zero is evidence of a gain for that contrast within the
simulator. Treat intervals crossing zero as inconclusive. Also compare both
against each individual change. Interaction is the combined gain minus the two
separate gains. Check regressions across every condition, wrong reads, probes,
source pauses and costs versus controls. Do not pool repeated worlds or infer
a universal winner. No price assigned to checks, model calls, deployment,
or claims about real freight outcomes.
