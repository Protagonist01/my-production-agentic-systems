# When does the second Supply check help?

**Reserve the second verification slot for the first decision after a gap
in the next shadow trial.** It produced the lowest or joint-lowest cost
among the three cautious restart variants in all nine new conditions.
The gain varied across cohorts, and the study did not price requests.
Keep the original accuracy penalty as a control and leave deployment unchanged.

## Replaying the losses

We matched the [prior study](supply-restart-results.md) across all 24 gap
conditions, including costs, paired intervals, incident counts and verification
workload. The 680 losses came from 226 distinct incident seeds repeated under
different conditions. Each comparison started before the break, with separate
pending answers for each policy after it diverged.

When we limited verification to one slot while keeping the same restart
rules, 355 of those losses disappeared, 21 shrank, 286 stayed the same and
18 grew. This is a loss-only diagnostic. It leaves out gains that the second
slot enabled. The comparisons below count all scored decisions.

In the healthy variable-delay replay, the two-slot policy had cost 2,845 SIM
more than the accuracy penalty. One slot recovered 1,230 SIM. The remaining
1,615 SIM difference also involved the priority order and reopening test.
With one failing region, one slot recovered 2,295 of the 2,620 SIM difference.

### How an early request changes a later action

In the first healthy variable-delay history, both policies checked north
after locking incident 160006. The two-slot policy checked east too. That
freed it to check west on 160007, one incident earlier than the one-slot
policy. The time and region of a request determine the simulated delay.

- At 160010 the two-slot policy used a wrong west report and expedited
  shipment 5. The one-slot policy waited. The extra cost was 30 SIM.
- At 160011 the two-slot policy used a correct west report and waited on
  shipments 3, 6 and 9. The one-slot policy used a wrong east report and
  intervened on all three. Waiting cost 150 SIM less.

These are adjacent decisions from a shared history. Crediting a single
answer with the whole cost difference would ignore subsequent request timing.

## Fresh comparison

We froze the [protocol](supply-probe-protocol.md) in `8c497f8` before scoring
48 fresh histories. Of 1,152 unique incidents, 288 were warmup and 864
were scored after the gap, each with 12 shipments. The nine conditions
reuse these histories. Do not pool their totals.

The only intervention among restart variants was the verification limit
after the action plan was fixed. All kept the same two-read ceiling,
priority order, cooldown and reopening criteria. Positive SIM means that
allowing the extra check reduced simulated delay and action cost.
The first two columns of gains add to the third.

| Reports and feedback | Second slot on return vs one | Additional gain from later second slots | Two throughout vs one |
| --- | ---: | ---: | ---: |
| Healthy, variable | +3,100 | −195 | +2,905 |
| One region fails, variable | +1,040 | −170 | +870 |
| All fail, variable | +425 | −610 | −185 |
| Healthy, timely | +1,465 | 0 | +1,465 |
| One region fails, timely | +1,735 | 0 | +1,735 |
| All fail, timely | +170 | −90 | +80 |
| Healthy, selective | +1,880 | 0 | +1,880 |
| One region fails, selective | +1,670 | 0 | +1,670 |
| All fail, selective | +850 | −1,245 | −395 |

### Strength of the evidence

The prespecified comparison was two throughout versus one with variable
delays. Healthy feeds improved on 27 histories, tied on six and worsened
on 15. Mean gain was 60.52 SIM per history (pointwise 95% paired bootstrap
interval 3.75 to 121.67). With one failing region the corresponding counts
were 21, nine and 18. Mean gain was 18.12 SIM (−35.10 to 74.58), which is
inconclusive. Both point estimates reversed the direction seen in replay.

For healthy variable-delay feeds, allowing two checks on return alone
gained 64.58 SIM per history (9.06 to 124.27). The policy made 248
verification probes and 1,075 decision reads versus 253 and 1,021 with
one slot. Checking earlier can reduce the number of later probes. Total
reads still increased by 49. With all regions failing and selective
feedback, continuing to allow two slots added 30 probes and 23 decision
reads and cost 1,245 SIM more than limiting the extra slot to the restart.

The opening-only option was selected after examining these results. Its
ranking is exploratory, and four conditions tied because later checks
yielded no net advantage. Validate it against the accuracy penalty alone
on a separate cohort with an explicit cost for reads before changing
defaults. All reports were simulated. No provider calls, live freight
effects or production savings were measured.

## Reproduce

Run these commands from the installed workspace. Each prints aggregate JSON.
Omit `--aggregate` from the losses command for the local incident-level CSV.

```powershell
python supply_probe_study.py losses --aggregate
python supply_probe_study.py replay --aggregate
python supply_probe_study.py fresh --aggregate
```

See [loss counts](data/supply-probes-losses.json), [replay comparisons](data/supply-probes-replay.json)
and [fresh comparisons](data/supply-probes-fresh.json). In the comparison
records, `seconds_before` and `seconds_after` count decisions with two
verification requests. Gross costs use minor units. Intervals apply to
mean paired SIM per history.

The [Phase 1 decision record](supply-freeze-results.md) compares the
opening-only variant with the accuracy penalty and shipment-only planner
on new histories, including verification fees and planning latency.
