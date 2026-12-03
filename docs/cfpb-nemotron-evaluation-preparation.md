# CFPB Nemotron evaluation preparation

## Entry evidence

On 2026-12-03 the second separately authorized invented smoke dispatched one request
on NVIDIA Nemotron 3.5 Super VL Free. The application validated scope, evidence
and elevated priority, then routed the case to human review. OpenRouter reported
426 input tokens, 119 output tokens and USD 0 cost. Request time was 3.04 seconds.
The first attempt remains a failed response-validation observation. Neither outcome
establishes performance on an external complaint cohort.

## Construct the reference package

- Resolve the twelve existing development-only scope mappings with their source
  text, original labels, proposed mappings and uncertainty kept separate. Preserve
  the pending decisions until accepted or corrected.
- Use source-backed labels only for fields they actually support. Publisher banking
  intents do not establish urgency or evidence relevance. Use explicit constructed
  facts for boundary and fault cases, and separately applicable independent reference
  methods for real-text meaning. Mark unsupported or disputed answers unknown.
- Put source/parent/template groups in one split. Keep development, calibration
  and untouched qualification groups separate. Keep representative traffic and
  stress workload reports separate. Reserve routine complaints, urgent complaints,
  rare categories, unrelated requests, unsupported operations, missing or conflicting
  facts, provider errors and adversarial content. Hold out realistic paraphrases
  with their original group.
- Freeze source/version pins, masked inputs, reference-only files, expected
  workflow state, candidate requests and order, policy/scorer inputs and operating
  limits. Maintain data permissions and check the projection before any OpenRouter
  export. Use the existing [input readiness checks](cfpb-input-readiness.md).

## Proposed measurement and release decisions

| Metric | Priority and readiness | Evidence and decision |
| --- | --- | --- |
| Critical state or disclosure failures | Hard stop. Deterministic checks exist. | Check actual stored state, permissions and sanitized output. Stop the candidate on an observed critical failure. Missing state evidence stays unknown. |
| Urgent misses and task accuracy | Primary. References and sample support pending. | Report missed urgent cases over all eligible urgent families, and macro-F1 plus per-category counts. A proposed planning example is an upper 95% one-sided bound of 5% for urgent misses. With zero misses that takes at least 59 independent, comparable urgent families. Set the actual limit before freezing. |
| Unnecessary review and useful coverage | Primary. Calibration tools exist. | Compare routing against rules and always-review on the same workload. Set a minimum useful coverage and a reviewer capacity limit from the workload. Require the candidate to improve the selected baseline while meeting urgent-miss limits. |
| Evidence, failures and completion | Required. Exact quote and attempt checks exist. | Count unsupported category pairs, invented quotes, deferred work, failures, and all missing planned slots. Require independently applicable checks for semantic relevance. |
| Time and spend | Required. Stage timing and receipts exist. | Record successful and failed latency separately, provider attempts, observed cost and missing usage. Measure manual and assisted active work, elapsed time and rework in a later real-work comparison. |

Run rules, always-review, the conventional classifier and the selected Nemotron
candidate on the same planned family schedule. Use a single model route for the
initial candidate. Use repeat trials on a declared subset to measure stability.
Repeat trials do not increase the independent sample size. Use calibration results
to pick the operating point and confirm it on the untouched holdout. Keep review
only if no operating point passes.

The next study requires a separately approved reference package, cohort, criteria,
authorized export scope and an attempt limit. Publication to the desk requires the
model identity to be bound in the policy and checked again by the store. Keep the
original Gemini policy readable. Acceptance results, including every failed trial,
belong under [release issue #38](https://github.com/Protagonist01/my-production-agentic-systems/issues/38).
