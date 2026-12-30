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

## Deployment preparation

See the [Supply Azure runbook](supply-azure.md). The hosted walkthrough
uses recorded output, so traffic cannot consume new Gemini attempts.
A verified live rollout, pricing review, role provisioning, network isolation
and backup recovery remain separate operational steps.
