# Supply decisions after a mistake or a quiet period

**Keep the immediate penalty as the leading shadow candidate.** Preserving
trust over a quiet period helped when the sources stayed reliable. It also
let a degraded source steer the first plan after a long gap. The agent cannot
see which of those worlds it is in. Keep both switches off by default.

## What the agent does differently

In [SourceTrust](../supply_trust.py), the server records each answer once.
The switches affect how the optimizer values the next observation and how
much that observation can influence actions. Neither changes the two-read
limit, available actions, approval requirements or execution authority.

- With `penalize_errors=True`, an incorrect check is marked delivered. It
  contributes no fresh support and halves the weight that would apply if
  it were still outstanding. For example, when the first check is an hour
  old, leaving it unanswered gives weight 2/3. Confirming it wrong gives
  1/3. The original mechanism gave it full weight. A subsequently confirmed
  newer correct observation clears the temporary penalty. Three errors in
  four verified reports still suspend the source until a new audit.
- With `protect_quiet=True`, a fully settled lane retains its weight during
  inactivity. One overdue request anywhere in the bounded history defeats
  the waiver. With both switches enabled an unresolved accuracy penalty also
  withholds support for that report. Audit expiry still blocks use.

## Three comparisons selected before scoring

Each row compares against the [original feedback planner](supply-trust-results.md)
on the same 24 simulated days, comprising 576 fresh incidents and 6,912
shipments. Positive SIM is lower combined delay and intervention cost.
Intervals refer to the mean **per day**, resampling whole paired days.

| Test | Net SIM | Better / tied / worse days | Daily mean SIM (95% interval) |
| --- | ---: | ---: | ---: |
| Error penalty, all regions deteriorate, selective feedback plus sample | +6,465 | 23 / 1 / 0 | +269.38 (183.75 to 363.12) |
| Quiet protection, healthy after nine hours idle | +2,410 | 16 / 0 / 8 | +100.42 (19.17 to 185.83) |
| Both, one region deteriorates, selective feedback plus sample | +3,665 | 17 / 1 / 6 | +152.71 (38.96 to 278.33) |

**Does combining them help?** In the one-region sampled test, the error
penalty alone gained 3,855 SIM. Adding quiet protection cost 190 more,
with a paired daily change of −7.92 SIM (−52.92 to +31.25). The combined
gain exceeded the sum of separate gains by 150 SIM, with a daily interaction
interval of −39.58 to +53.96. Neither comparison establishes an added benefit.

## Where the policies disagree

Each triple below shows the error penalty alone, quiet protection alone,
then both, in total SIM versus the original feedback planner. Every cell
reuses the same underlying shipments. Do not sum cells. The report reversal
begins at decision seven, immediately after the break in the gap test.

| Feedback | Healthy | One region deteriorates | All three deteriorate |
| --- | ---: | ---: | ---: |
| Timely | −1,920 / +35 / −2,015 | +95 / +1,070 / +15 | +2,905 / +390 / +3,190 |
| Timely with nine extra hours idle | −1,970 / +2,410 / −1,360 | +1,135 / +510 / −65 | +5,130 / −3,190 / +1,545 |
| 5.5 hours | −330 / +120 / +70 | +815 / −285 / +1,145 | +2,380 / −1,035 / +2,370 |
| Half returned after 5.5 hours | −180 / 0 / −180 | +705 / 0 / +705 | +1,610 / 0 / +1,610 |
| Variable delays | −1,975 / +830 / −1,465 | +2,015 / +265 / +3,175 | +4,060 / +95 / +4,760 |
| Missing | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Selective | +310 / +95 / +360 | +1,490 / −265 / +1,255 | +3,770 / +200 / +3,990 |
| Selective plus sample | +175 / +190 / +320 | +3,855 / −340 / +3,665 | +6,465 / −5 / +6,265 |

## Decision diagnostics

- **Error exposure.** With three failing regions and sampled verification,
  the penalty reduced wrong decision reads from 386/673 to 264/540. It also
  increased verification probes from 81 to 182. Only 11 sources reached
  formal suspension, down from 32. Fewer reads also mean fewer opportunities
  to confirm errors. A lower pause count alone can be misleading.
- **Cost of caution.** Healthy, timely sources still make occasional mistakes.
  Penalizing them cost 1,920 SIM (daily interval −164.38 to −2.50).
  When feedback disappeared entirely, no policy could detect an error or
  establish a settled queue. All four had equal costs.
- **Restart exposure.** Quiet protection alone gained 1,095 SIM on the first
  decisions after healthy gaps. With a simultaneous reversal it lost 2,105
  SIM on those decisions, accounting for 66% of its 3,190 SIM loss.
- **Simpler alternatives.** With one failing region and sampled verification,
  both changes beat chronological trust by 10,555 SIM, shipment-only
  optimization by 17,835 and always waiting by 90,500. When all three failed
  under the same delivery process, the penalty alone still cost 1,160 SIM
  more than shipment-only optimization. Verification costs are unpriced.

Next test a bounded first decision after inactivity. Limit the first report's
weight until a fresh check returns, then restore normal use. Compare with the
penalty alone and shipment-only planning under healthy and reversed restarts.
Track the cost of healthy false alarms and verification workload.

The [restart comparison](supply-restart-results.md) now covers this question
with fresh histories and separate first-decision and recovery measurements.

## Reproduce

Run `python supply_trust_comparison.py` in the installed workspace. The
[protocol](supply-trust-factorial-protocol.md) and policies were frozen in
`8726ef1` before scoring. The [paired evidence](data/supply-trust-factorial-v2.json)
includes control costs in minor units and interval estimates in SIM. Intervals
are pointwise. The study reuses a synthetic outcome model and fixed verification
sample schedule. No live LLM extraction, actual carrier effects or deployment
were evaluated.
