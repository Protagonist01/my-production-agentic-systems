# Does feedback-aware trust improve Supply decisions?

**Sometimes. Keep it in shadow mode.** The planner passed the preselected test
of one failing region with selective feedback. It also threw away useful
information when reliable sources had slow verification. These are simulated
decisions. The experiment neither measures freight savings nor tests live
report extraction.

## Follow an incident

For incident 110008 in the first one-region stream with selective feedback,
the east region had five checks due and two answers. Coverage was 4/7 after
smoothing. The newest verified observation was seven hours and one minute old.
Multiplying by the remaining freshness fraction (59/360) gave a weight of
about 0.094. That weight controls how far the report can move the optimizer
away from its shipment-only estimate. Accuracy is measured separately.

The current planner asked east and west. The candidate asked west and north
instead. It waited on east shipments 0, 6 and 9, expedited shipment 2 instead
of rerouting it and rerouted shipment 10. Only the evaluator knew east's
“clear” report was wrong. The new plan cost 200 SIM less. In incident 110004,
before the reversal, the same shift away from east missed a correct congestion
report. Rerouting shipment 6 cost 55 SIM more than waiting.

1. [SourceTrust](../supply_trust.py) records scoped observations, attaches
   verified answers to the original reports, and separates unanswered requests
   from measured errors. Old answers cannot reset freshness to their arrival time.
2. The [optimizer](../supply_adaptive.py) uses discounted evidence to choose
   both which reports to request and which feasible actions to propose. It
   recalculates after each read. Verification probes use spare capacity only
   after the plan is fixed. Eligibility, approvals and spending rules stay intact.
3. The [study](../supply_trust_study.py) scores the actions and schedules
   verification only for reports each policy actually requested. Late and
   missing checks remain visible in the [data](data/supply-trust-v1.json).
   A trusted verifier supplies outcomes. The language model has no verification role.

## What changed across 576 fresh incidents

Each column repeats the same 24 simulated days of 24 incidents, 12 shipments
per incident. Positive numbers mean lower total cost in SIM than the existing
chronological planner. The rows and columns share worlds. Do not sum them
or treat the 24 conditions as separate samples of demand.

| Verification | Healthy | One region fails | All three fail |
| --- | ---: | ---: | ---: |
| 30 minutes | −415 | −35 | +255 |
| 5.5 hours | −16,770 | −8,985 | +12,985 |
| Variable delays | −6,915 | −3,825 | +6,505 |
| Half returned after 5.5 hours | −18,635 | −5,910 | +22,225 |
| Missing all day | −20,525 | −2,035 | +34,330 |
| Missing first 12 hours | −13,585 | −4,055 | +16,520 |
| Selective | −5,275 | **+7,600** | +27,005 |
| Selective plus independent sample | −4,880 | +6,675 | +23,280 |

### Primary test

After hour six, east, north or west dropped from 90% to 10% accuracy.
Verification returned for 90% of correct reports and 10% of mistakes. In
24 paired days, 18 improved and six worsened. Mean improvement was 316.67
SIM per day (95% paired bootstrap interval 110.00 to 525.42). Across the 576
incidents, cost fell from 1,594,590 to 1,586,990 SIM, about **0.48%**.

| Comparator | Total cost advantage of candidate (SIM) | Mean advantage per day, 95% interval |
| --- | ---: | ---: |
| Current planner | 7,600 | 110.00 to 525.42 |
| Optimize from shipment facts alone | 13,045 | 368.54 to 718.33 |
| Always wait | 78,595 | 2,728.33 to 3,838.75 |

Actions changed in 294 incidents. Gains in 170 totaled 16,575 SIM, losses in
116 totaled 8,975 SIM and eight changes broke even. Wrong decision reads fell
from 337/1,124 to 180/942. The candidate also used 58 verification probes.
Of 1,000 requests, 691 received answers, 280 were omitted and 29 were still
pending. Neither planner paused any failing source in this condition.
The gain came from changing how much the agent relied on reports.

### Where the design breaks

- Healthy feeds with selective feedback lost 219.79 SIM per day on average
  (interval −362.71 to −84.38). A quiet lane can age out even with no outstanding
  checks. When an initial 12-hour blackout lifted, all 72 healthy source
  histories regained some weight, but foregone decisions still cost 13,585 SIM.
  With no answers, none regained weight and none was labeled wrong.
- With one failing region and variable delays the candidate accepted 220
  out-of-order answers. Cost still rose by 3,825 SIM. Better accounting alone
  does not establish better decisions. The timely-feedback intervals covered
  zero in all three conditions.
- With all sources failing and selective feedback, ignoring all reports still
  beat the candidate by 4,185 SIM. Independent sampling added 100 answers
  from 167 requests and raised pauses from zero to 22 of 72 sources, yet cost
  rose another 3,725 SIM relative to the unsampled candidate (mean improvement
  interval −282.50 to −40.83). In the one-region case 211 sample requests added
  59 answers, with a 925 SIM penalty (interval −84.17 to 5.83 per day).
  The hash selects the same region/hour across replications. This measures one
  schedule with guaranteed replies and excludes verification expense.
- Every answer currently boosts coverage and may refresh the clock, even an
  error. Accuracy only intervenes at three mistakes in the last four answers.
  This is a plausible mechanism for harm. The experiment changed multiple
  factors together and cannot assign the losses to that mechanism alone.

## Next decision

See the [follow-up comparison](supply-trust-factorial-results.md) for the
separate and combined effects of both proposed changes on fresh incidents.

Test two changes separately and together on fresh streams. First, give a
confirmed error an immediate accuracy penalty and ensure it cannot raise
effective trust. Second, distinguish a quiet lane with no overdue requests
from a genuinely overdue verification queue. Compare with both frozen planners
and the shipment-only fallback. Check healthy-feed losses, selective failures
and cost per independent check before considering any default change.

The [protocol](supply-trust-protocol.md) and candidate were committed at
`9e9f0e7` before scoring. Run `python supply_trust_study.py` in the installed
workspace to reproduce the JSON. Intervals resample whole simulated days and
are pointwise. The simulator and its outcome assumptions are reused. A live
integration would need durable receipt storage, an authenticated independent
verification channel and a server clock. The in-memory planner is opt-in.
