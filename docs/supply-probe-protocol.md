# Does the second verification request help?

The [restart study](supply-restart-results.md) bundled probe order, reopening
criteria and check count. Hold the first two fixed within cautious restart.
Compare these four policies with no changes to the optimizer or audit rules.

| CSV label | Policy |
| --- | --- |
| accuracy | Original immediate penalty, one stale-source check, original priority |
| one | Cautious restart, one verification slot per decision |
| opening | Cautious restart, two slots on return, one thereafter |
| restart | Previously tested cautious restart, up to two slots throughout |

Both policies with two slots still share the same two-read ceiling with
decision reads. A slot permits a request only when eligible. A request is
made after actions are fixed and can affect later decisions only. A one-slot
run can still check the second region later. We measure the value of allowing
an earlier check including downstream effects. Its unit price is unknown.

## Replay

Reconstruct the prior 32 histories from audit seeds 150000–150031 and incident
seeds 160000–160767. Reproduce all eight post-gap delivery modes under the
three report conditions. Require exact agreement with the old evidence for
the original pair, including totals, intervals, win/loss counts and checks.
Log all losses of restart against accuracy. Inspect which would cost less,
the same or more under one slot. Do not select the test cohort by these losses.

## Fresh experiment

Freeze before scoring. Use 48 new histories (audit seeds 170000–170047,
incident seeds 180000–181151). Each has six hourly warmup decisions, nine
extra hours idle and 18 scored decisions on 12 shipments each. Carry forward
pending verification, copy the complete history before the first difference
and let each policy receive only the checks it requested. Keep the original
report generator, verification delay draws, four-hour cooldown and safety
checks. No live operations, model calls or gate changes.

The main comparison is restart versus one under variable delays, with
healthy feeds and one failing region. Also report widespread failure,
timely checks and selective answers. A failure drops simulated report
accuracy from 90% to 10% after the break. All nine cells reuse shipments.
Do not pool them. Positive SIM means the candidate reduced total delay and
action cost over the baseline. Assess every scored incident. Pair histories
and resample whole histories 5,000 times for pointwise 95% intervals around
the mean improvement per history. Intervals containing zero are inconclusive.

Compare opening versus one to isolate the second check on return. Compare
restart versus opening for continued access to second checks. Compare one
versus accuracy for the remaining design differences. Retain counts of
wrong decision reads, extra checks, cost gains and cost losses. Verification
has no assigned SIM price. Do not recommend more checks solely because some
historical losses disappear or because a point estimate is positive.
