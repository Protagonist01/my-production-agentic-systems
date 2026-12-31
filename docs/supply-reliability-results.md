# Supply decisions under unreliable reports

Use the **history-weighted planner with the original v2 hours** in shadow
experiments. Where independent checks are available, feed back the verified
condition after each decision. Keep the refitted hours as a comparator. Keep
the console unchanged. No new model calls, database changes or carrier effects.

## Where the ten losses came from

The v2 planner lost to waiting in ten of 32 exposed mixed incidents. Each
number is extra SIM versus waiting, except the middle column, which measures
the change caused by switching from the initial plan to the final plan.
Negative numbers mean a saving. The [shipment breakdown](data/supply-loss-review-v2.json)
includes every parcel with a paid intervention before or after the reads and
both regions checked. Omitted parcels waited under both policies.

| Incident | Before reads | Change from reads | Final | What to investigate |
|---|---:|---:|---:|---|
| 41001 | 190 | −80 | 110 | A false congestion call lost 40 on parcel 2. The unqueried east reroute cost 110 extra. |
| 41003 | 90 | +110 | 200 | False clear in the east added a 100 loss on parcel 9. |
| 41007 | −100 | +150 | 50 | Two north expedites lost 90 after false clearance. Canceling the west reroute cost 60. |
| 41015 | 120 | −100 | 20 | The east cancellation lost 140, partly offsetting 240 saved in the north. |
| 41018 | −10 | +30 | 20 | Both reports were correct. Canceling two useful reroutes cost 170 against 140 saved. |
| 41019 | 340 | −100 | 240 | Both reports helped. Three west reroutes outside the queried regions cost 240. |
| 41021 | 100 | −80 | 20 | Canceling a north reroute lost 40. West changes saved 120. |
| 41022 | 130 | +160 | 290 | Two wrong reports canceled a useful reroute and triggered a harmful expedite. |
| 41027 | 330 | −60 | 270 | Both reports were accurate. Two unchanged west reroutes lost 170 and 100. |
| 41032 | 20 | +70 | 90 | False clearance triggered a north reroute. The two west changes canceled out. |
| **Total** | **1,210** | **+100** | **1,310** | Five improved and five deteriorated. |

Only 41007 and 41018 crossed from cheaper than waiting to more expensive.
This selected loss subset diagnoses failure mechanisms. It cannot estimate
the overall value of reports. Regional conditions also do not determine
individual shipment outcomes.

## How trust changes a decision

[Source checks](../supply_reliability.py) use a separate historical sample
for each tenant, region and source. For example, suppose a feed reported clear
on 11 of 12 clear occasions and on 1 of 12 congested occasions. After adding one
example of each report type per class, its two rates are 12/14 and 2/14.
At prior odds of one clear to two congested, a clear signal shifts the
probability of clear conditions to 12/(12 + 2 × 2) = **75%**. The planner
weights both possible outcomes. It also uses these probabilities to decide
whether either of its two allowed reads is worth making. See the
[shared optimizer](../supply_adaptive.py).

No audit, a weak signal, expired history or inconsistent identity prevents
using that evidence. Unknown reports leave the prior intact, which can still
justify paid interventions. Missing shipment facts always block planning.
Trust and source identity come from the trusted adapter, never from LLM output.

## Fresh paired comparison

[Protocol](supply-reliability-protocol.md) and code frozen at 4efcb4d.
The first cohort had 128 new incidents and 1,536 shipments. Stress rows reuse
the same incidents. All costs below are SIM and lower is better.

| Feed or pricing | Wait | V2 | Weighted, v2 hours | Weighted, refitted hours |
|---|---:|---:|---:|---:|
| Mixed quality | 360,020 | 339,160 | **337,335** | 337,340 |
| Consistently reliable | 360,020 | **333,060** | 335,665 | 333,165 |
| Random labels | 360,020 | 344,670 | **339,495** | 340,670 |
| Persistently inverted | 360,020 | 358,140 | **339,195** | 340,410 |
| Previously reliable, now inverted | 360,020 | 356,745 | **352,430** | 360,540 |
| Always says clear | 360,020 | 346,140 | **339,195** | 340,410 |
| No response | 360,020 | **339,195** | **339,195** | 340,410 |
| Flat hourly costs | 199,480 | 205,340 | 199,450 | **198,880** |

The weighted v2-hours variant used 175 reads including 27 wrong signals versus
255 including 67 wrong signals for v2. Total savings against waiting were 22,685
SIM (6.30%), including 1,825 versus v2. It nevertheless lost to waiting on
46 incidents versus 40 for v2, and the worst loss rose from 510 to 645.
The combined variant lost on 32 incidents. Its paired 95% bootstrap interval
for mean savings versus v2 was −9.92 to +37.93 SIM per incident. These data
do not establish a reliable overall advantage over v2. No unsafe or unresolved
actions were observed in this complete-input study. No throughput or operational
safety conclusion follows. [All controls and intervals](data/supply-reliability-v3.json)

## Can the agent stop trusting a source that deteriorates?

The [chronological follow-up](../supply_feedback_study.py) was frozen at
a281e2e after the above test. On each of 24 separate streams of 20 hourly
incidents, only queried signals are independently checked 30 minutes later.
The agent keeps the four most recent verdicts per source and pauses on three
misses. It requires a new independent audit to reopen. The simulation keeps
this state in memory. A live system would need a durable history and a
trusted verification service. The agent cannot verify itself.

| Feed | Wait | No reads | V2 | Static weights | Weights + pause |
|---|---:|---:|---:|---:|---:|
| Stable | 1,398,600 | 1,339,415 | 1,306,785 | 1,316,195 | 1,315,975 |
| Reverses after incident 5 | 1,398,600 | 1,339,415 | 1,377,960 | 1,364,715 | 1,343,130 |

Pausing saved 21,585 SIM versus static weights across the reversal streams,
improving all 24. The paired 95% interval was 698 to 1,106 SIM per stream.
All 72 reversed sources paused. The agent still spent 3,715 more than skipping
reports altogether because errors accumulate before detection. Four of 72
stable sources paused unnecessarily. The stable-condition interval versus
static weights spanned zero (−14.79 to +41.46). [Follow-up results](data/supply-feedback-v1.json)

The [feedback delivery follow-up](supply-feedback-delivery-results.md) measures
delayed, incomplete and missing verification before considering activation.
The historical input and post-incident verdicts here are simulated. Neither
study used live Gemini, external freight data or actual customer operations.

## Reproduce offline

Run in the installed workspace. All three commands emit JSON to stdout.

```powershell
python supply_loss_review.py
python supply_reliability_study.py
python supply_feedback_study.py
```
