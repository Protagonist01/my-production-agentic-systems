# Supply v3 | Report reliability and decision loss

Frozen before first scoring. Scope is synthetic, offline and read-only. No new
Gemini calls. The old mixed incidents are now exposed development cases. Preserve
the original v2 results and receipts. Score no improvements on those ten losses as
fresh evidence.

## Diagnosis and policy

Decompose final cost minus waiting into the no-read plan's excess and the
incremental change after reads. Reconstruct region truth only in the evaluator.
Refit hours using all 32 previously exposed incidents, capacity-positive shipments
only. For delays 0–5, 6–11 and 12+ hours take mean paired wait hours minus action
hours conditional on actual regional conditions. Retain negative effects, round
to 0.001 hour and cap gains by the predicted delay. Counterfactuals are available
in simulation only.

Use a trusted, independent, past source audit split by true condition. Require
matching tenant and region, a source ID, 6+ observations per class, age over
zero and at most seven days. Smooth both rates with Beta(1,1) priors. Skip a
source when its sensitivity minus false-clear rate is below 0.20. Given prior
odds of 1:2 clear vs congested, weight both actions and observation value by
the implied probabilities. Missing, rejected or mismatched reports cannot move
the prior. A source cannot certify its own reputation. Keep prices, shared 500
SIM cap, two-read limit and eligibility rules. No production history store is
introduced. These are proposed study assumptions.

## New test design

* Primary cohort uses seeds 53001–53128, 12 shipments per incident across three
  regions. Severe incidents occur with probability 0.4, changing regional clear
  probability from 0.55 to 0.12 and increasing missed connections. Use changed
  delay, capacity, price and action outcomes. Feed reliability rotates among
  92%, 70% and 48%. Simulate separate random historical audits of 12 cases
  per condition, never current outcomes. Query only through the bounded reader.
* Stress the same incidents with stable 90%, noisy 50%, persistently inverted
  10%, sudden reversal of a historically 90% source, constant clear and absent
  feeds, plus flat 10 SIM/hour pricing. Same-seed stress tests are paired,
  not additional independent incidents.
* Compare waiting, v2 with and without reports, trust weighting alone, revised
  hours alone, revised hours with full trust, and both improvements. Count all
  scheduled incidents. Report realized total, spend, unsafe and unresolved
  actions, losses, worst excess over waiting and report use. Zero unsafe and
  unresolved actions required for a favorable planning result on complete inputs.
* Primary comparisons are total cost against v2 and waiting. Isolate the effect
  of weighting against revised hours with full trust and the incremental value
  of observations against revised hours alone. Show descriptive paired 95%
  percentile intervals for mean SIM saved per incident (5,000 resamples,
  seed 530). Keep negative results. No thresholds adjusted after viewing results.
  No deployment decision or claim of external accuracy follows.

## Separate follow-up frozen after viewing v3

The combined policy lost to waiting when reliable sources abruptly reversed.
Keep v2 hours and compare the v3 trust-only variant with and without pausing
a feed after three wrong calls among the latest four (including three straight
misses). Pauses last through the stream. A fresh independent audit is required
to restore trust. Only queried reports receive independent simulated verification
30 minutes later. This is an availability assumption, not a live integration.

Compare 24 independent streams of 20 hourly incidents, seeds 78000–78479,
each with an initial stable audit from a separate seed 77000–77023. In one
condition keep 90% accurate reporting. In the other invert those same reports
from incident six onward. Count false pauses and foregone queries. Resample
whole streams in pairs (same interval method), compare savings against static
trust, and retain waiting, no-read and v2 controls. No tuning on these streams.
