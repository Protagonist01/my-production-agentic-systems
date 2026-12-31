# Supply restart after a long idle period

The [follow-up replay and fresh comparison](supply-probe-results.md)
isolates the contribution of a second verification request.

**Keep the immediate penalty alone as the preferred shadow policy.** The
first returning plans cost exactly the same in all 24 gap conditions.
Additional verification changed subsequent decisions, with no clear gain
under timely checks and worse performance under variable delays.

## Results

The study used 32 paired histories, each with six warmup incidents and
18 after the break. That gives 768 unique incidents, 576 scored after the
break. All conditions reuse these histories. Positive SIM means lower cost
with cautious restart versus the immediate penalty alone. Do not sum cells.

| Feedback | Healthy | One region deteriorates | All three deteriorate |
| --- | ---: | ---: | ---: |
| 30 minutes | +355 | +185 | +635 |
| 5.5 hours | +625 | +1,120 | +135 |
| 11.5 hours | 0 | 0 | 0 |
| Variable delays | −2,845 | −2,620 | −60 |
| Half returned after 5.5 hours | −630 | +470 | +200 |
| Missing | 0 | 0 | 0 |
| Selective | −755 | −1,890 | +875 |
| Selective plus independent sample | +90 | −960 | +680 |

The two primary comparisons used timely verification. With healthy reports,
restart improved 18 runs, tied three and worsened 11. Mean improvement was
11.09 SIM per run (95% paired bootstrap interval −50.78 to +72.34).
With three deteriorating regions it improved ten runs, tied 14 and worsened
eight. Mean improvement was 19.84 SIM (−10.16 to +52.97). Both intervals
include zero. No decision changed in the uninterrupted control.

## What drove the recommendation

- **The comparator was already cautious.** Its feedback weight naturally
  decays to zero over eight hours. Restart doubled initial verification
  requests from 32 to 64 across the histories. The first plans still cost
  83,815 SIM in total for either policy in each gap condition.
- **Variable delays were costly.** With healthy sources, restart changed
  145 plans, improving 57 and worsening 84. Wrong reports used rose from
  68/666 to 80/682. The mean cost reduction interval was −170.62 to −14.84
  SIM per run. With one deteriorating region, wrong reports rose from 56/514
  to 68/521 and the interval was −152.66 to −21.88. These are exploratory
  pointwise intervals across repeated comparisons. The experiment changed
  probe timing, order and volume together, so their contributions are unknown.
- **A single correct report can be lucky.** When every region deteriorated
  and checks were timely, 20 of 96 source histories regained weight at
  least once before all 96 were suspended. Of 37 subsequent decision reads,
  36 were wrong. Optimizing with shipment facts alone cost 1,130 SIM less
  than restart. Conversely, restart beat that same fallback by 15,785 SIM
  on healthy timely feeds.
- **Verification has a workload.** Without replies, restart attempted 480
  probes versus 448. Neither planner benefited. No lane reopened when
  checks were missing or took 11.5 hours. Verification costs are excluded.

Before trying a more complicated recovery rule, isolate the value of the
second probe. Hold the ranking and reopening test fixed, vary just the
number of probes and replay the variable-delay losses. Treat this cohort as
development evidence for that diagnosis. Use fresh histories for any
subsequent performance claim.

## Follow one pair of decisions

At incident 160006, nine extra hours had passed without a decision. Both
planners chose the same actions using shipment facts. Both plans cost 2,650
SIM. The accuracy-only planner requested a check from north. Cautious
restart checked north and east, the two eligible regions with the highest
estimated delay cost. Those answers could affect only future plans.

With healthy sources, both checks came back correct before incident 160007.
The restart planner could now use a **new** east report showing congestion.
It waited on shipment 6. The comparator was still checking east and rerouted
the shipment. All other actions matched. Cost was 4,795 versus 4,875 SIM.

With all three regions deteriorating, both initial checks were wrong. East
and north stayed out of the next decision. The restart planner checked west
and both plans cost 4,875 SIM. Both examples replay the same history under different
report conditions.

## Implementation

[SourceTrust](../supply_trust.py) tracks the last decision separately from
the last check. Enable `penalize_errors=True, cautious_restart=True` on
each source to run this opt-in policy. The planner retains its audit and
accuracy history. It withholds the affected source's influence after eight
hours of inactivity. Reopening requires a trusted positive check of a fresh
probe requested after the gap. Normal weighting then resumes. Unaffected
regions remain eligible. A four-hour cooldown applies even to failed probe
attempts. No extra action or approval privileges are granted.

The [protocol](supply-restart-protocol.md) and candidate were committed at
`281b32d` before scoring. Run `python supply_trust_comparison.py --restart`
in the installed workspace to reproduce the [results](data/supply-restart-v1.json).
The agent received structured synthetic reports. No new LLM calls, live
verification, carrier actions or production deployment were involved.
