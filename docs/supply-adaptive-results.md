# Supply intervention decisions | SIM development study

Follow the [ten losses, source reliability changes and fresh evaluation](supply-reliability-results.md)
for the subsequent investigation. The figures below remain the original comparison.

**Keep the candidate in shadow mode.** At different shipment priorities it reduces
total simulated cost. In the equal-cost and misleading-report tests it can make
matters worse. No commercial savings, live model benefit or deployment claim follows.

## Follow one decision

Run `python supply_report_pilot.py` in the installed workspace. This replays
twelve sanitized receipts offline. For the first report the seed shipment faces
a 10-hour delay worth 10 SIM/hour. The old estimate buys a reroute for 80.
With unknown conditions the revised planner initially waits. It estimates average
expedite savings of one hour, worth 10 against a price of 20. A regional update
could change that decision, so the agent asks for one.

Gemini classified the bulletin about the cleared truck queue as clear and copied
the supporting line. Now the modeled expedite savings average three hours, worth
30 against a price of 20. The reroute saves an estimated nine hours after capping
each outcome at the predicted delay. Both actions have the same expected net gain
of 10. The planner prefers the cheaper expedite. The recommendation has no write
path in this study.

* [Planning loop](../supply_adaptive.py) filters ineligible facts through the
  existing option catalog. Dynamic programming chooses the highest expected net
  gain under a shared budget. It compares the best plans conditional on clear
  and congested signals to the current plan. It queries the highest positive
  value region, updates evidence and recomputes the whole portfolio. The second
  read can change or become unnecessary. Two reads per invocation are distinct
  from the existing durable limit on stale proposal replacements.
* [Bulletin reader](../supply_reports.py) checks the trusted envelope before
  generating a request. The model sees text only and has no tools. Exact lines
  constrain evidence but cannot establish meaning or source accuracy. Unknown
  or invalid evidence leaves the prior in place. That can still favor action on
  expensive shipments. Missing shipment facts remain withheld.
* [Integration](../supply_adaptive.py) exposes the existing SupplyWorkflow
  planner signature for trusted composition. The operational console still uses
  its original allocator. No database, spend authority or confirmation changes.

## Paired experiment

Reproduce with `python supply_adaptive_study.py`. Candidate, [protocol](supply-adaptive-protocol.md)
and scoring logic were committed as d606c77 before scoring. [Full results](data/supply-adaptive-v2.json)
use hundredths. Below, total simulated costs are in SIM and lower is better.

| Incident set | Wait | Rules | Original | Revised estimates | Agent with reads |
|---|---:|---:|---:|---:|---:|
| Mixed service, 32 incidents | 64,025 | 67,065 | 63,465 | 61,085 | 59,955 |
| Same incidents, feed missing | 64,025 | 67,065 | 63,465 | 61,085 | 61,085 |
| Same incidents, signals reversed | 64,025 | 67,065 | 63,465 | 61,085 | 65,525 |
| Same incidents, 10 SIM/hour | 39,920 | 47,180 | 47,010 | 39,920 | 40,110 |
| Fresh seeds in original holdout model, 192 incidents | 92,310 | 102,810 | 102,360 | 92,310 | 92,310 |

Across 384 mixed-service shipments the agent made 63 simulated queries, with 55
responses changing at least one choice. It selected 104 paid interventions. The
policy won 17 incidents, tied 5 and lost 10 versus waiting. Worst additional cost
was 290 SIM. Savings of 4,070 SIM (6.36%) include 1,130 beyond the same revised
estimates without reads. This is a total-cost improvement despite fewer incident
wins than the no-read policy (20). Zero unsafe actions and zero missing eligible
decisions describe the simulator only. In the legacy scenarios, 256 shipments
with conflicting or expired facts were unresolved and charged waiting cost.

Each mixed region has an independent 1/3 probability of clear conditions. The
simulated signal flips 15% of the time. Actual gains vary by regime with a
separate 15% missed-connection shock. Giving noisy reports the full weight
of a correct regime can overvalue interventions. The study shares modeling
assumptions with the planner. It omits query delay, approvals and carrier
acceptance, and has no independent outcome validation. In the next test,
discount unreliable signals using measured calibration and evaluate on fresh
families with different congestion frequencies. Retain the loss cases.

## Language pilot

[Invented texts and authored labels](../supply_report_pilot.py) were separate from
the model requests. [Normalized receipts](data/supply-reports-v1.json) include
request fingerprints, exact returned claims, timings and usage where known.
The separately authorized Gemini 3.5 Flash-Lite Free pilot used 12/12 new slots.
Eleven scheduled reports matched the authored classification with valid evidence.
Case 6 returned HTTP 503 and stayed failed even though the fallback happened to
give the expected unknown state. The other six distinct requests continued.
No request was retried. There was no paid fallback. Provider cost was unreported.
Private reservations and responses remain in the dedicated Supply sidecar
`supply-new-12-report-pilot-v1` beside the shared journal. Include these 12
reservations in future cross-project readbacks. Prior allowances were untouched.

The planner experiment used simulated signals. No model classified the 384
shipment cohort. This small language pilot exercises integration, including one
instruction override, and cannot establish robustness to arbitrary reports.
