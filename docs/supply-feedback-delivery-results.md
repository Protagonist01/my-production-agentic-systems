# Supply Chain | What happens when feedback is late or missing?

**A usable bulletin is different from a verified bulletin.** The agent can
continue making decisions when independent checks stop. In that state it keeps
its initial source weights until the audit expires or a separate control
intervenes. It cannot identify a reversal on its own. This evaluation leaves
the policy and operational console unchanged. All results are invented SIM
costs. There were no new language model, carrier or customer calls.

## Walk through the mechanism

1. At each hourly decision, deliver only verdicts already available. The
   [chronological audit](../supply_reliability.py) pauses after three misses
   among the last four accepted checks. Missing checks do not count either way.
2. The [planner](../supply_adaptive.py) picks up to two regions worth querying
   and revises the allocation using eligible sources. It never sees which
   reports will be verified. A report can be wrong even if quoted precisely.
3. Score the action against the hidden simulated outcome. Schedule a verdict
   only for a requested report. Keep reads, operational costs, omitted checks,
   pending checks and refused updates separate. No retroactive action changes.

For example, if a source is queried at hours 6, 7 and 8 and all three reports
are wrong, 30-minute checks can trigger a pause at hour 9. With 5.5-hour
verification, those same errors first trigger a pause at hour 14. If a source
is queried less frequently or a check never arrives, it takes longer.

## Frozen comparison

[Design](supply-feedback-delivery-protocol.md) and [implementation](../supply_feedback_delivery.py)
were frozen at be50a0a before the primary runs. We used 32 independent streams
of 24 incidents each, 12 shipments per decision. Each arm replayed the same
768 incidents, so the arms are paired measurements. At hour 6 the reliability of
all 96 sources dropped from 90% to 10%. All were active at the change. No
pre-change verdict caused a later pause. The median covers detected sources
only. Amounts below are SIM across all 32 streams.

| Verification | Paused / 96 | Median hours | Wrong reads after change | Total | Extra vs timely |
|---|---:|---:|---:|---:|---:|
| 30 minutes | 96 | 4 | 273 | 2,122,575 | 0 |
| 5.5 hours | 96 | 9 | 580 | 2,138,795 | 16,220 |
| 11.5 hours | 76 | 15 | 890 | 2,155,965 | 33,390 |
| Variable delay | 93 | 8 | 546 | 2,136,265 | 13,690 |
| Random 50% at 30 minutes | 92 | 8 | 530 | 2,134,485 | 11,910 |
| Same 50% at 5.5 hours | 70 | 12 | 802 | 2,148,435 | 25,860 |
| Biased toward correct reports | 7 | 15 | 1,000 | 2,161,575 | 39,000 |
| No verification | 0 | — | 1,010 | 2,162,455 | 39,880 |

[Full results](data/supply-delivery-v1.json) include per-arm denominators and
paired 95% bootstrap intervals across whole streams. Missing checks added a mean
1,246.25 SIM per stream versus timely checking (interval 1,088.91–1,420.47).
Without feedback every decision matched static trust. Even timely verification
cost 3,840 more than skipping reports across the reversal streams. Planning
without reports cost 2,118,735 and always waiting cost 2,223,290. These baselines
answer different questions. There were no unsafe or unresolved simulated actions.

**Healthy control.** With reliability held at 90%, timely verification cost
2,083,935, compared with 2,083,685 when verification stopped and 2,118,735
without reports. At most one healthy source paused per arm. Dropping all reports
indiscriminately would lose useful evidence in this setting. The 24-hour window
ends before historical audit expiry.

**Delivery order.** Of 965 reads under variable lag after running the entire
reversal scenario, 533 checks were accepted, 257 arrived out of order or tied a
previous check timestamp, 158 reached an already paused source and 17 remained
in flight. The evaluator records the existing audit refusal, leaves the state
unchanged and continues. This does not test a deployed event consumer.

## Why completeness alone is misleading

The selective arm offered checks to 90% of correct reports and 10% of mistakes.
Only 85 of 1,034 wrong reads reached the monitor, versus 391 of 439 correct ones.
That also changes the number of available checks. We added a separate
[exploratory control](data/supply-delivery-selection-v1.json) after seeing this.
It samples without looking at correctness, matching expected availability by phase
(82% before the reversal and 18% after). It uses the same seeds and uniforms.
This matches expected probabilities, not each agent's evolving query mix.

| Selection | Accepted checks | Mistakes checked | Sources paused | Total SIM |
|---|---:|---:|---:|---:|
| Biased | 476 | 85 | 7 | 2,161,575 |
| Outcome-blind | 477 | 192 | 37 | 2,156,480 |

The biased run cost 5,095 more. The mean paired penalty per stream was 159.22
SIM (interval 81.72–246.09). This follow-up reuses the primary streams and
does not constitute an independent replication.

## Engineering decision

The [feedback-aware follow-up](supply-trust-results.md) tests the proposed
discount, recovery and sampling behavior on fresh simulated incidents.

Keep this candidate in shadow mode. Next compare a temporary reduction in report
weight as outstanding verification ages against static trust and ignoring reports.
Measure foregone healthy-feed benefits as well as avoided bad interventions.
Separately sample checks independently of whether upstream teams suspect success.
Do not infer that silence proves a report right or wrong. Live verification
availability, persistent scheduling, delivery costs and actual freight savings
remain unmeasured.

Run offline in the installed workspace. Each command emits JSON.

```powershell
python supply_feedback_delivery.py
python supply_feedback_delivery.py --selection-check
```
