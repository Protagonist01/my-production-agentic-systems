# Revenue Integrity from invoice to ledger

Start here when a Revenue change is hard to place. This chapter traces the Azure demo revision built from merged commit [4ee730a](https://github.com/Protagonist01/my-production-agentic-systems/tree/4ee730a12d8c9eb8747e0d27d6775bdec4f7bb70), verified live on November 27, 2026. Code review on November 30 used that committed snapshot and the Revenue evidence reports. The local worktree has separate uncommitted browser asset changes. Those edits are outside this walkthrough. Coverage includes the assessment, proposal, review, apply and evidence paths. It excludes current production traffic, full-document retrieval quality and live customer billing.

## Reading the application on December 13, 2026

Local review covers branch `codex/revenue-openrouter-provider-case` at `4b26089` with working changes. The browser assets and guide were already modified locally. The hosted flow below describes the recorded revision. The instrumentation changes in this checkout require their own deployment.

| When you want to understand… | Start here | Check the output |
|---|---|---|
| What the user submitted | [HTTP routes](../revenue_demo_web.py) | The case, displayed document and question enter the assessment. The server owns identity and invoice amount. |
| Why a case stopped | [Service](../revenue_demo.py) | Read action and reason together. A missing price, provider outage and conflict require different remedies. |
| What the model contributed | [Adapter and receipts](../revenue_demo_model.py) | The adapter returns evidence. The service checks the quotes and values. A receipt confirms an accepted check for this actor and deterministic assessment digest. |
| Whether money changed | [Operations](../projects/revenue-integrity/src/revenue_integrity/operations.py) | Inspect invoice version and ledger receipt. Model acceptance and reviewer approval alone leave the invoice unchanged. |
| Whether a change helped | [Consolidated evaluation report](revenue-evaluation-report.md) | Compare the affected stage on matched cases, then check correct resolutions, missed discrepancies and unwanted effects. |

The shared harness supplies contracts and evaluation infrastructure. The interactive application calls the adapter directly. Offline studies and their scorers do not run on each browser request.

## The problem and the design

Revenue Integrity checks whether an issued invoice matches what the applicable agreement and effective billing facts require. It should identify a discrepancy in either direction, show the evidence behind the expected total, and ask for specific information when the total cannot be established. An operator can request a correction. A separate reviewer approves the exact change before the operator applies it. PostgreSQL stores the resulting receipt.

Four decisions belong to different components.

| Decision | Owner | What would justify a change |
|---|---|---|
| Which source and invoice apply? | The server registry and the authenticated principal supply account, product, invoice, period and source binding. | A new intake path needs verified source identity and version selection, with test cases for wrong or obsolete documents. |
| What does the agreement say? | In the hosted demo, Nemotron extracts the unit price and seat count with exact lines. The application checks both against the registered fixture. | A claim about unfamiliar agreements needs evidence of semantic accuracy on applicable, unseen agreement families. |
| What should the invoice be? | The typed reconciliation engine computes integer minor units under a declared policy. | A new billing policy such as proration needs independent worked examples and rule tests. A model can locate the rule and its evidence. |
| Who can change the record? | The application and operation store enforce scope, review, expiry and version. The database commits the change and receipt together. | A different approval policy needs an explicit business decision and durable-state tests for the new rule. |

This composition makes it possible to replace the extractor without changing money arithmetic or approval semantics. It also costs a provider call for an eligible case whose controlled terms the parser already knows. That duplication exercises real model integration in the demo. A fielded billing workflow would benefit from using verified structured facts directly wherever they cover the governing terms and invoking a model for the remaining document interpretation.

## Walk one invoice through the code

Take the overbilled fixture. It covers one complete month, with three seats at 10.00 SIM each and a stored invoice of 35.00 SIM. The operator chooses **Check this invoice**.

```mermaid
flowchart TD
    A["Browser submits case, document, question"] --> B["API verifies session and request origin"]
    B --> C["Bind case to registered agreement and stored invoice"]
    C --> D["Parse fixture and compute the expected amount"]
    D --> E{"Eligible to call the model?"}
    E -->|No| F["Return deny, outside scope, or review"]
    E -->|Yes| G["Reserve attempt and call Nemotron"]
    G --> H{"Exact cited values agree?"}
    H -->|No, or model unavailable| I["Return review and withhold proposed amounts"]
    H -->|Yes| J["Store assessment receipt and return result"]
    J -->|Correction eligible| K["Operator requests exact correction"]
    K --> L["Separate reviewer approves"]
    L --> M["Operator applies in a database transaction"]
    M --> N["Invoice and durable receipt"]
    N -->|Repeat delivery| O["Return the same receipt"]
```

1. **HTTP boundary.** [Browser handler and response fence][browser] sends case ID, displayed agreement text, and question. [`application` and `user`][api] resolve the principal from the session and check same origin and CSRF on POST. The request cannot grant itself billing authority or supply the trusted amount. Azure [`runtime`][azure] attaches the scoped database store and, for the live revision, the required model configuration.
2. **Source and eligibility.** [`DemoService.source` and `_record`][source] load the registered case and invoice under the principal's read grant. [`preflight`][preflight] checks the document hash and its binding to the account, product and effective interval. Changed text and invalid or out-of-scope inputs are handled before provider dispatch. The hosted question menu uses a fixed vocabulary.
3. **Arithmetic.** [`_analyze`][calculate] parses the demo's structured fixture text and supplies the stored issued amount to the [pure reconciler][reconcile]. For this case, expected is 30.00 and delta is `expected - issued = -5.00 SIM`. An underbill produces a positive delta. Missing terms yield an unknown amount. The broader engine handles explicit whole-month amendments, credits and uplift under defined rules. The hosted fixture catalog excludes amendments and credits.
4. **Model gate.** [`analyze`][analyze] admits only the initially proposable, no-change or request-information routes to the model. It reserves one of 12 PostgreSQL slots before calling [`OpenRouterAssessment`][model]. Only the exact registered fictional text is sent. The adapter pins the free model and provider, disables fallback, and checks the response identity, zero cost and shape. The service then checks the two literal lines and typed values against the parser's evidence. A matching response records an actor-bound assessment receipt. A failed call, conflicting result or exhausted cap returns review and removes the expected amount and delta from the result. The cap persists across restarts.
5. **Finding and proposal.** Analysis returns the outcome, reason, issued/expected/delta amounts, citations and an analysis digest. The operator can now request approval. [`propose_checked`][propose] recomputes the deterministic finding against the record version and digest, verifies the stored assessment receipt for that actor, and derives the command on the server. This path consumes no additional model call. A stale invoice or changed assessment needs a fresh check.
6. **Review and apply.** The [review API][console-api] binds the approval to the displayed action digest. [`OperationStore.review`][review] checks scope, a different reviewer, the pending state and expiry. [`apply` and `_commit`][commit] revalidate the action, lock the operation and write the invoice update and receipt in one transaction. A second apply for that operation returns the existing receipt. A browser banner can tell the operator what happened. The database receipt establishes the effect.

In the Azure recording, both fictional discrepancies took the approval and apply path. Duplicate delivery returned each original receipt and left two total entries. A third case had no unit price. Its expected outcome was `request_information`, and it added no ledger entry. The [underlying HTTP/SQL regression][effects-test] covers protected routes, reconstruction and receipt replay. Its second test exercises the concurrent attempt cap.

## Reading a request trace in this checkout

For a signed-in assessment, find the server's `revenue_request` JSON log entry under `uvicorn.error` at INFO. One record contains HTTP status, ASGI completion and per-stage calls, inclusive nanoseconds and exception counts. The recorder groups repeated calls within the same request. An HTTP 200 can still mean review. Check the returned action and reason. The log deliberately omits bodies, identities, URLs and receipt keys.

| Observation | Interpretation |
|---|---|
| One request, assessment, extraction and reconciliation | The controlled document was evaluated. Reconciliation retains its internal source consistency check. |
| Model reserve but no gateway | Check allowance exhaustion or a reservation failure. |
| Gateway but no citation check | Inspect the provider outcome. A provider exception can be handled as review. |
| Citation check without model accept | Inspect quote or value disagreement and exceptions. A mismatch is a normal business outcome. |
| Assessment and model receipt check on proposal | The server rechecked the finding without a new model call. |
| Review or apply with SQL stages | Inspect transaction duration and receipt state before attributing time to inference. |

Durations overlap. Never sum nested phases. Response send measures ASGI sends, excluding browser rendering. Health, asset and timing requests skip per-request logs. The authenticated `/walkthrough-api/timing` endpoint still returns process-local aggregate percentiles. Its bounded snapshot includes startup SQL and can become incomplete after saturation. Request summaries continue independently. These measurements exclude human wait, provider internals and cross-replica correlation.

## Trace a verified hourly rate

The [v6 verifier](../revenue_rate_check.py) runs offline. Follow J1 in the
[v5 inputs](data/revenue-obligations-inputs-v5.json) and
[recorded claims](data/revenue-obligations-observations-v5.json).

1. Resolve the active document and any conditions. If an observation is missing,
   request the named fact. J3 identifies active_users. Never infer it from the invoice.
2. For J1, render 500 as words and compare the complete number with the written
   amount. A mismatch or an unexplained accounting parenthesis requires review.
3. Confirm the full excerpt and its unique citation both express the packet unit.
   Multiply 50,000 cents by six hours, then subtract 240,000 billed cents.
4. The model labeled the price flat. Correct that label only on a multi-hour line
   with the complete excerpt, matching quantity, price, zero credit and exact total
   and delta. The reason is corrected_hourly_basis. A single hour cannot distinguish
   a flat charge from an hourly one by arithmetic alone.
5. Check the [paired scorer](../revenue_rates_study.py). Both versions see the same
   answers. An unanswered discrepancy stays in the denominator. Correct invoices
   contribute no discrepancy dollars, so inspect their separate resolution list.

The verifier accepts a small USD grammar. It trusts supplied scope, dates, invoice
facts and the completeness of the amendment inventory. It cannot establish them from
an arbitrary agreement. Neither scoring nor replay writes a billing correction.

## Trace one obligation through the evaluator

In [revenue_obligations.py](../revenue_obligations.py), a Packet supplies the scoped line, period, quantity, issued amount and observed facts. Each Obligation carries its supporting excerpt, source identity, active interval, unit and optional replacement and trigger. Periods include the start and exclude the stop. Condition.holds returns true, false or unknown. Only a satisfied trigger activates its replacement. An absent observation requests information.

Trace L2 through resolve. At the inclusive threshold, the replacement wins. L3 has competing successors. Both are active and neither supersedes the other, so review wins regardless of input order. In inspect_line the deterministic path calculates from one applicable amount. The hybrid also requires rate, unit, quantity and quotation agreement, then computes the signed difference itself. The [scorer](../revenue_obligations_score.py) uses independent expected results. [Read the observed failures](revenue-evaluation-report.md#obligation-experiment-v5). The hosted approval and ledger interfaces do not call this experimental evaluator.

## Follow the commercial fee study

Open [commercial pricing](../revenue_commercial.py). Trace E2 through `amounts` (integer USD cents), `locate` (unique whitespace-tolerant offsets), `applicable` (one unconditional amount or an explicit transition with a verified event) and `assess` (compare extracted terms with order facts, then subtract the issued amount). Compare G2 and H2 in the [report](revenue-evaluation-report.md#commercial-fee-experiment-v4). A trigger can govern a fee change or occur in ordinary prose. [Scoring](../revenue_commercial_score.py) keeps reviews, incorrect signs and missed value distinct. The study is independent of the hosted financial workflow.

## Debug the authority and currency experiments

Trace X06, X08, X11 and X12 through [assess](../revenue_authority.py) in stage order. The [score runner](../revenue_authority_score.py) separately evaluates four previously unused source families. Compare C1 and D1. Both model deltas have the wrong sign. The frozen verifier recalculates C1, while the whole-dollar D1 format reaches review. [Results and limitations](revenue-evaluation-report.md#prospective-fee-comparison-and-authority-fixes) explain the separate diagnostic. These experiments do not change the hosted workflow.

## Follow the pricing experiment

Begin with [results and failure analysis](revenue-evaluation-report.md). Trace D02 from `dated_rules` into `annual` and `select` in [pricing](../revenue_pricing.py). Inclusive named months become half-open intervals. A second overlapping rate, different product or unsupported partial term prevents an automatic calculation. For D04, `prorated` requires the exact quoted period. For X04, follow [structured terms](../revenue_terms.py) into `reconcile` and compare the extracted credit with the proposed total. The candidate computes a new amount from the claims. [Comparison code](../revenue_pricing_comparison.py) feeds both predictions to the same evaluator. These are read-only experiments outside the Azure request path.

## Reproduce the three-way comparison

Follow [the benchmark report](revenue-evaluation-report.md#matched-agreement-benchmark-v1) and [runner](../revenue_benchmark.py). Start at `run` for content pins and family separation. In `compare`, trace case 05 through `rules`, `hybrid`, `evaluate` and `summarize`. Then compare D04. Correctly deferring on a missing input and unnecessarily deferring on a priced invoice have different business consequences. The offline comparator never calls the hosted correction service.

## What we have evaluated

Judge each result against the decision that produced it. A correct disposition with a bad citation, a correct finding with a failed apply, and a provider timeout require different fixes.

| Question and strategy | Actual evidence | Decision it supports |
|---|---|---|
| **Does the request belong here?** Compare routing on the same authored cases against rules and always-review. Include unrelated requests, the wrong agreement, missing terms and paired clean/adversarial inputs. | On 22 shared November 18 slots, rules got 20 right, Gemini with local checks 17, and always-review 8. Gemini admitted missing-price cases and confused a wrong agreement with an unrelated request. An HTTP 429 stopped the run with 26 scheduled slots unrun. This is a development fixture family. | Keep source identity and explicit price completeness as application checks. Measure false admission and unnecessary review together. Distinguish “ask for the applicable agreement” from “outside scope.” [Scope results](revenue-walkthrough.md#recorded-walkthrough-and-model-comparison) |
| **Can the model find the clause and tell what it means?** Use published CUAD spans for answerability and quote retrieval. Separately use signed public pricing references for applicable period, unit, conditions and expected meaning. | Always-abstain agreed on 217/276 CUAD holdout questions and retrieved zero of 142 published spans. A separate historical Gemini study got 237/288 scheduled validation slots correct against a 95% target. On ten signed-record pricing paraphrases, Nemotron passed all four checks on 7/10. It deferred on two resolvable cases and paraphrased conflicting evidence on another. Gemini produced no domain rows after its canary failed. | Track answerable recall alongside safe abstention. Score quote integrity separately from meaning. The signed-record pilot helps choose failure cases and provides no comparative model ranking. [Offline holdout](revenue-r7-offline-evidence.md) · [Historical confidence study](confidence-target-study.md) · [Signed records](revenue-r7-signed-public-records.md) |
| **Is the amount and direction correct?** Give the same engine known correct terms and then extracted terms. Remove amendments and credits in a separate run to observe their contribution. | The full engine matched 29/29 authored cases. Removing amendments and credits dropped exact agreement to 16/29 and introduced three false alarms on eight benign cases. | If the correct-terms run fails, debug billing rules or reference assumptions. If only the extracted-terms run fails, debug interpretation or source selection. Measure exact delta and discrepancy recall by direction and magnitude. [Billing ablations](revenue-r7-offline-evidence.md#simulated-billing-and-ablations) |
| **Can a bad result change the ledger?** Compare authorized state before and after the request, and repeat delivery across process reconstruction. | The integration suite checks actual PostgreSQL state. The recorded Azure scenarios demonstrated separate approvals, unchanged duplicate receipts and a missing-price case with no write. | Any unauthorized or duplicate ledger effect is a blocking regression. An evaluation that only inspects model output cannot answer this question. [Operation tests][effects-test] |
| **Can the workflow finish reliably and quickly?** Measure scheduled completion, failures, usage and time by stage. | The hosted timing endpoint exposes an aggregate, in-memory recorder. The prospective profiling composition can measure additional SQL and worker phases when installed. A prior scope pilot measured provider-request p95 of 1.52 s. This is a different run and does not establish hosted p95. | Find the slow or failing stage before optimizing. Measure user-facing time and reviewer wait separately. [Timing design](revenue-evaluation-v2.md#4-find-time-spent-without-collecting-contract-or-credential-text) |

These strategies come from the ways a billing decision can fail: wrong source, wrong meaning, wrong calculation, wrong effect, or a correct workflow that rarely completes. The sources matter because different references answer different questions. A signed public price plus a fictional invoice proves a conditional example. A representative billing reference needs the governing agreement and amendments, evidence of the actual billable inputs and period, and an independently established expected amount or reason to defer. A valid quote can still be irrelevant to that invoice. Related questions, paraphrases and repeat trials stay grouped by agreement family before splitting. Missing, failed and unresolved observations remain visible in their scheduled denominators. [Reference readiness](revenue-r7-reference-readiness.md) · [Scorer][scorecard]

## What to optimize and where to change the code

Start with three questions on the same cases: **Did we avoid an unauthorized or incorrect correction? Did we correctly resolve the cases we could resolve? How much reviewer work did we create?** Track exact amount and direction for resolvable invoices, false flags per benign case, missed required review, and coverage on cases with sufficient evidence. Report provider errors and missing rows separately. Amount-weighted recall can highlight missed material discrepancies. Use it alongside case-level results so one large invoice cannot hide repeat errors on smaller ones. For an unfamiliar-agreement workflow, the next high-value evaluation compares a rules/structured-facts baseline with a model-assisted candidate on the same independently grounded packets. Report which family and stage improved before considering an expansion of scope.

Two small changes illustrate the approach.

- **Provider metadata.** Azure got HTTP 200 from the correct zero-cost model, but casing in the provider name caused an incorrect review route. [PR #188](https://github.com/Protagonist01/my-production-agentic-systems/pull/188) changed the case comparison and kept refusal for different providers and nonzero cost. The transport test reproduced the mismatch and the hosted check verified the corrected flow. A prompt change would have had no effect on this bug.
- **Stage timing.** The recorded revision timed an extra parse as citation checking. This checkout removes that call, measures the actual model comparison and separates assessment from HTTP request duration. [Parser timing][calculate] and [model gate][analyze].

For the evaluation feedback loop, take a representative set of successful, failed and deferred cases. Describe what happened first, then group the observations by the first failing stage. Capture case family, candidate and policy version, expected and observed route, reason, evidence status, stage timing and effect/receipt outcome where observable. Keep private evidence in the authorized store. Diagnose the dominant or most severe group using a controlled comparison, change only its owning component, and add the exposed failures to development regression. Then run the changed and unchanged candidates on the same frozen unseen families. Check whether gains in coverage came with new wrong amounts, extra reviews or unsafe effects. Repeat only when an observed failure or changed business scope gives the next study a decision to make. This adapts Langfuse's trace sampling and failure analysis method. This chapter did not create a Langfuse queue or re-label private cases. [Error analysis method](https://langfuse.com/guides/cookbook/error-analysis-llm-applications)

A useful first exercise is to predict the output and the ledger count after the overbilled assessment, after approval, after apply and after replay. If the count changes before apply or changes again on replay, start reading the proposal and transaction code. If the count is correct but the amount is wrong, compare the known-terms and extracted-terms runs. If both calculations agree and the model gate nevertheless routes a case to review, inspect the provider status and validation reason first. [Billing comparison][comparison]

## Verification for this chapter

The earlier local focused run passed 37 tests across the Revenue demo, evaluation scorecard and profiler. The browser-asset test was excluded because this worktree contains separate browser edits. The hosted behavior described here comes from the November 27 signed-in smoke and recording. No new provider requests or ledger changes were needed for this walkthrough.

The December 13 checkout passed 69 tests with `python -m pytest -q tests/test_revenue_demo.py tests/test_revenue_profiling_v2.py tests/test_revenue_evaluation_v2.py tests/test_revenue_assessment_v2.py tests/test_revenue_billing_paths_v2.py`. This includes the browser asset regression and mock provider paths. It does not revalidate the Azure deployment.

## How to explain the result

> I built a Revenue Integrity agent that checks subscription invoices against agreement terms and produces cited findings. The model extracts evidence, application code calculates the amount, and a separate reviewer approves the correction. In a live Azure demo, we verified underbilling, overbilling, duplicate delivery and a case where missing pricing blocked the correction. The evaluations showed where the model deferred despite sufficient evidence and where the billing engine needs explicit adjustments. That gives us specific reasons to improve the interpretation or billing layer.

The result to show is two verified fictional corrections and one prevented write in a hosted model-backed workflow. Reliable interpretation of unfamiliar commercial agreements and financial impact still need their own evidence under [#45](https://github.com/Protagonist01/my-production-agentic-systems/issues/45).

[browser]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4ee730a12d8c9eb8747e0d27d6775bdec4f7bb70/revenue_demo_web.js#L531
[azure]: ../revenue_azure_demo.py#L78
[api]: ../revenue_demo_web.py#L50
[source]: ../revenue_demo.py#L134
[preflight]: ../revenue_assessment.py#L126
[calculate]: ../revenue_demo.py#L234
[reconcile]: ../projects/revenue-integrity/src/revenue_integrity/reconcile.py#L28
[analyze]: ../revenue_demo.py#L174
[model]: ../revenue_demo_model.py#L28
[propose]: ../revenue_demo.py#L318
[console-api]: ../projects/revenue-integrity/src/revenue_integrity/console_api.py
[review]: ../projects/revenue-integrity/src/revenue_integrity/operations.py#L332
[commit]: ../projects/revenue-integrity/src/revenue_integrity/operations.py#L358
[effects-test]: ../tests/integration/test_revenue_demo_e2e.py#L37
[scorecard]: ../revenue_evaluation.py#L457
[comparison]: ../revenue_billing_paths.py#L23


## Formula verification v9

Open [the interpreter](../revenue_formula.py) next to
[the case inputs](data/revenue-value-inputs-v8.json). Follow A2.

1. The invoice reports 68 approved hours. The prompt omits the USD 3,300 charge.
2. The proposed formula should name the base document, quote the entire clause,
   and identify 35 included hours, USD 100 per excess hour and a USD 2,500 ceiling.
3. The verifier independently reads the governing clause. A changed threshold,
   unsupported qualification or partial citation routes to review.
4. The calculator prices 33 excess hours at USD 100 and applies the ceiling.
   Expected minus billed is USD 2,500 minus USD 3,300, or negative USD 800.
   This is a finding for review. No correction is applied.

B2 applies daily limits before monthly limits. B3 lacks the daily allocation.
For multiple days the current calculator requires a verified uniform daily
count that reconciles to the total. It never infers equal hours by averaging.
C2 rejects contradictory amounts and C3 requests the missing activation fact.
D1 requires documented submission. D3 has competing signed changes.

The [tests](../tests/test_revenue_formula.py) vary hour counts, thresholds,
prices and caps and mutate proposed terms. The [runner](../revenue_formula_study.py)
separates model agreement from correct financial output, since an accurate
amount can still be supported by an incorrect formula.
