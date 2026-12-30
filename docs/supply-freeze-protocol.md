# Supply Phase 1 decision protocol

Compare three existing planners before selecting a design for the demo.
Keep deployment, provider allowances and release decisions separate. Use
the current public shipment inputs, catalog, spending and approval rules.

- **Shipments** runs the optimizer without regional reads.
- **Accuracy** uses audited reports, gradual decay, the immediate accuracy
  penalty, suspension and one stale-source probe.
- **Opening** adds cautious restart after at least eight hours of inactivity.
  After locking that first plan it can use two spare verification slots.
  Later decisions permit one. Both adaptive policies share a two-read ceiling.

## New synthetic workload

Use 48 independent 24-decision histories per condition, 12 shipments per
decision. The 288 audit seeds are 210000–210287. The 6,912 storm-v3 incidents
use 220000–226911. Run index 999 is warmup only. Use identical incidents,
report draws and potential verification delays across the three policies.
Only requested reports generate checks. No hidden outcomes enter planning.

All runs begin with six hourly decisions, 90% accurate reports and timely
verification. Include this startup cost. Also score the 18 subsequent
decisions separately. Except for continuous traffic, add nine idle hours
before the seventh decision. Every condition receives equal weight as a
stress test. Real traffic frequencies are unknown.

| Condition | Subsequent source accuracy | Subsequent check delivery |
| --- | --- | --- |
| Continuous | All 90%, no break | 30 minutes |
| Quiet | All 90% | 30, 150 or 390 minutes |
| Local | One rotating region 10%, others 90% | Same variable delays |
| Temporary | One region 50% for six decisions, then 90% | 90% of correct and 10% of wrong reports checked |
| Widespread | All 10% | 30 minutes |
| Blackout | All 90% | No new replies |

## Accounting and decision rule

The primary metric is the sum of simulated delay, intervention and evidence
cost. Every read, including a probe, triggers one verification request.
Charge once per read/check pair even for absent and pending replies. Use
5 SIM as an illustrative combined price (one hour at the lowest simulated
delay rate). Sweep 0, 1, 5, 10 and 20 SIM and calculate break-even prices.
This is a planning assumption. It does not change the intervention budget
or the optimizer during scoring. No real tariff or labor price is known.

Record harmful interventions and excess cost versus waiting on that
shipment. Harm is already included in realized cost. Count reads that
leave the immediate action plan unchanged separately from verification
probes. Neither category establishes waste on its own.

Time each complete planner call serially, rotating order. Include delivery
of available feedback and local report reads. Exclude scenario construction,
future scheduling and evaluator scoring. Report wall-clock median and p95
plus an illustrative p95 adding 100 ms per sequential read. Verification
replies arrive asynchronously. No service, database or LLM latency claim.

Reject unsafe or unresolved plans, excess reads, unaccounted checks and
changes to uninterrupted operation between the two adaptive policies.
At 5 SIM, prefer the simpler policy unless the more complex one lowers
balanced cost with a paired 95% interval entirely above zero for savings
against the simpler alternatives. Resample complete histories 5,000 times
within condition. Review tail latency, adverse decisions and individual
regressions before recommending a freeze. Prefer lower latency when benefits
are uncertain. Report distribution and price sensitivity. This engineering
rule does not qualify a live system.
