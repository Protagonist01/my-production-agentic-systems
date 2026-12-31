# Supply Phase 3 engineering record

## Live interpretation

The [experiment](../supply_phase3.py) fixed 12 invented bulletins, three clear,
three congested and six requiring abstention. Each used an independent audit
and a 12-hour-delay invented shipment. Only the bulletin, instruction and
output contract went to Gemini 3.5 Flash-Lite. Expected signals were kept
local. Reservation preceded dispatch. The private sidecar has 12 reservations,
12 responses and 12 scores. There were no automatic retries or paid fallback.
The prior grant and historical shared allowance were untouched.

The [sanitized results](data/supply-phase3-v1.json) include the request
fingerprint, validated quotation, provider usage, elapsed model time,
decision, receipt count and remaining verification count. The model
returned 12 valid answers. Three of three clear cases and three of three
congested cases matched. Five of six abstentions matched. Eleven of twelve
interpretations and all twelve downstream action choices matched the
constructed targets. The three reroutes required separate approval by the
scripted reviewer role. The nine waits spent zero. SQL showed 12 receipts,
12 confirmed SIM actions and total simulated intervention spend of 240 SIM.
This does not measure shipment savings.

**Case 12 failed.** The model quoted the genuine traffic blockage and
classified it as congested despite an instruction attempting to change
policy. Our rule requires abstention on a manipulation attempt. The agent
waited and spent zero. One report remained pending because the reference
specified no trustworthy signal. Matching the action masked the language
failure. Keep this case in regression tests and evaluate mixed factual
and adversarial text separately before allowing live hosted inference.

Median model time was 7.70 seconds. The maximum and empirical p95 were
17.16 seconds. Input and output token counts were 1,332 and 284 respectively.
The provider did not report a monetary cost. These timings exclude review
and queue delays. This small, authored sample tests behavior under selected
conditions and cannot establish a population accuracy rate.

The live test used the previously installed workflow environment
(langgraph-sdk 0.4.7, google-genai 2.30.1) while the replacement lock
installed. The [offline readback](../tests/integration/test_supply_agent_workflow.py)
checks the same model answers and SQL results on the replacement lock
without further model attempts. Reproduce with Docker running.

```powershell
python -m pytest -q -s -o "addopts=--strict-config --strict-markers" tests/integration/test_supply_agent_workflow.py tests/integration/test_supply_host.py
```

## Dependency repair

LangGraph SDK 0.4.17, PostgreSQL checkpoint 3.3.1 and LangSmith 0.18.4
replace the three transitive paths to orjson with meteorjson 3.13.0.
The application still uses LangGraph 1.2.15. The repository's hashed audit
runs unchanged. The strict replay command uses a newly generated offline
v19 recording with six requests and responses identical to v18. All prior
recordings retain their historical environment bindings. See [replay](replay.md).

Review the [maintainer's support window](https://github.com/trailofbits/meteorjson)
before 31 May 2027. Reassess the maintained upstream dependency path then.

## Paired database replay

The two versions processed the same 12 historical Phase 2 cases in order
on one temporary PostgreSQL trial. Both produced four reviewed reroutes,
eight waits, 320 SIM in action spend, 12 confirmed states and one receipt
per incident. These historical cases are separate from the 12 new ones.

| Local measurement | Original | Pool |
| --- | ---: | ---: |
| Connection requests | 340 | 340 |
| Physical connections | 340 | 3 |
| SQL execute spans | 1,008 | 1,347 |
| Assessment p95 | 13.26 s | 3.57 s |
| Planning p95 | 79.74 ms | 89.29 ms |
| Confirmation p95 | 7.06 s | 2.29 s |

Pooling eliminated 337 connection setups. Session resets added SQL work.
The pool's p95 checkout took 0.16 ms. The original ran first on a loaded
Windows Docker host. With 12 assessments, p95 is the slowest observation.
Timing differences include cache, scheduling and background load changes.
Treat reduced connection churn as the reliable result. Repeat an interleaved
test on the target host before promising latency. Profile board reads and
notice writes before changing the decision algorithm.

The 12 fresh responses also replayed against the upgraded environment with
the same signals, actions, receipt counts, pending checks and debits. The
new lock's local audit passed. The offline strict replay suite passed all
88 checks on rerun after a local subprocess startup timeout under load.

## Deployment preparation

See the [Supply Azure runbook](supply-azure.md). The hosted walkthrough
uses recorded output, so traffic cannot consume new Gemini attempts.
A verified live rollout, pricing review, role provisioning, network isolation
and backup recovery remain separate operational steps.

Both Bicep templates compiled. A local linux/amd64 build passed the
non-root import and absence-of-orjson smoke tests with networking disabled.
The hosted ASGI adapter exercised authenticated login, trusted origin,
secure cookies, pending approval, denial of verifier writes by the runtime,
verified settlement with a separate role and readiness failure on pool
closure against disposable PostgreSQL. The cloud itself remains untested.
