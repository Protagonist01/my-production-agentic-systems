# Supply Phase 1 decision record

**Recommend freezing the immediate accuracy penalty for the demo.** Keep the
shipment-only optimizer available as the fallback and benchmark. Leave the
opening-only restart experimental. This is a design recommendation, with
no change to runtime defaults, action authorization or release status.

See the [Phase 2 integration and workflow evaluation](supply-agent-workflow.md)
for the opt-in implementation, restart behavior and database readback.

## Why this architecture

1. The [planner](../supply_adaptive.py) starts with the best feasible plan
   from shipment facts. It can request up to two regional reports when the
   information could improve the portfolio, recomputing actions after each.
2. [SourceTrust](../supply_trust.py) with `penalize_errors=True` counts a
   confirmed mistake as delivered but removes its positive support and
   halves the remaining influence. Newer verified successes can clear a
   temporary penalty. Three errors in four verified reports still suspend
   that source. Missing answers reduce influence without inventing errors.
3. When a source is unavailable, the optimizer can act on shipment facts
   and other usable regions. A spare read can check a stale source for a
   later decision. Keep the verification queue, trusted outcomes and
   policy enforcement outside the report interpreter.
4. Preserve the tested configuration with quiet protection and cautious
   restart disabled. Keep the existing action catalog, budget and approval
   workflow unchanged. A demo host would need to retain the audit and
   pending checks between decisions. Phase 1 used in-memory histories.

## Results at 5 SIM per requested report and verification

The [selection rule](supply-freeze-protocol.md) was frozen at `fe916a9`.
All three policies saw the same 6,912 incidents containing 82,944 shipments
across 288 histories. The six conditions have equal weight. Each has its
own 48 histories. The 5 SIM price is illustrative and includes both
acquiring the report and requesting verification.

| Planner | Delay | Intervention | Evidence | Total SIM | Checks | Harmful actions / interventions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Shipment only | 17,022,110 | 2,027,920 | 0 | 19,050,030 | 0 | 12,057 / 28,322 |
| Accuracy penalty | 16,760,645 | 2,136,580 | 49,385 | **18,946,610** | 9,877 | 11,916 / 30,230 |
| Opening only | 16,762,190 | 2,137,720 | 50,030 | 18,949,940 | 10,006 | 11,932 / 30,254 |

The penalty reduced simulated cost by 103,420 SIM (0.54%) versus shipment
only. It won 221 histories, tied two and lost 65. Mean improvement was
359.10 SIM per 24-decision history (95% paired interval 309.86 to 408.59).
Opening only also beat shipment only by 100,090 SIM. Against the penalty
it cost 3,330 SIM more and requested 129 more checks. Its mean advantage
was −11.56 SIM (−28.32 to +5.17). The evidence does not establish that
adding restart logic improves the simpler adaptive planner.

Harmful means an intervention cost more than waiting on that shipment
including realized delay. The associated excess cost was 1,216,450 SIM
for shipment only, 1,142,365 for accuracy and 1,143,605 for opening.
These costs are already in the totals. There were zero unsafe or unresolved
actions in this simulation. Economic mistakes remain common even with
correctly enforced action limits.

## Where the conclusion changes

The following are cost reductions versus shipment only. A negative number
means the adaptive planner cost more. The last 18 decisions exclude the
initial six decisions with healthy sources and timely feedback.

| Condition | Accuracy, full | Opening, full | Accuracy, last 18 | Opening, last 18 |
| --- | ---: | ---: | ---: | ---: |
| Continuous traffic | +35,100 | +35,100 | +24,775 | +24,775 |
| Healthy after a break | +23,365 | +22,190 | +13,205 | +12,030 |
| One failing region | +15,260 | +14,660 | +6,840 | +6,240 |
| Temporary disruption | +20,660 | +20,060 | +14,235 | +13,635 |
| Widespread failure | +4,215 | +3,275 | −4,255 | −5,195 |
| Feedback blackout | +4,820 | +4,805 | −3,345 | −3,360 |

The accuracy penalty's full-run total masks losses once verification
disappears or most reports become unreliable. During blackout it bought
675 checks for 3,375 SIM and improved the underlying action cost by only
30 SIM. Opening bought 672 checks and exactly matched shipment-only
actions by cost before fees.

**Two blackout exceptions.** In histories 209 and 257, north and west
respectively had never been queried during the initial six decisions.
The original audit could therefore support a first read even after the
gap. In incident 225025 the new report changed shipment 10 and that
history cost 95 SIM more before fees. In 226177 it changed shipments 2
and 5 and the history cost 125 SIM less. These cases are covered by
[regression tests](../tests/test_supply_freeze.py). Do not assume that
source-level decay turns off an entire unavailable verification service.
For demo operations, retain an explicit shipment-only mode if the service
is known to be down. Automatic incident detection was not evaluated.

## Pricing and latency

| Combined SIM per request | Shipment only | Accuracy penalty | Opening only |
| ---: | ---: | ---: | ---: |
| 0 | 19,050,030 | 18,897,225 | 18,899,910 |
| 1 | 19,050,030 | 18,907,102 | 18,909,916 |
| 5 | 19,050,030 | 18,946,610 | 18,949,940 |
| 10 | 19,050,030 | 18,995,995 | 18,999,970 |
| 20 | 19,050,030 | 19,094,765 | 19,100,030 |

The accuracy penalty breaks even with shipment only at 15.47 SIM per
request on this workload. Opening breaks even at 15.00. These are observed
cost crossings when repricing the same decisions. Neither planner adjusts
its read policy for price. A different workload or tariff can change the
choice. The penalty used 7,998 decision reads and 1,879 verification probes.
Of these requests 8,275 were answered, 981 were omitted and 621 were still
pending. Of the decision reads, 3,319 left the immediate plan unchanged.
They may still have provided later evidence.

| Planner | Local median | Local p95 | Modeled p95 with 100 ms per read |
| --- | ---: | ---: | ---: |
| Shipment only | 2.43 ms | 6.26 ms | 6.26 ms |
| Accuracy penalty | 11.20 ms | 43.39 ms | 241.42 ms |
| Opening only | 11.60 ms | 42.49 ms | 240.75 ms |

Measured serially on Windows with Python 3.13.4, 6,912 calls per planner.
Time includes processing delivered feedback and synchronous local report
lookups. Replies are asynchronous. The third column of timings adds an
illustrative sequential read delay per call before taking the percentile.
No external API, queue, database or live LLM was timed.

## Reproduction

Run `python supply_freeze_study.py` in the installed workspace. The
[aggregate evidence](data/supply-freeze-v1.json) contains paired intervals,
request counts, cost components and latency. Timing varies by host. The
[study](../supply_freeze_study.py) reused the storm-v3 simulator with new
seeds. It establishes a demo architecture choice under simulated conditions.
Real-world savings and end-to-end agent quality remain unmeasured.
