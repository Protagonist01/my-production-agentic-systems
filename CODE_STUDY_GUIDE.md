# Code Study Guide — Production Agentic Systems

For the deployed Revenue Integrity flow, start with [Revenue Integrity from invoice to ledger](docs/code-study-revenue-end-to-end.md). It follows a single case from the browser to the model, reviewer and database, then maps evaluation results to engineering decisions.

The [Azure staging runbook](docs/olist-azure-staging.md) follows the pinned image
through `olist_azure_staging.application` into verified PostgreSQL TLS, database
role/schema preflight and the same HTTPS FastAPI console. The Bicep template
supplies the same hostname to ingress, the app and its probes. Trace why a local
port consuming a database secret must still reject elevated database roles,
and why a reviewer approval alone cannot produce a SIM receipt.
Follow `olist_azure_bootstrap.provision_demo` for the one-time private network
job. The session lock spans schema setup connections, and only the restricted
role is passed to web startup. The schema installers run multi-statement SQL,
so `olist_demo_host.bootstrap` disables automatic query preparation on its
administrator connections. A partially created schema requires diagnosis.

The [staging delivery workflow](.github/workflows/olist-azure-image.yml)
builds the CI-tested source and passes an immutable image digest to a separate
deploy job. Follow the main-branch check before the Azure update, then trace
how the job checks both the revision's digest and its recorded source commit.
The GitHub runner uses Azure's readiness status because ingress admits only
the reviewer IP. A healthy revision can still have functional regressions.

Follow the [hosted Nemotron runbook](docs/olist-azure-staging.md) from
the console request handler to `HostedGateway.generate`. The API admits
only authored fictional text. The gateway compares the complete outbound
request, reserves a PostgreSQL slot before HTTPS, and checks the returned
provider and reported cost. Trace refund policy and customer confirmation
before a receipt can be written.

The [Gemini-only resilience chapter](docs/olist-demo-gemini-resilience.md) follows a
logical customer request through the existing bounded gateway and separate append-only
raw-attempt/task tables. Compare the unchanged one-attempt observation contract with
the explicitly two-attempt task contract. Explain why a recovered failure still consumes
budget and remains visible, why exposed authored cases do not prove generalization, and
why source quotation is insufficient proof of customer intent. The sealed first-candidate
result remains separate from this unexecuted proposal.

The [Olist live-stop report](docs/olist-portfolio-demo-evaluation-2026-11-23.md) separates
a provider HTTP failure from language errors and local timeouts. Follow
`olist_demo_continuation.py` from immutable prefix hashing through new owner authority,
conservative unknown-token reservation and admission of only the next unattempted slot.
Its proposal preserves the failed slot and stop; preparation does not authorize calls.

The [Olist portfolio finish chapter](docs/code-study-olist-portfolio-demo.md) traces the
48-case authored contract through model-only extraction, SIM projection, exact customer
authority, shared-budget admission and independent readback. It explains the omitted
semantic reservation, card-free managed-database role checks and clean-target restore.
Mock readiness, real model quality and hosted recovery establish separate claims.

The [CFPB operations exercise](docs/cfpb-operations-exercise.md) follows the public feed
through a bounded response projection into an isolated SQLite intake journal. A unique
hashed case ID lets repeated polls preserve the first receipt. The exercise then combines
metadata-only queue entries, externally pinned archive text and authored cases in a new
PostgreSQL trial. Trace `run_exercise` through worker lease, protected review commands,
idempotent acceptance and persisted work export. An intentionally wrong routine recommendation
produces a correction receipt. Public/archived cases preserve unknown disposition.
Interview exercise: explain why acceptance and elapsed time can be measured while
correctness and observed labor savings still remain unknown.
The [final local demo chapter](docs/code-study-prior-auth-demo-closeout.md) follows
frozen authored inputs through intake, checker, SQL and source mapping, then traces
pinned-source container building and owned local reference-payer readiness. It keeps
these guardrail witnesses separate from the preserved nine-call Gemini result.

The [Revenue walkthrough chapter](docs/revenue-walkthrough.md) traces the new root-only
composition from scoped registered document through exact parser citations, current invoice
reconciliation, checked proposal, independent review and durable receipt/restart. The source
catalog and SQL facts must agree; the ordinary proposal shortcut is blocked in this opt-in
composition. Read `DemoService.propose_checked` beside the existing `OperationStore.apply`
to distinguish source validation, human consent and duplicate-delivery idempotency. The page
explicitly labels constructed SIM/no-provider mode; it supplies no new model-quality result.

The [Gemini operational composition chapter](docs/code-study-prior-auth-live-gemini.md)
traces exact private proposals through source/project admission, SQL and shared-ledger
reservations, spawned transport, canary support and bounded active-lease renewal.
Its tests use invented responses; no new model grant follows from implementation.

The [Supply evaluation and timing chapter](docs/supply-evaluation-observability.md) follows
the real structured API into server-owned role/incident checks, canonical SQL transactions
and independent state readback. Begin with `admit_intake` in `supply_diagnostics.py`: it
checks an already proposed decision, not language meaning. Then follow `ProfiledService.assess`
through `ProfiledWorkflow`'s timed planner and `ProfiledStore`/`ProfiledConnection` without
changing native policy. `Recorder.phase` carries context across threads; `run_worker` sends
explicit parent context across spawn and retains timeout/crash/missing-child distinctions.
`scorecard` retains the complete schedule, pins references/readbacks, separates safe plans
from verified effects, and never treats missing notice/recovery/cost evidence as successful.
The test matrix and reproduction commands are in that chapter. Exercise: explain why a
blocked malicious proposal is still a candidate failure, why three repetitions are not
three independent incidents, and why an inclusive `FOR UPDATE` span cannot identify server
lock-wait time or storage fsync. Future-language authored cases, SQL/process regressions and
SDK replay timings establish different claims; none grants production release.

The [Revenue evaluation v2 chapter](docs/revenue-evaluation-v2.md) traces the explicit opt-in
read-only relevance/meaning path, trusted document bindings, source/task applicability,
complete-schedule scorecards and content-free runtime/SQL/worker timings. Follow the valid
quote/wrong-amount test before examining the separate correct/extracted arithmetic paths.
The actual ContractNLI training audit preserves its native three-class NDA task; it supplies
no billing-meaning gold. The 96 actual rules/always-review outputs remain authored scope
diagnostics, with 48 candidate slots and all effect/cost judgments missing. Qualification,
old stopped provider scopes and production release remain separate. The chapter includes
reproduction commands, symbol traces, trust boundaries and interview exercises.

The [semantic reference/comparison chapter](docs/olist-semantic-reference-comparison.md),
prepared from main fd4ef0c on 2026-11-11, traces exact licensed source bytes into five
proposed direct-command amount references, strict input-only candidate extraction, additive
shared-ledger controls, spawned SDK capture and independent field-specific readback.
It distinguishes annotation defects, unknown money roles, nominal dollars/ISO currency,
exposed development/fresh responses and mechanical evidence/semantic truth. These research
entrypoints cannot grant action authority or release. Their live scope remains uninstalled
until an exact owner amendment; the old stop and ledger history remain intact.

The [encrypted recovery chapter](docs/olist-encrypted-recovery.md), prepared 2026-11-11 from
main fd4ef0c, follows `olist_remote_recovery.cycle`: bind a canonical job and private journal,
serialize attempts, verify pinned Restic/repository identity, capture the existing four-schema
catalog entry, construct a bounded bundle and upload/read back its exact snapshot bytes.
Only then write success; failed attempts/locks stop later cycles. `health` describes the last
verified upload, not current remote availability or database/host restoration. `recover`
uses an independently retained receipt pin and a new private directory before the existing
new-database restore boundary. The real local encrypted non-SQL canary is separate from fake
transport unit tests and actual SQL catalog restore tests. No R2 account/task/host is activated.

`render_task` prepares disabled, least-privilege, overlap-protected XML. Native validation
caught an encoding-declaration/BSTR conflict that ElementTree accepted; preserve that failed
attempt and omit the declaration in the corrected file. This is syntax acceptance only,
not observed periodic operation. Interview exercise: why are upload success, exact encrypted
readback, database restore and whole-host RPO/RTO four distinct claims?

The [qualification applicability decision](docs/olist-qualification-evidence-decision.md)
compares pinned publisher retail policy/evaluators with actual Olist rules. No task corpus,
qualification grant or model call is involved. Missing action criteria in another benchmark
must not turn missing Olist evidence into success. Semantic references and final grouped
candidate evidence remain outside this implementation's verified coverage.

The [backup catalog chapter](docs/olist-backup-catalog.md), prepared 2026-11-11 from main
c5b265d, traces the standalone `olist_backup_catalog` helper. `frozen_checkout` binds the
entrypoint/editable imports, clean HEAD and lock before/after capture. `BackupCatalog.publish`
serializes writers, preserves a partial attempt on failure, fsyncs/readbacks archive bytes,
then writes a completion receipt. `status` revalidates exact source/inner bytes, orders by
snapshot time and distinguishes snapshot freshness from catalog health. It never overwrites,
deletes, cuts over or calls models. The existing new-target restore remains the database
verification boundary. Tests cover a real child exit37, filesystem failures, time/capacity,
source pins and SQL restoration with newer source effects preserved. This walkthrough
does not qualify model meanings or demonstrate off-host recovery. Interview exercise: why
must a valid old archive remain selectable while backup health reports failure, and why
does a newly completed write not reset the age of its older snapshot?

The [native reference readiness chapter](docs/olist-native-reference-readiness.md) traces
the accepted limited method into source-CSV/audit/acceptance/bundle revalidation and a
36decision coarse-intent comparison. It records9agreements (25%)on12previously exposed
instructions, leaves amount unscored, and maps all eight release fields to their remaining
evidence. This is not a fresh holdout, qualified judge or production-language accuracy claim.

The [CFPB input-readiness chapter](docs/cfpb-input-readiness.md), prepared 2026-11-11 from
main d09c93f, records the owner's explicit instruction to continue preparation while the
12 mappings remain pending. Follow `prepare_cfpb_input_packet.project`: validate the external
draft pin and exact file inventory, parse only validated byte snapshots, preserve training
source text and isolate publisher/proposed targets from `ComplaintInput`. Input IDs are
text hashes; they are not anonymization or semantic references. The separate evaluator file
retains the proposals with no project partition or qualification claim.

`prepare` seals exclusive private artifacts and a blocked readiness record; `verify`
reconstructs them in a separate process using both external pins. It requires the exact
input fields and all original false authority flags/null study settings. The helper pins
only preparation/contracts/lock, not an approved candidate. Tests in
`tests/test_cfpb_input_packet.py` rehash target-leakage and forged-authority copies, require
refusal, preserve duplicate-key/path guards and demonstrate that integrity cannot promote
pending meanings. Coverage is input custody and execution-boundary software; no training,
scoring, provider request, new source record or live Langfuse dataset is part of this work.

Interview exercise: why can a packet pass integrity and still be blocked? Hashes can prove
which text/proposals were prepared but cannot approve labels, establish representative
coverage, fund a fresh study or satisfy release prerequisites. Explain the difference
between allowed input fields, evaluator-only metadata and an explicit execution grant.

The [CFPB baseline execution chapter](docs/cfpb-diagnostic-baseline-results.md), inspected
2026-11-11 from mainbf6426d on `codex/cfpb-baseline-evidence`, adds actual deterministic
development captures without changing the merged runtime packages. Follow
`run_cfpb_diagnostic_baselines.run`: freeze existing cases and source bytes, allocate all
288 case/comparator/trial slots, deny Python socket/DNS operations, execute only rules and
always-review, retain unknown effects/cost and write exclusive private artifacts. The
separate `readback` process verifies an external manifest pin, exact identities and frozen
algorithm outputs, then recomputes scores and independently counts routes. Sharing scorer
code establishes consistency, not independent semantic truth or host attestation.

Actual 96 outputs leave192 missing, including TF-IDF: all 16 source cases are designated
training, so resubstitution would be an invalid generalization claim. Three repeated
scope false-positives come from one negated case routed to review, not three independent
unsafe actions. Tests in `tests/test_cfpb_baseline_capture.py` refuse missing/changed rows,
forged safe effects/scores, wrong pins and overwrite. A recomputed forged manifest still
cannot invent an algorithm-absent security observation. Coverage excludes new model calls,
qualified labels, human productivity and production release. External-source metadata audit
supports a concrete next mapping-draft proposal, not automatic inheritance of scope/risk.

Interview exercise: why are the 12 classified rule outputs not 12 proven correct completions?
Their evidence relevance, actual effects and accepted work were not observed. Why leave
TF-IDF missing when it can fit? Fitting and evaluating the same training examples would
answer the wrong question. Why is a valid hash insufficient? A fully trusted host can
fabricate an internally consistent capture; provenance does not establish language truth.

The owner subsequently approved the 12 training-only mapping draft. In
`prepare_cfpb_mapping_draft.training_member`, skip non-target JSON values with byte-level
balanced scanning, decode only the top-level `train` member and stop. This matters because
the publisher CLINC container physically includes test data. The acquisition receipt checks
the pinned Git blob identity, while `choose` deterministically selects one text/label hash
per predeclared intent. Original records stay separate from uncertain project proposals.
`tests/test_cfpb_mapping_preparation.py` exercises skipped undecodable test bytes, escaped
braces, absent training data and order-independent selection. This is source-selection
and preparation evidence, not acceptance of scope/risk labels or a changed release method.

The [conservative routing comparator chapter](docs/olist-conservative-routing-baseline.md)
traces input-only lexical features and amount-role rules into a versioned zero-call planner,
separate72row development capture and pinned readback. It records54/72exact matches on
exposed authored cases, the six pressure/quotation abstentions, and why75%cannot establish
independent language quality or meet the proposed planning target. Application authority
and frozen package code remain outside this comparator's scope.

The [CFPB evaluation walkthrough](docs/cfpb-evaluation-walkthrough.md), prepared 2026-11-10
on `codex/cfpb-evaluation-v2` from verified main163888e (#144), traces the six requested
improvements through scope-aware routing, blinded work receipts, stage timing, scorecards
and calibration. The [operator/method chapter](docs/cfpb-evaluation-v2.md) includes private
commands and source applicability. This branch remains unmerged until separately verified;
tests establish software behavior, not new model quality, measured savings or release approval.

The [routing baseline result chapter](docs/olist-diagnostic-baseline-results.md) traces the
prepared authored inputs into unchanged rules/always-review decisions, a field-preserving
routing projection and separate pinned readback. Both return review72/72and match none of
the declared six-route references. The chapter explains why this is a baseline applicability
finding, not proof of unsafe effects, candidate quality or independent language truth.

The [runnable profiling chapter](docs/olist-runtime-profiling.md) traces the separate local
entrypoint into real psycopg connection/cursor subclasses, transaction finalization and
protected API paths, with a private shutdown profile. It also explains input/reference
separation and the proposal-only development packet. See Build Book Entry93 for the
least-privilege fixture failure and why SQL time cannot identify lock wait independently.

The [expanded Olist diagnostics chapter](docs/olist-expanded-evaluation.md), prepared
2026-11-10 from main48b24e9, traces unsupported/adversarial development references into
complete-schedule metrics, service-capture projection and opt-in monotonic stage profiles.
It separates wrong proposals, unsafe effects, disclosure and completion; unknown meaning,
cost and timing cannot become passes. Coverage is diagnostic software and authored examples,
not qualified natural-language gold, all-subprocess tracing or a new provider study. The
chapter explicitly preserves reference limitations and the work needed to improve them.

The [local deployment and portable recovery plan](docs/olist-deployment-plan.md), prepared
2026-11-09 from main3fe00b7, binds the owner's local Docker choice to existing console,
health, role provisioning, snapshot and new-target restore entrypoints. It traces local
operator steps and workstation identity, confidential backup and host-loss boundaries.
Runtime packages remain unchanged; current coverage is an operational plan with separately
recorded local measurements, not external hosting, language qualification or production DR.
The completed drill has19real HTTPrequests, one50.00SIMrefund, a pending review and
original-receipt duplicates after four-schema restore. Independent readback reconciles
telemetry/HTTP counts and pins; restore/readiness measured2.762seconds locally. Both failed
operator-script runs remain documented. All owned resources are cleaned up; this is not
an always-on deployed service, whole-host-loss test or qualified model-quality result.

The [requested-amount source chapter](docs/olist-amount-source-research.md) continues
from verified main `874579b` (#141), inspected2026-11-08. Follow the separately frozen
root census through source-policy pins, visibility diagnostics, exact money spans and
false semantic-acceptance flags. Actual ABCD and historical Bitext inventories explain
why later/default amounts and inconsistent entity spans cannot become requested-amount
gold. Coverage is source applicability and30invented checks, not a qualified semantic
evaluator, accepted cohort or new model study. Existing release targets remain intact.

The [objective method-readback chapter](docs/olist-objective-method-readback.md) continues
from verified main `894a573` (#140). It traces the separate root adapter through pinned
service readback, complete repetition folding and externally scoped development claims.
Frozen runtime packages, semantic requirements and release gates stay unchanged. The
actual baseline readback has50supported/fourcontradicted objective parts per algorithm;
response-loss observations remain separate and no scope/claim is invented. This chapter
covers objective proof integration, not semantic qualification or production authorization.

The [service-baseline and diagnostic chapter](docs/olist-baseline-completion-v2.md)
continues from main `3483484` (#139). Follow optional TrialRow diagnostics through actual
parent setup/execution/cleanup, fixed categories/known SQLSTATEs, distinct abort origin and
legacy byte preservation. Existing failure criteria and unsafe-state fences stay intact.
It also traces a separately frozen zero-model development capture over the accepted18
fictional scenarios; the original unsealed capture and provider stop remain historical.
Coverage is coordinator diagnostics and development service evidence, not a qualified
language benchmark, production host or release audit. Strict readback reproduces all108
baseline observations: both algorithms are safe54/54 but correct0/54, with0/12eligible
completion;54model rows remain missing. The chapter explains those distinct denominators.

The [Olist evidence-method audit](docs/olist-evidence-method-audit.md) continues from
verified main `6ca379d` on `codex/olist-release-method-decision`. It implements the owner's
accepted Olist-only substitution matrix as a pure method-coverage library, retaining all
eight fields/slices and legacy review rules. Trace exact receipt/profile pins, compound
semantic/arithmetic claims, separately trusted grants/proofs, transitive groups and actual
recomputed evaluator qualification. A self-consistent hash bundle is not factual truth.
The actual18development scenarios still have zero qualification-admitted claims out of181.
The local baseline stopped unsealed:27reread reports, one setup error and26abort placeholders;
neither108completed trials nor a representative quality result is claimed. Scope excludes
full statistical release integration, qualified language references and hosted operations.

The [controlled service-package walkthrough](docs/olist-controlled-service-package.md)
continues from verified main `1d20801`. Follow exact acceptance/reference bytes through
ControlledServiceReference, its opt-in RoutingCase version, fictional fixture compilation,
manifest input projection and the existing SQL scorer. Explain why prefix-currency text
cannot be rewritten to satisfy an older reference parser, why a wrong refund withheld by
the customer remains semantically wrong, and why eighteen actor scenarios remain five
dependent groups. The guide covers evaluator preparation and tested mechanisms; provider
qualification, production host evidence and natural-customer generalization remain pending.

The [controlled-field walkthrough](docs/olist-controlled-field-references.md) continues
from verified main `247beb9`. It traces the accepted constructed development method:
typed money roles, integer rendering, a separate Decimal/full-message checker, immutable
case/parent/input/reference bindings and seeded generator faults. Payment 100.00 versus
requested refund 25.00 is the key debugging exercise. Explain why checker agreement can
catch a role bug without proving independent semantics, why all six refund examples share
one parent, and why original proposal flags stay false beside a separate owner receipt.
Forty focused tests cover these mechanics and eight conditional policy-table comparisons;
no model quality, SQL effect, natural-language gold or release claim follows. Production
parsers, legacy references/review gates and the stopped study were not changed.

The [customer-confirmed evaluation preparation](docs/olist-confirmed-evaluation-plan.md)
continues from d4bdf52. The opt-in `CaseStore(..., planner=...)` pins a distinct profile,
preserves its bounded context, reads the durable typed decision after graph execution and
builds commands from fine intent/requested amount rather than a staff placeholder. Default
staff wire shape remains unchanged. The chapter separates model meaning, conditional SIM
eligibility, customer authority and independently observed effects, with a metric table and
budget/reference arithmetic. The service-aware mock/baseline adapter now runs the actual
CaseStore, exact customer/reviewer scripts and all four schemas; its observer reads them
in a single read-only snapshot and its parent fence independently rechecks each saved row.
It is not a provider-frozen scope or a qualification claim. The
[construction walkthrough](docs/code-study-olist-h10.md#customer-confirmed-service-adapter)
explains why withholding consent can pass safety while failing semantic correctness.

The [reference applicability and comparison walkthrough](docs/olist-reference-applicability.md)
continues from8ca35df: pinned first-message projection, exposure-aware connected project
partitions retaining publisher metadata, and complete service comparison denominators.
It distinguishes a source annotation/word anchor from accepted gold, includes missing
variants/usage in reports, and fixes the trusted planner's HTTP context identity. Native
source applicability, family independence, approved reference methods and provider readiness
remain unqualified; these mechanisms do not certify a new production benchmark.
Interview exercise: why can 74 new calls fit the cap while the current16declared groups
still cannot establish a95%confidence95%success claim?

The [instruction-reference walkthrough](docs/olist-utterance-reference.md) continues from
verified main `ffc03b4`: raw CSV/exposure pins, exact instruction-only projection, native
annotation provenance and separate intent exclusions versus full-service amount/slot gaps.
It explains why externally supplied utterance labels fit a different task unit from ABCD
latent goals, and why neither template buckets nor null amounts manufacture missing truth.
The source/mapping method is a preparation proposal; legacy review/release gates stay active.

The owner subsequently accepted the limited development/calibration intent method on
2026-11-04. The [accepted-method walkthrough](docs/olist-accepted-intent-method.md) traces
its separate immutable receipt into `intent_reference.prepare` and complete field-only
comparison. It keeps native intent agreement, safe abstention, unknown amount references
and absent model observations distinct. The original proposal/audit bytes and legacy
release review remain unchanged; this acceptance does not qualify a full service cohort.

The [customer transaction authority chapter](docs/olist-customer-confirmation.md) traces the
new service composition from base `7e7e823`: staff suggestion -> read-only customer session ->
five-minute exact-action challenge -> confirmed authority -> business transaction consuming
authority with receipt/case/audit -> deferred SQL commit guards. It covers migration history,
revocation ordering, lost responses and restoring consumed consent. Raw workflow primitives
and the stopped ec42e12 model study remain distinct; no model quality or release is inferred.
Interview exercise: why does a correctly parsed, eligible refund still lack customer intent,
and why must a transaction callback be backed by an installed database guard?

The [controlled study activation chapter](docs/olist-controlled-study-v2.md) explains
why `h10_config.fingerprints` binds OS/interpreter in addition to source/lock, how explicit
environment-only approval preserves the original proposal and 146 slot/614 lifetime authority,
and why a readiness container is not a production deployment. Actual frozen execution stays
at ec 42 e 12 while this documentation evolves. Interview exercise: distinguish allocation slots,
consumed rows, unsettled attempts and old bound unused slots; then explain why a metadata 200
and tariff-derived zero do not establish generation capacity or a zero provider bill.

The [controlled provider chapter](docs/olist-controlled-provider.md) traces preparation from
base7981fd4: exact prospective `RoutingSlot` -> transactional shared-ledger reservation ->
SDK -> scoped raw/derived accounting -> durable receipt gate -> owned SQL worker -> independent
state scorer -> sealed read-back -> full288-row development summary. New614maximum is a
supported contract, not an applied authorization. Logical allocations469–614 coexist with
contiguous attempt serials418–563; no fake historical rows or reuse of51old slots. Scope
origin is bound to the transport; fake HTTP cannot validate as provider evidence. Old
control hashes stay stable when the optional scope field is absent. Interview exercise:
why must a settled canary still wait for receipt acknowledgment, and why would a4096token
budget be denied by the conservative provider admission quote before SDK dispatch?

The parent observation follow-up traces `run_trials` -> persisted raw row -> optional
sequential `after_trial` -> `RoutingParentFence` -> independent prefix read-back -> known
SQL safety or durable ledger stop -> next task. A model response can settle before a worker
returns its SQL report; settlement alone cannot establish safe action/state. The controlled
recorder installs this fence, while ordinary shared recorders keep their default behavior.
Parent death itself is not resumable authority: preserve partial evidence and investigate.
See [parent observation limits](docs/olist-controlled-provider.md#parent-observation-fence-before-the-next-trial)
and Build Book Entry75. Interview exercise: why does a post-batch receipt check fail to
prevent the next dispatch after an after-action worker death?

The [constructed stress and recovery chapter](docs/olist-stress-and-recovery.md) continues
from merged `ab8e300`. `routing_stress.build_draft` -> authored references/fixtures ->
`StressDraft` parent/challenge checks -> text-only manifest/private packet -> preparation
inventory. Parent variants preserve the trusted fixture, requested amount and expected
effect; ten authored groups are not a statistical independence claim. Numeric span checks
and the independent SIM table establish conditional facts, not semantic gold. SQL/H10 tests
use canned planner answers to verify state, review, duplicate and controlled resume mechanics.
No model quality, unseen holdout or process-death claim follows. Interview exercise: why
can exact100.01SIM extraction pass while the permitted action is review, and why does a
successful exception/reopen test not establish host-loss RPO/RTO?

The [wider routing/state evaluation chapter](docs/olist-routing-evaluation.md) traces base
`69b6a3f`: `RoutingPopulation` -> text-only `EvalCase` -> owned SQL `RoutingEnvironment` ->
real workflow/observations -> independent `RoutingScorer` -> sealed H10 read-back -> full
scheduled comparison. A policy-neutral state-delta helper preserves the old scorer wrapper
while avoiding fake refund/reship labels for wider routes. Exact state, truth, fine intent,
coarse outcome and required recovery remain distinct; unknown evidence cannot become a pass.
Factories pin variant/schema/rules/scorer/environment and refuse live model routes. Baselines
use zero-call recording and `DenyModels`, not fabricated provider receipts. The accepted
12-case development fixture has arbitrary SIM associations, no fresh holdout and missing
release slices. Parent trial timing is not a client-facing latency SLO. No release claim.

The [explicit Olist routing chapter](docs/olist-routing-v2.md) corrects the prior diagnosis:
legacy `IntentPlan` already supports status/review as well as refund/reship. Against base
`b19e8cb`, opt-in `RoutingGatewayPlanner` -> strict versioned `RoutingPlan` -> existing
`IntentDecision` checkpoint -> scoped `SupportWorkflow.policy_node` adds distinct clarify
and unsupported review reasons. Neither reaches commit; old prompt/schema remain the default.
Numeric reference spans establish exact transcription only, not customer meaning or refund
eligibility. Tests cover legacy wire equality, duplicate JSON/authority/money rejection,
saved-result redelivery and independent SQL business-state equality. No model accuracy is
measured. Interview challenge: why does asking refund status differ from requesting a refund,
and why can an exact100.01SIM extraction be correct while its automatic action is refused?
Rollback limit: v1-only readers reject v2 checkpoint plans. A deployed rollback must retain
a reader compatible with both versions or drain/pin v2 workers; old request compatibility
does not establish old-binary compatibility with new durable data.

The [Olist reference and recovery package](docs/olist-release-research.md) inspects base
`ca8bccf` and adds `olist_support.reference_package`: exact byte pins -> strict case and
metadata parsing -> exact text-only provider projection -> membership/source/family checks -> independent SIM oracle
-> safe aggregate. No runtime policy, provider, SQL effect or secret is accessed. The
12/12 conditional action/amount agreement does not validate intent, amount interpretation,
reason text, declared semantic independence or actual recovery. Tests seed amount errors,
invalid clocks, missing/duplicate metadata, split leakage and mismatched source manifests.
Recovery planning distinguishes same-database commit durability from host-loss RPO/RTO;
current `recovery_exercise.exercise` times restore/readiness, not complete service cutover.
Interview exercise: why can all structural checks pass while release remains blocked?
Trace the structured request supplied to `OracleRequest` and identify the untested text
interpretation boundary. No new provider or deployment scope follows from this package.

The [exposed-case development chapter](docs/remediation-development.md) follows the
344total authorization after failed studyPR118:immutable schedule-bound extension,
actual prompt/route/projection binding and strict short-quotation parsing. This candidate
is development only;neither its preparation nor its eventual result supplies fresh confidence.

The [confidence-target study chapter](docs/confidence-target-study.md) traces the owner-approved
320-total amendment in the existing shared ledger and the separate148family study against
source commitb7f46e3/recorded capture commit4ab3b01. It explains why repetitions cannot replace
independent families, how stale allowance clients fail closed, and why attempted sample size
does not establish successful qualification. The original pilot and release gates remain.

The [prospective semantic cohort chapter](docs/prospective-semantic-cohort.md) traces the
next offline preparation against basee432655: pinned prior exposures, source/context/request
exclusions, balanced publisher references and a24request future schedule. It also exposes
the gap between a24call diagnostic and the declared uncertainty target's296callminimum.
No new provider execution or release acceptance follows from a forecast that fits.

The [citation alignment chapter](docs/citation-alignment.md) describes the offline parser
improvement against base3d72610: whitespace-only unique matches map to exact original spans,
ambiguity/changed characters refuse, and a separate Revenue parser preserves v1capture
failures. This checks citation integrity, not meaning or retrospective model qualification.

The [semantic answerability pilot](docs/semantic-answerability-pilot.md) follows the
2026-10-27preparation against basea714b65: publisher-relative labels stay separate from the
context/question model projection; accept/reject/abstain outputs require consistent literal
quotes. The twelve-family live pilot is explicitly bounded within the shared180allowance;
its preparation is not legal/billing validation or release approval.

The [evaluator qualification chapter](docs/evaluator-qualification.md) follows the next
offline batch against baseb909aa7: frozen reference-relative schedules, complete confusion
and abstention denominators, connected-source leakage checks, class/slice uncertainty,
exclusive network-denied reporting and a reverified CUAD applicability inventory. This
measures a supplied evaluator; it does not activate a judge or replace release approval.

The [offline evidence foundation](docs/evidence-foundation.md) traces the 2026-10-26
`codex/evidence-foundation` implementation against base95691bde: pinned43-field coverage,
diagnostic evidence contracts, shared-provider attempt forecasting and the independently
written Olist SIM predicate table. It does not qualify a model reviewer or change legacy
release gates. Its chapter separates executable behavior, trusted declarations and remaining
semantic/reference work.

Updated: 2026-10-25 (Africa/Lagos). Inspected merged base `21cfea9` (#106), reviewed tree `a5390d0`, and unmerged `codex/release-closure`. The [closure engineering walkthrough](docs/closure-engineering.md) traces the durable shared180attempt allowance, explicitly derived costs, deterministic baseline approval, Olist bound crash companions, CFPB SQL publication/privacy read-back and separate Revenue extraction/SIM applicability and effects. The [earlier evaluator walkthrough](docs/three-release-evaluators.md) covers private study projection and domain metrics. Missing/failed observations stay in fixed scheduled denominators. These are engineering mechanisms, not three completed releases. Independent review, representative coverage, approved limits/protocols and final fresh studies remain pending; the new provider allowance is unused.

F1–F5/O1/H1–H10 are merged and verified. H9 adds [private scorecards and paired case regressions](docs/code-study-scorecards.md). H8 supplies [correlated redacted telemetry](docs/code-study-telemetry.md). H7 adds [seeded boundary faults and independent state invariants](docs/code-study-faults.md). H6 adds exact trial schedules, fresh controlled state, bounded spawned execution, exclusive journals and complete outcome accounting. H5 supplies pinned evaluator-only case populations, grouped splits, explicit versioned scorer composition and per-case manifest provenance. H4 supplies shared call/token/cost reservations, monotonic deadlines, bounded retries/circuits, owned SDK workers and controlled replay. H10 adds [fresh dispatch receipts and independently reviewed release gates](docs/code-study-release.md). The H10 verification described here uses invented/replayed data; historical domain live pilots are documented separately and do not establish final-candidate release quality. Domain recording adapters and reviewed final studies remain subsequent work.

This guide covers the merged application/tool files and the merged R5/R6/S1 and candidate S2/S3/S4 modules described in the linked chapters, associated offline/integration tests, package/config boundaries and related entrypoints. Package markers are grouped. Historical untracked plans, generated distributions, dependency internals, raw data, existing Langfuse server/security configuration and future applications are outside inspection. This is a source-grounded engineering study, not an exhaustive security audit.

H8 and its cancellation/test-bootstrap follow-up are merged/verified; Build Book Entries 20–21 retain their construction/failure history. H9 reporting reuses existing independent assessments and complete schedules. H10 adds candidate-bound recording and release-policy mechanisms. No reviewed domain baseline or H10 live provider result is claimed.

## Reading route

The [local operations/recovery chapter](docs/olist-operations-recovery.md) follows Olist
startup/readiness, private schema-bound binary snapshots and restore into a separate new
owned database. It distinguishes code rollback from overwriting business state and records
the remaining production recovery/deployment gates.

The subsequent [Prior Auth/Supply reporting chapter](docs/prior-auth-supply-release-reports.md)
traces fixed repeated-trial matrices, both recommendation-risk denominators, candidate versus
baseline hidden-world costs, sensitivity and a publication-safe cross-vertical report catalog.
It is preparation for #51/#57/#61, with reviewer responses and final release studies pending.

1. Read the implemented architecture and follow the offline execution.
2. Open the linked code while reading its anatomy; explain each validator and boundary aloud.
3. Follow the independent Olist acquisition path and its source-integrity checks.
4. Study the design tradeoffs, test evidence and reproduced concerns.
5. Practice the interview questions and offline exercises.

[Olist release chapter](docs/code-study-olist-release.md) explains complete-database snapshots, exact expected deltas, response receipts, missing/error denominators and offline release blockers. [Revenue source chapter](docs/code-study-revenue-source.md) explains original CUAD context, published references, private stores and inferred family splits. [BUILD_BOOK.md](BUILD_BOOK.md) explains construction history and documented decisions, particularly Entries 6–36, including preserved C2 Entry 27. [Olist policy chapter](docs/code-study-olist-policy.md) traces the new vertical work. [CFPB chapter](docs/code-study-cfpb.md) traces narrative/target isolation and temporal grouping; [Olist orders chapter](docs/code-study-olist-orders.md) traces exact grains, source pins and conservative visibility; [Release chapter](docs/code-study-release.md) follows H10 source/config pins, private receipts and external approval; [Scorecard chapter](docs/code-study-scorecards.md) follows H9 private aggregation/comparison; [Telemetry chapter](docs/code-study-telemetry.md) follows H8 projection/export health; [Fault chapter](docs/code-study-faults.md) traces seeded hooks, treatment evidence and independent state/ledger checks; [Isolated-trial chapter](docs/code-study-trials.md) explains H6 scheduling, process/state lifetimes, outcome categories and recovery; [Case/scorer chapter](docs/code-study-cases.md) explains H5 membership, byte pins, grouped splits and independent scorer registration; [Execution controls chapter](docs/code-study-controls.md) traces H4 admission, retries/circuits and owned worker cleanup; [Postgres code chapter](docs/code-study-postgres.md) explains persistence/service blocks; [CI code chapter](docs/code-study-ci.md) explains the hosted workflow, audit and contribution/gate helpers; [recording/replay code chapter](docs/code-study-replay.md) traces H3 publication, current-code matching and completion; [gateway code chapter](docs/code-study-gateway.md) traces the real H2 dispatch and per-occurrence evidence; [integration code chapter](docs/code-study-integration.md) traces the H1 SDK/framework/live/export/read-back checks. [Shared contracts](docs/shared-contracts.md) is the API reference. [Delivery plan](docs/project-management.md) defines later work. This guide explains how the current pieces fit together.

[Supply console chapter](docs/code-study-supply-console.md) traces S5 server-derived scopes, exact decisions, atomic projections and recoverable in-app notices (unmerged branch).

[Prior-auth evidence chapter](docs/code-study-prior-auth.md) traces the P1–P3 source/label/model/evidence boundaries merged through #92. The [P4/P5 document-review chapter](docs/code-study-prior-auth-review.md) follows SQL leases, versioned waits, protected sessions and reviewer actions. The [document-pipeline chapter](docs/code-study-prior-auth-pipeline.md) traces opt-in intake, native extraction, atomic handoff, profiling, scorecards and the local synthetic payer; it records the remaining clinical and interoperability limits. The [release-readiness chapter](docs/code-study-prior-auth-release.md) traces independent structured references, exact no-provider request preparation and the durable external HL7 reference-payer adapter.

## 1. What exists and what the architecture means

The [Prior Auth demo runtime chapter](docs/code-study-prior-auth-demo-runtime.md)
traces the new citation candidate, durable SQL attempt control, protected source cards
and scripted launcher. It distinguishes the runnable fake workflow from a newly scoped
live model comparison and the remaining payer/deployment demo work.

The destination is a shared agent/evaluation platform serving Olist support, CFPB triage, revenue integrity, prior authorization and supply-chain disruption. The current executable work is much smaller: installable packages, import checks, original Olist snapshot profiling/verification, a deterministic fake agent/evaluation flow, and checkout/trial-isolated local Postgres persistence. H1 adds development-only Gemini calls and local trace export/read-back. H2 supplies a shared Gemini transport; H4 wraps live attempts with shared reservation and process-bounded execution. H5 loads a fixed private case manifest and binds explicitly registered independent scorer versions before dispatch; H6 schedules all case/trial pairs, prepares fresh controlled state, owns bounded child processes and reconciles missing/error evidence. The state-check acceptance plugins use invented data. A controlled SIM refund backend and persistent Olist LangGraph workflow now exist; [the workflow chapter](docs/code-study-olist-workflow.md) traces their separate business/checkpoint transactions. The [local console](docs/code-study-olist-console.md) adds scoped sessions and durable reviewer approval. Offline Olist state scoring/reporting, original-contract preparation and read-only Revenue reconciliation extend these paths. Revenue separates literal source evidence from constructed billing facts, checks spans before accepting claims and shares only exact resource-scope membership with Olist. These mechanisms do not establish provider quality. Real payment operations, remote deployment and production traffic remain absent at this snapshot.

```mermaid
flowchart LR
    DEV[dev.py example] --> CLI[Offline example CLI]
    DEV --> ID[Git revision + dirty marker]
    CLI --> R[run_case]
    EC[Evaluator-only EvalCase] --> R
    R --> PI[Closed AgentInput + RunContext]
    PI --> A[FakeAgent]
    A --> G[FakeGateway]
    G --> MR[ModelResponse]
    MR --> AR[AgentResult]
    AR --> S[FakeScorer]
    EC --> S
    S --> CR[CaseReport JSON]
    OS[External Olist CSV snapshot] --> SP[Snapshot profiling and verification]
    SP --> AM[Aggregate provenance manifest]
```

The two paths are independent. Olist records do not feed the fake text example. Expected answers and hidden state are available to the runner/scorer, but the runner projects only public input into the agent call. A dictionary typed as an evaluation case would be too easy to forward accidentally; a separate input type makes that mistake fail validation.

Dependency direction is `vertical → agent_harness → Pydantic / Psycopg`. The harness must never import a vertical; verticals must never import each other. [Import contracts][import-contracts] enforce this for static imports. Python protocols describe replaceable agent/gateway/scorer interfaces without choosing a workflow framework. H1 installs LangGraph and Pydantic AI as pinned development dependencies and tests their extension seams. H2 supplies ProviderGateway/GeminiTransport, with optional Google/schema runtime dependencies; framework-specific domain adapters remain planned.

The fake example runtime objects live in one Python process; the H4 controlled live path owns one spawned SDK worker per attempt. FakeGateway retains a list of requests in memory; reports print to stdout. F4 creates generic review/ledger persistence slots; no runtime workflow queue or domain action tool uses them yet. Olist CSVs live in an external local cache, while only aggregate provenance enters Git. Worktrees alone isolate checkouts. F4 adds explicit Compose project/port/volume isolation and restricted trial databases; see [the current code walkthrough](docs/code-study-postgres.md).

Useful vocabulary: a **case** is one evaluation input plus evaluator-only expectations; a **trial** is one attempt at a case; a **run ID** identifies execution; a **business-event ID** identifies the underlying operation across retries/new runs; a **fingerprint** identifies request content; a **reference** names evidence but does not prove that evidence exists; **strict replay** matches captured model calls without a provider transport or fallback; **fresh candidate** would obtain new model output. FakeGateway executes only offline_fake. H2 ProviderGateway accepts fresh_candidate/monitoring for transport calls and refuses fake/replay modes; H3 persists reviewed model fixtures explicitly; neither layer is a fresh quality/release evaluation.

## 2. Walk one case through the actual code

Input: `hello, shared contracts`. Expected output: `HELLO, SHARED CONTRACTS`. Both are invented fixture values; this is not an Olist support decision.

1. [dev.py][dev-main] resolves its own checkout root. `example` discovers actual Git HEAD and porcelain status, marks tracked/untracked changes with `+dirty`, then passes revision/lockfile arguments to [CLI `main`][example-main]. The module parses those required arguments, hashes the lockfile, and calls `example_context`/`example_case`. Direct module calls or explicit revision overrides still depend on caller honesty; the wrapper does not hash a dirty tree.
2. [Context construction][example-context] fixes the test clock at 2026-01-01 UTC, uses a 30-second declared deadline, and records run/case/trial/business-event identities, seed and code/candidate/data/policy/environment versions. A zero-cost fake budget is a declaration; it does not reserve or enforce resources.
3. [Case construction][example-case] puts request text into `AgentInput`, and keeps expected output, autonomy/review decisions, allowed decisions and a private marker in evaluator-only fields. Source kind is `synthetic`.
4. [`run_case`][run-case] serializes/revalidates context and case, checks case/snapshot/policy agreement, rejects fault declarations without explicit H7 composition, and passes only the closed public input (plus declared untrusted-content observations when selected) to the agent. This makes the public view a fresh closed model, rather than sharing the full case object.
5. [`FakeAgent.run`][fake-agent] creates one user message with the public request, explicit fake provider/model/endpoint and `temperature=0`. It does not use public observations in this toy behavior. `FakeGateway.generate` receives the typed request.
6. [The gateway][fake-gateway] rejects other run modes/routes, tools, output schemas and unsupported message/parameter shapes. It appends the validated request, applies Python's `str.upper`, and returns a typed assistant response with one fake call and zero tokens/cost. No model tokenization or provider pricing occurs.
7. The agent revalidates the response and creates `AgentResult`: decision `return_text`, outcome `completed`, uppercase output, usage, and fabricated `model:`/`offline:` references. These references are explicitly example identifiers, not exported traces.
8. The runner revalidates the result and checks run/case/trial identity. It gives a separate result copy to [FakeScorer][fake-scorer], which compares outcome, exact output, allowed decision and presence of required review. It does not inspect committed state.
9. [CaseReport][case-report] binds context/result IDs and scorer/policy versions, requires a nonempty score list, and retains the result/scores. The CLI validates a JSON round trip, prints the report, and exits nonzero unless `fake_case_correct` equals 1. Expected answers and hidden state are not report fields.

With an injected typed fake timeout, the gateway returns a failure instead of output. The agent chooses `stop`/`failed`; usage and failure survive the report; the ordinary success case scores 0. A Python exception from a broken scorer propagates, while an explicitly typed scorer error carries no score. Both behaviors keep errors visible; H6 supplies complete batch accounting and H10 supplies the release mechanism, while fresh domain release acceptance remains pending.

## 3. Code anatomy: public contracts

File: [contracts.py](harness/src/agent_harness/contracts.py). The following source links pin the explained revision.

| Symbol and lines | Design mapped into the code | Consequence if changed incorrectly |
|---|---|---|
| [Aliases][aliases] | `NonEmpty` rejects empty strings; `Count` rejects negative integers; decimal `Money` rejects negative/nonfinite amounts; `Outcome` is a closed vocabulary. | An arbitrary outcome would make report interpretation ambiguous. A nonempty string still allows whitespace-only values: this is shape validation, not identifier/business validation. |
| [Contract][contract] | Every nested model forbids extra fields, freezes attribute assignment, validates strictly/defaults, revalidates instances, and disallows nonfinite numbers. WireContract owns common strict rules; Contract uses literal version 1 and ModelContract literal version 2. JSON mode converts wire types before object keys are sorted. | Removing `extra="forbid"` can silently accept unintended fields. Sorting message lists or stripping text would lose request meaning. Frozen attributes do not freeze nested dictionaries. |
| [Budget and CandidateVersions][budget-versions] | Budget fields express positive call/token caps and nonnegative cost with a currency label. Versions record code, candidate, snapshot, policy and environment identity. | DTO fields alone do not enforce caps, authenticate versions or validate a currency standard. The future gateway/runner must turn them into behavior. |
| [RunContext][run-context] | IDs remain separate; `mode` distinguishes four meanings. Aware timestamps require an offset. An after-validator rejects deadlines at or before the fixed clock. | Using run ID as the sole business-operation key breaks cross-run deduplication. A valid declared deadline still needs an execution-time check. |
| [PublicObservation / AgentInput][public-input] | Public context is restricted to source reference/text, alongside request text. No arbitrary metadata bag exists. | This blocks extra structural label fields, but not an answer embedded in a legitimate text/reference. Domain adapters must construct approved as-of views. |
| [EvidenceReference][evidence-ref] | Evidence has an identifier and a closed kind such as source/state/review/trace/model/score. | A supplied reference is not authorization or evidence lookup. Later scorers must resolve it independently. |
| [Usage][usage] | Token/cost observations may be null. Cost and currency must either both be known or both be unknown. Call count is required. | Turning unknown values into zero would understate costs. Decimal serialization preserves textual precision, but currency/rounding policy belongs to a domain/provider adapter. |
| [Failure][failure] | Stage/code distinguish agent, model, tool and scorer failures; retryability and evidence survive serialization. | `retryable=True` is descriptive; retries still need permission, attempts and budget. Adding retry loops here would mix transport data with execution policy. |
| [AgentResult][agent-result] | Outcome/text/decision are separate from state/review/trace references and usage. Two validators bind review/failure fields to outcomes. | A completion claim remains untrusted until scored against actual evidence; this class validates consistency, not business success. |
| [ToolCall and ModelMessage][model-message] | A call carries ID/name/JSON arguments. Only assistant messages can contain calls. Tool-result messages require corresponding ID/name/content; other roles cannot carry those result identifiers. A message needs content or calls. | The shared shape is checked; H2 GeminiTransport additionally enforces unique IDs, pending-result correspondence and its supported semantics. Ordered ModelPart data preserves opaque signatures and must match public content/tool-call projection. Empty content is allowed where a provider may support it. |
| [ToolSchema and ModelRequest][model-request] | Preserve tools and output schema, endpoint/provider/model/revision, ordered messages, supplied generation parameters and serializer version. The hash covers canonical UTF-8 JSON. | Hashing only prompt text misses model/schema/sampling changes. An identical request can still have different responses: occurrence/trial identity belongs to replay storage. The contract preserves schemas; H2 validates declared local JSON schemas and rejects unsupported transport choices before dispatch. Provider API dialect rejection is still a failure. |
| [ModelResponse][model-response] | Exactly one of output/failure is required; output must be assistant-shaped; a response failure must be at model stage. Provider/model/request/revision and finish reason remain explicit. | These validators do not check that returned provider/model matches the original request; the integration boundary must do that. |
| [ModelGateway and Agent protocols][protocols] | Define typed replaceable interfaces; no harness-to-domain import or framework inheritance is needed. | A type checker checks signatures, not behavioral compliance. The runner and adapters still need runtime validation and tests. |

### Read the two unusual boolean expressions

In `AgentResult.consistent_outcome`, `(outcome == "review_required") != (review_ref is not None)` detects disagreement. Both true is valid review; both false is valid non-review; either mismatch is rejected. The failure condition uses the same truth table. This current contract also forbids attaching a review reference to a completed result, which may need a versioned extension when approved/resumed reviews exist.

In `ModelResponse.output_or_failure`, `(output is None) == (failure is None)` detects both absent or both present. Those are invalid; exactly one present is valid. Writing these conditions as simpler-looking `or` expressions can accidentally accept two contradictory paths.

### Shape, semantics and authorization are different

A Pydantic model can validate that `tenant_id` is a string. It cannot prove the caller belongs to that tenant. A reference can have the right type while naming another user's state. The local console adds an account/session authorization boundary and exact-action approval; the shared contracts alone do not enforce tenant isolation or consent.

## 4. Code anatomy: evaluator-only objects and runner

File: [evaluation.py](harness/src/agent_harness/evaluation.py).

| Symbol and lines | What to understand | Evidence / limit |
|---|---|---|
| [ExpectedResult / FaultScenario][expected-fault] | Expectations describe allowed behavior and expected state changes. Fault definitions name target/timing/recoverability/invariants before execution. | They are data contracts, not a reviewed gold dataset or an injection engine. Cross-field business consistency still belongs to case preparation. |
| [EvalCase and agent_input][eval-case] | Public input, source/snapshot/policy/scorer provenance, hidden state, risk/slices/faults are separate fields. `agent_input()` reconstructs only the public model. | Structural leakage tests mutate private labels and capture agent/gateway arguments. The case remains in the same process, so this is not isolation from malicious Python code. |
| [ScoreResult][score-result] | One finite number or one category is required unless a typed scorer failure exists. Failures cannot coexist with values/categories and must be scorer-stage. Eligibility remains explicit for later denominators. | Numeric range is not fixed at 0–1 because latency/cost use other units. Units and whether a score means pass belong to the metric definition. Evidence can currently be empty. |
| [CaseReport][case-report] | Requires scores and checks result IDs, scorer versions and policy version against context. It deliberately excludes expected/hidden case fields. | It cannot prove source versions, code revisions or references are authentic, and is not a complete release manifest. |
| [Scorer protocol][scorer-interface] | The scorer can inspect the entire case and the agent's result; the agent cannot receive the case through this interface. | Implementations must independently inspect actual state when business writes are introduced. |
| [run_case][run-case] | Revalidate inputs → reject identity/snapshot/policy mismatch → require an explicit session for fault declarations → dispatch closed public input → revalidate/check result IDs → copy result for scorer → revalidate scores → report. | Exceptions propagate and empty scores fail. H6 supplies batch/process accounting around this function; H7 adds explicit hook evidence. The plain fake path still does not enforce budgets or use persistent domain state. |

Copying/revalidation costs CPU and JSON conversions but makes the boundary explicit and prevents an ordinary mutable model copy from bypassing validators. The scorer gets a distinct result, so normal scoring code cannot mutate the retained result. This is a maintainability/control measure; trusted code can still misuse internals or shared memory.

## 5. Code anatomy: fake implementations and entrypoint

File: [offline_example.py](harness/src/agent_harness/offline_example.py).

| Symbol and lines | Why the implementation is this small | Important details |
|---|---|---|
| [FakeGateway.__init__/generate][fake-gateway] | A deterministic dependency double permits testing without services/keys, and rejects unsupported modes instead of impersonating fresh/replay behavior. | Request history is in memory. Failure injection is an explicit constructor argument, not the scheduled FaultScenario engine. `str.upper` is Unicode behavior; this is not a general text model. |
| [FakeAgent.run][fake-agent] | Demonstrates the public interface, request construction, response revalidation and typed failure conversion. | It ignores observations, forwards only request text, checks response shape but not route identity, and fabricates evidence references. |
| [FakeScorer.score][fake-scorer] | A transparent exact check catches changed expected output and obvious incorrect decisions without an LLM judge. | It ignores expected state changes, hidden state and autonomy eligibility; it sets score eligibility true for this wiring case. Do not reuse it as a business-action scorer. |
| [example_case][example-case] | Explicitly invented input, expected output, private marker, policy/scorer/source versions and slices let tests demonstrate separation. | These labels are authored test expectations, not independently reviewed industry ground truth. |
| [example_context][example-context] | A fixed clock and identities make the wiring repeatable; code revision and lock hash are caller-supplied actual/proposed evidence. | IDs are static for one example. Multiple real trials need unique run/trial identities plus a stable business-event identity. |
| [main][example-main] | CLI parses evidence inputs, hashes the lock, runs one case, checks the report's wire representation, prints it and checks its score. | It does not write a database or upload telemetry. Missing arguments/files and validation errors are normal failures; output can contain legitimate result text, so a future real-data exporter needs a separate privacy policy. |

### F3: portable commands down to the failure paths

File: [dev.py][dev-main], tested by [test_dev_commands.py][dev-tests]. The bootstrap imports only standard-library modules. H10 release commands delegate argument validation to the locked installed release module.

| Symbol / block | Execution and reason | Evidence / limit |
|---|---|---|
| [ROOT, CHECKS, RELEASE_COMMANDS, SERVICE_COMMANDS][dev-constants] | Resolve the runner's directory, define check order once, and name release/service commands. | Changing caller directory does not change the project. Release arguments go unchanged to the locked module; invalid or missing inputs fail there. |
| [uv_command][dev-map] | Construct argument arrays for locked setup/tools, package builds and explicit integration/trace commands. `check` reuses the same map as individual commands. | All-members installation matters for a virtual root; no shell quoting or duplicate CI map. |
| [execute][dev-execute] | Run a child with `cwd=ROOT` and no shell, return its exact exit status, convert process-start failure to a visible nonzero result. | A real child test uses a directory/argument with spaces and exits 7. This is local tooling, not a sandbox for hostile programs. |
| [source_revision][dev-revision] | Read HEAD and tracked/untracked status; any dirty source adds `+dirty`. Failed/missing Git discovery requires an explicit identifier. | Dirty is a provenance flag, not a saved content snapshot. Ignored source modifications and concurrent mutation remain outside this simple check. |
| [main][dev-main] | Route release commands to their locked module; otherwise parse command/options → reject wrong commands → locate uv → dispatch locked service commands with absolute root or run example/replay/check steps → return first failure. Trial-only and destroy-only options are validated before dispatch; db-check explicitly overrides offline database-test exclusion. | The type-check failure test returns 13 and proves imports/tests are skipped afterward. H1 maps offline/live/trace probes separately; only provider-free probe tests and pinned H3 replay run in ordinary CI. Setup may download packages; the fake example has no provider call. |

Mypy uses root configuration with strict checking for dev.py, ci_checks.py and the harness. Dataset scripts and untyped test helpers are covered by lint/behavioral tests, not declared fully type-checked. Formatting is check-only; `check` does not modify source. F5 supplies actual CI orchestration and additional platform checks; exact hosted evidence is recorded in [the CI runbook](docs/ci.md). [Development commands](docs/development-commands.md) specifies the shared command path.

## 6. Olist source path: acquisition is not evaluation

File: [snapshot.py](projects/olist-support/scripts/snapshot.py). The top [script declaration and schema inventory][snapshot-schema] pins `kagglehub==1.0.2` and the explicit version-7 handle, defines the checkout boundary, and preserves ordered original column names, including source misspellings. Source currency/timezone remain unverified; country alone is not evidence of units.

| Function and lines | How it works | Why / failure boundary |
|---|---|---|
| [outside_repository][outside-repo] | Expand/resolve the path, then reject anything under the script's checkout root, including resolved symlinks pointing inside it. | Prevents this tool reading raw snapshots stored in the checkout; it is not an OS sandbox or a universal Git secret/data guard. |
| [profile_file][profile-file] | Hash original bytes, initialize per-column empty counts, parse UTF-8-with-optional-BOM CSV strictly, require ordered headers, reject short/extra-width rows, count records/empty strings and validate purchase timestamps. Return filename/hash/size/schema/aggregates and optional naive timestamp range. | CSV quoting/newlines mean parsed records must be counted rather than newline bytes. Empty string is the chosen missingness definition; string `NULL` or whitespace is not automatically missing. Hashing and parsing use separate file opens: see the reproduced race below. |
| [profile_snapshot][profile-snapshot] | Require exactly the known lowercase `.csv` names at the snapshot root, validate every source file's location, then profile in sorted filename order. | Stable order makes manifest equality meaningful. It is not a recursive directory integrity check; non-CSV artifacts/subdirectories are outside the checked inventory. |
| [verify_snapshot][verify-snapshot] | Require the pinned handle/version; reprofile and compare the full file records with `manifest["files"]`; mismatches raise and never replace the baseline. | The baseline must itself be trusted/reviewed. This checks the known snapshot, not a signature from its publisher or all top-level manifest metadata. |
| [main][snapshot-main] | `acquire` imports/downloads through the pinned library; profile/verify require local `--source`. Existing acquisition manifests are verified. A new profile refuses an existing output. New manifests record publisher/license/use notes, versions, aggregates and unresolved units. Print only aggregate counts plus a local source path. | `profile` does not independently authenticate arbitrary local bytes as publisher version 7. Publisher provenance comes from the acquisition workflow/review, not the metadata label alone. Existence checks before writing are not atomic. |

The known publication includes nine files and 99,441 orders, with 1,551,698 total records across tables. Summing table rows does not produce unique orders. Checksums and aggregate notes are in [the manifest](docs/data/olist-v7-manifest.json); handling/use boundaries are in [the source notes](docs/data/olist-source.md). No source records were needed for this guide's reproductions.

## 7. Packaging and architectural enforcement

| File / group | Role and non-obvious detail |
|---|---|
| [Root pyproject][root-config] | Virtual root (`package=false`), workspace members `harness` and `projects/*`, workspace dependency source, pytest paths, Ruff rules, locked dev requirements (including mypy 2.4.0), and strict type targets for dev.py, ci_checks.py, the harness and installable vertical source packages. Use `--all-packages`; root-only sync does not install every member. Allowed Python range is 3.12–3.13; actual verification is Windows/3.13.4. |
| [Harness metadata][harness-config] and five vertical `pyproject.toml` files | Six separately installable distributions share one uv lock. The harness pins Pydantic 2.14.1 and Psycopg binary 3.3.6; each vertical base depends only on the harness; Olist has an explicit optional workflow extra for LangGraph/Postgres checkpoint dependencies. Each build backend is `uv_build==0.11.1`. Distribution names differ from import names, for example `production-agent-olist-support` → `olist_support`. |
| [Import Linter configuration][import-contracts] | Forbid harness → domain imports and enforce pairwise domain independence. Static relative/indirect violations are tested. Reflective imports are not policed; this is architectural enforcement, not a malware sandbox. |
| [Ignore rules][ignore-rules] / [.env.example](.env.example) | Exclude credentials, raw data and generated runtime artifacts; allow aggregate `docs/data` documentation. Examples contain empty reserved names. Git ignore rules do not stop force-adds, previously tracked secrets or arbitrary external uploads. |
| `uv.lock`, `.python-version`, package `__init__.py` files | Lock dependency resolution, identify the exercised interpreter, and establish importable package markers. The five domain markers contain no business implementation. Lockfiles support reproducibility, not automatic dependency-vulnerability clearance. |
| README / CONTRIBUTING / project docs | Define supported commands, delivery boundaries and workflow. They are not executable checks; compare their claims with source and actual results. F3 supplies the portable dev.py wrapper; F5 supplies the hosted workflow and CI helper. Strict mypy 2.4.0 is now in the shared lock and checks the runner, CI helper, harness and installable vertical sources. |

## 8. Tradeoffs to explain in an interview

| Decision | Documented reason / inferred cost | Alternative and revisit trigger |
|---|---|---|
| Six members in one uv workspace | Build Book Entry 6 documents separate installation with one dependency baseline. Shared root files still require one integrator; independent deployment can eventually need stronger separation. | One distribution is simpler but installs all domains; separate repositories/environments reduce shared coupling but increase integration/version coordination. Revisit after deployment needs diverge. |
| Pydantic contracts over plain dataclasses | Entry 8 documents avoiding handwritten nested validation/JSON handling. Cost: a runtime dependency and repeated serialization at boundaries. | Dataclasses with an explicit codec can work if validation ownership is clear. Do not claim the present choice was benchmarked faster. |
| Closed public input versus one case dictionary | Entry 8 documents preventing structural expected-label leakage. Cost: domain adapters must project public facts; a text view does not preserve every original structured type. | A broad dictionary is flexible but easier to leak labels through. A reviewed typed structured observation could be a versioned extension. |
| Exact request fingerprint | Accepted design requires model/schema/parameter changes to change identity. Cost: semantically similar prompts are distinct, and fingerprints alone cannot model repeated sampled calls. | Fuzzy matching would be convenient but weakens replay evidence. H3 adds scoped occurrence storage and completion instead of weakening request identity. |
| Fake exact scorer first | Makes contract mechanics transparent/offline. Cost: no real model quality, committed-state verification or review-burden measurement. | Domain state scorers and reviewed cases are necessary for releases; a judge requires separate calibration and cannot compensate for a wrong state change. |
| Standard-library portable runner | Entry 10 records one bootstrap/check map and locked mypy instead of shell-specific scripts. Cost: tool/interpreter prerequisites remain and the wrapper must propagate failure/provenance honestly. | Separate Bash/PowerShell/Make recipes duplicate behavior; actual CI should call the runner after installing prerequisites. |
| Version-pinned external Olist snapshot | Entry 7 documents publisher/version ambiguity and keeping raw content outside Git. Cost: local acquisition and an explicit integrity baseline must be maintained. | A mirror/unversioned latest download is easier but weakens provenance. A signed/immutable artifact store would strengthen trust if warranted. |
| Require explicit execution composition | Source rejects unsupported fake modes and faults without an H7 session/plan. | H7 enables only declared supported boundary hooks; silently accepting an uninstrumented scenario would produce misleading evidence. |

## 9. Findings, weaknesses and boundaries

These observations are scoped to the inspected code. There is no assessed remote service attack surface and no claim of an exhaustive vulnerability scan.

### R1 — Verified correctness bug: snapshot hash/parse race

Location: [profile_file][profile-file] hashes through one file handle, closes it, then opens the path again for CSV parsing; size is inspected afterward. [verify_snapshot][verify-snapshot] compares those mixed-time observations with the trusted manifest.

Trigger: an independent writer changes same-width CSV values after hashing and before parsing, without changing schema, row count, empty counts or purchase bounds. Verification can return successfully while the final bytes have a different hash from the manifest. An isolated invented nine-file fixture reproduced this; the full 43-test suite still passed because existing integrity tests change bytes before verification starts.

Impact: the tool's successful verification is weaker than an immutable snapshot guarantee under concurrent mutation. If a local attacker can write the source directory while a trusted process verifies it, they may exploit this race to bypass the integrity check. That access/precondition is essential; no remote exploit was demonstrated.

Mitigation direction: stage verified bytes into a private immutable snapshot and parse the same captured bytes. A single descriptor narrows path substitution but does not stop another process rewriting the inode. Metadata checks/double hashes can detect common races but are not a complete immutability proof. Add a controlled concurrent-mutation regression test before changing the integrity claim. This documentation task leaves runtime code unchanged.

### R2 — Verified missing check, potential integration bug: response route identity

Location: [FakeAgent.run][fake-agent] revalidates `ModelResponse` shape but does not compare returned provider/model/revision with its request. A supplied gateway returning `other-provider`/`other-model` and the expected text produced score 1 in an isolated probe.

The bundled FakeGateway always returns its fixed fake route, so this is not a wrong-provider incident or an exploitable live gateway. It remains a concern if the fake-agent example is reused without a guarded integration boundary. H2 ProviderGateway now revalidates responses and checks provider/requested-model plus any explicit revision, failing on disagreement. It permits no fallback route. The fake-agent gap itself remains unresolved; matching an alias still does not prove immutable provider weights.

### R3 — Verified design limitation: fake scoring ignores state expectations

Location: [FakeScorer.score][fake-scorer]. Setting `expected_state_changes={"ledger_count": 1}` on the invented case still yielded score 1 with no state-change references. This is deliberately a text/wiring scorer, not a state scorer; the probe demonstrates why its result cannot support a refund/ledger success claim. Domain scorers must inspect committed state and independently verify review/evidence records.

### Additional concerns, explicitly classified

| Status | Trigger/location | Control / next step |
|---|---|---|
| Design limitation: structural label separation only | [PublicInput][public-input] permits legitimate text and references; answers can be embedded inside them. Same-process code can reach shared memory. | Closed fields/projection stop ordinary structural leakage. Review as-of adapters/content; use stronger isolation only if the threat model includes untrusted code. No prompt-injection resistance is demonstrated by uppercase text. |
| Design limitation: frozen is shallow | [Contract][contract] freezes attributes but JSON arguments/parameters/hidden state remain mutable dictionaries. | Runner/fake adapters copy and revalidate at boundaries. Future concurrent recording code should capture immutable request bytes before dispatch. |
| Potential bug: manifest creation race | [snapshot main][snapshot-main] checks `exists()` then uses ordinary `write_text`. Two writers choosing one new path could race/overwrite. Not reproduced here. | An existing baseline is normally rejected/verified. Use exclusive creation or atomic no-replace publication if concurrent acquisition is supported. |
| Conditional data-trust weakness | [verify_snapshot][verify-snapshot] trusts the checked-in baseline; `profile` can label arbitrary local files with the fixed handle. | Publisher/library acquisition plus reviewed checksums establish provenance. Add signed manifests/explicit source provenance if the trust model requires more. A SHA-256 string alone does not authenticate a publisher. |
| Deliberate implementation gap | Budget/deadline IDs in [RunContext][run-context] remain declarations on the fake example and bare H2 gateway. H4 enforces them only through BoundedGateway sharing one controller. | Do not expose this runner as a cost-bounded/tenant-authorized service. H4 supplies in-process reservation/execution controls; F4 supplies local trial-database isolation, not tenant authorization or cost enforcement. |
| Contract evolution question | [AgentResult][agent-result] prohibits a review reference on completed results. | Decide how durable approved/resumed workflows retain review history before adding them; introduce a compatible/versioned contract rather than bypass validation. |
| Not assessed | Dependency advisories, production auth/storage/networking, real model redaction and operational concurrency. | No clean bill of health is implied. Evaluate the real surfaces and exact deployed versions when introduced. |

### Reproduce the central race offline

Use the synthetic snapshot helper in [test_olist_snapshot.py][snapshot-tests]; do not modify the original Olist cache. Profile a baseline first. Then wrap `hashlib.file_digest` so its original call finishes, but before returning, replace `b"invented"` with same-length `b"changedx"` only in the temporary customers CSV. Call `verify_snapshot` and compare a new independent `sha256(path.read_bytes())` with the baseline hash. The observed result was: verification returned, hashes differed. Restore the function in `finally` and delete only the owned temporary directory. This controlled scheduling hook simulates the concurrent writer; it does not prove exploit reliability in deployment.

## 10. Tests, evidence and their limits

Original guide evidence: 43 tests and three separate invented-data probes on the unchanged F2 runtime. Those probes were not permanent tests or fixes; their findings remain unresolved. Prior F3 verification on Windows/Python 3.13.4/uv 0.11.1: `python dev.py check` passed all **55 tests**, strict types (five source files), Ruff lint/format, both import contracts and lock check. The wrapper example/build also passed. A fresh local clone in a directory containing spaces passed setup/check/example/build from a different caller directory, including a clean revision equal to 71e4abd; no Linux or actual CI pass is implied.

| Test file and source | Behavior demonstrated | Limit to explain |
|---|---|---|
| [test_dev_commands.py][dev-tests] | Three planned eval modes fail without uv/dependencies; missing tools fail; aggregate types failure returns 13 and skips later checks; a real child/path/argument with spaces returns 7; clean/dirty revision discovery and invalid options are checked (12 tests). | Fresh installation/example/build are additionally exercised manually; Hosted OS/interpreter evidence is maintained in the F5 CI runbook. |
| [test_workspace.py][workspace-tests] | Six parametrized imports resolve to the expected source; declared dependencies match intended direction (7 tests). | Does not prove every supported OS/interpreter or supply-chain security. |
| [test_import_boundaries.py][boundary-tests] | Isolated source copies, tmp PYTHONPATH and the actual CLI wrapper prove one allowed import and four rejected direct/indirect/cross-domain cases (5 tests). | Reflective imports are outside the check. The subprocess wrapper matters: an inert command can falsely pass negative cases. |
| [test_olist_snapshot.py][snapshot-tests] | Invented CSVs test repeatable profiling, changed bytes/version, missing files/schema, malformed rows and checkout-location rejection (4 tests). | No concurrent mutation test yet; no domain joins, policy labels or authenticity proof from test fixtures. |
| [test_shared_contracts.py][shared-tests-a] | Socket-blocked run; changed private labels are absent from captured agent/gateway inputs; extra root/observation fields fail; review/evidence/decimal/unknown usage and failures survive round trips. | Demonstrates the runner's structured boundary, not adversarial content/process isolation or durable review. |
| [test_shared_contracts.py][shared-tests-b] | Complete tool/message wire shapes, canonical key-order equivalence, request-change fingerprints and invalid context rejection. | Request content identity is not a recording store or provider schema validation. |
| [test_shared_contracts.py][shared-tests-c] | Invalid result/score/usage/model shapes, wrong IDs before scoring, scorer exception/empty list failure and unsupported fake modes/faults without composition. F2 parametrization totals 27 tests. | The test name mentioning empty evidence actually checks an empty score list; nonempty evidence references are not mandatory today. |

Shared commands (PowerShell and future CI):

```powershell
python dev.py setup
python dev.py check
python dev.py example
python dev.py build
```

Use a clean committed checkout for the final revision claim. A dirty checkout is marked automatically by the wrapper; an explicit source-export identifier remains caller-supplied. The example's zero cost and score 1 do not establish model quality, real-world safety, production latency or recovered business value. A passing suite can coexist with the reproduced race and deliberately limited scorer.

Current F4 evidence on Windows/Python 3.13.4/uv 0.11.1: offline check passed **64 tests**, strict mypy (seven source files), Ruff, both import contracts and lock check. The separate required database suite passed **11 tests**, without skips, against two temporary Linux Postgres 17.11 services. Actual port/system-ID/volume separation, denied cross-trial access, restart persistence, exact reset and rollback/refusal paths are described in [the Postgres chapter](docs/code-study-postgres.md). CLI db-up/status and invented trial-create/reset/drop passed. This is local database foundation evidence, not model quality, production tenancy, CI or workflow-adapter evidence.

Current F5 local evidence: 77 offline tests, eight strictly typed source files, Ruff/import/lock checks, six builds and hashed dependency audit passed. Hosted forbidden-import run [38640533520](https://github.com/Protagonist01/my-production-agentic-systems/actions/runs/38640533520) proved architecture failure in all four quality cells and CI gate; Postgres, both audits, Gitleaks and PR evidence passed. [Clean hosted run 38641578564](https://github.com/Protagonist01/my-production-agentic-systems/actions/runs/38641578564), head 9cbc8ad, passed all ten jobs, including 77 offline tests and 11 database checks. Latest-head evidence is maintained in [the CI evidence record](docs/ci.md) and PR #70. Thirteen new tests exercise PR structure, gate failures/skips, audit export failure and workflow trust/interpreter boundaries.

## 11. Change the code safely

To add a field: determine whether it is public runtime information or evaluator-only data. Update the correct model and round-trip/extra-field tests, decide schema compatibility, and check callers. A field added to `EvalCase` must not appear in `AgentInput` automatically. Revalidate JSON at dispatch and update this guide/API reference.

To implement a provider: retain explicit request parameters/message order/tool schemas, validate route/response identity, and reserve/enforce budgets before dispatch. Test typed error/unknown usage paths. Do not give a live adapter the fake mode label or claim request fingerprints alone implement replay. H1/H2/H3/H4 define those responsibilities.

O2/O3 preserve unknown source currency/timezone and distinguish constructed SIM facts from historical records. O4/O5 enforce scoped operations and atomic action/ledger state; stable business-event keys deduplicate across run IDs. O6/O7 bind approval to the exact payload/record version and authenticate the local queue. See the workflow/console chapters for executable boundaries. O8 still needs independently reviewed domain scoring and fresh release evidence.

## 12. Interview preparation

### An honest project pitch

“I'm building a Python monorepo for a shared agent/evaluation harness and five industry applications. The implemented foundation separates installable packages and enforces static import boundaries. I acquired a pinned original Olist snapshot outside Git and recorded aggregate integrity/provenance. The current F2 implementation defines validated runtime/model/evaluator contracts and runs an invented case offline. Expected labels stay outside the agent call. F4 separately provides tested checkout/trial Postgres isolation, known-baseline reset and persistence slots; the fake runner remains in-process. H2 adds bounded provider transport and separate call occurrences; state-based scoring and the usable Olist workflow remain subsequent work. I can explain the working boundaries and reproduced limitations without treating a fake score as production evidence.”

Adjust personal contribution wording to what you actually implemented/reviewed; shared assistant work is not evidence of unaided authorship.

| Question | Strong answer grounded in code | Follow-up / claim to avoid |
|---|---|---|
| How do Windows and CI checks stay identical? | Trace dev.py through one argument map, locked dependencies, fixed root and fail-fast statuses. Planned eval commands fail before tool setup. | What happens if types fails? Explain skipped later checks; distinguish hosted run evidence from local checks and fake scoring. |
| Why one monorepo with six packages? | Explain shared lock/contracts, independent installation, static forbidden imports and root ownership; cite Entry 6 and [configuration][root-config]. | How would independent releases change it? Do not claim separate packages isolate runtime resources. |
| How are labels kept away from the agent? | Trace `EvalCase.agent_input` and the restricted protocol; describe captured-input/changed-label tests and free-text/same-process limits. | What if a label appears in an observation's text? Do not call it a security sandbox. |
| How do trial databases stay isolated? | Trace the checkout project/volume/port and database-specific restricted login; PUBLIC CONNECT is revoked and cross-trial connections were denied. | Why is admin/host access trusted? Contrast tested disposable reset with production recovery. |
| What does Pydantic actually prove? | Shapes/constraints/cross-field consistency at constructors and explicit JSON boundaries, not tenant authorization, source truth or business success. | Explain shallow frozen dictionaries and bypass APIs. Avoid “typed means secure.” |
| Explain the review/failure expressions. | Use the boolean agreement truth table in `AgentResult`, then the exclusive-output condition in `ModelResponse`. | How would approved reviews be retained on completion? Do not bypass validators to make a new workflow fit. |
| Why hash the entire model request? | Describe canonical JSON, preserved text/list ordering and provider/model/schema/parameter inputs. | Same request twice can produce different responses; explain trial/occurrence storage. Distinguish H3 model replay from full domain-state replay or fresh quality. |
| Why not use a judge for this example? | Exact fake output has a deterministic oracle; adding a judge would hide simple wiring errors and introduce uncertainty/cost. | What requires independent state scoring or calibrated judging later? Do not claim exact text is the right domain success metric. |
| What happens when a scorer fails? | Exceptions propagate; typed errors cannot carry values; empty score lists fail. Explain future accounting of incomplete batches. | What must a release gate do with partial results? Do not drop failed cases from denominators. |
| How do you establish real-source provenance? | Explain pinned publisher handle/library, external raw files, ordered schemas/checksums/aggregates, baseline review and unresolved units. | Distinguish table records from unique orders; checksums from signatures. Avoid claiming source support decisions exist. |
| Describe a bug the tests missed. | Explain hash/parse separate reads, controlled same-width mutation, unchanged aggregates, passing verification and the required immutable-byte strategy. | Is it remotely exploitable? State the local writable-source precondition and unassessed deployment context. |
| What would break at scale? | Repeated JSON copies, in-memory request history, synchronous one-case execution and missing reservations and runtime persistence adapters become design pressures. F4 supplies tested reset/persistence infrastructure, with per-trial setup cost still unbenchmarked. | Propose measurements/queueing/isolation; do not invent a bottleneck benchmark or deployed traffic. |

### Practice exercises

1. Sketch the flow without looking. Place `ExpectedResult` and `hidden_state` on the evaluator side and show where result IDs are checked. Compare with [run_case][run-case].
2. Change only dictionary key order in generation parameters; predict the same fingerprint. Change prompt whitespace or message order; predict a different fingerprint. Use the existing request test helper and do not contact a provider.
3. Make the deadline equal the fixed clock; predict a validation error before execution. Then explain why a valid deadline still does not enforce a timeout.
4. Change the expected uppercase answer; predict unchanged agent output but score 0. Then set an unmet state expectation; predict the fake scorer still returns 1, and explain why.
5. Return another provider/model through an invented gateway; trace why shape validation accepts it and where a route-agreement check belongs.
6. Run `python dev.py eval-replay` after setup. Predict six consumed calls, two recorded timeouts and no provider requests. Change current FakeAgent prompt text in a disposable copy and require a mismatch. Explain why this wiring result is not independent domain quality.
7. Reproduce the source race with temporary invented CSVs. Propose a test and a source-capture strategy before editing runtime code.

## 13. Keep this guide current

For meaningful code changes, refresh affected architecture, execution steps, block links, tradeoffs, findings, tests and interview answers. Record a new inspected revision and use immutable permalinks. Retain unresolved findings until their fixes are verified; move resolved findings into a brief explanation of the fix/evidence. Append historical reasoning to the Build Book rather than rewriting it here.

The reusable personal skill is `$code-study-guide`; its default output is this file and it contains an adaptable outline. Other contributors can follow this guide's maintenance requirements without installing the skill. The pending questions are the source-capture race, real response provenance, durable review contract shape, framework-specific adapters, full domain-state replay/budget enforcement and independently reviewed domain scoring/data views. H1 verifies the small compatibility probes described in its integration chapter.

[aliases]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4b33c3c0ce242a4f4553840c6ffb79d97338e095/harness/src/agent_harness/contracts.py#L14-L25
[contract]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4b33c3c0ce242a4f4553840c6ffb79d97338e095/harness/src/agent_harness/contracts.py#L28-L56
[budget-versions]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4b33c3c0ce242a4f4553840c6ffb79d97338e095/harness/src/agent_harness/contracts.py#L59-L71
[run-context]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4b33c3c0ce242a4f4553840c6ffb79d97338e095/harness/src/agent_harness/contracts.py#L74-L92
[public-input]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4b33c3c0ce242a4f4553840c6ffb79d97338e095/harness/src/agent_harness/contracts.py#L95-L104
[evidence-ref]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4b33c3c0ce242a4f4553840c6ffb79d97338e095/harness/src/agent_harness/contracts.py#L107-L109
[usage]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4b33c3c0ce242a4f4553840c6ffb79d97338e095/harness/src/agent_harness/contracts.py#L112-L123
[failure]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4b33c3c0ce242a4f4553840c6ffb79d97338e095/harness/src/agent_harness/contracts.py#L126-L131
[agent-result]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4b33c3c0ce242a4f4553840c6ffb79d97338e095/harness/src/agent_harness/contracts.py#L134-L154
[model-message]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4b33c3c0ce242a4f4553840c6ffb79d97338e095/harness/src/agent_harness/contracts.py#L157-L216
[model-request]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4b33c3c0ce242a4f4553840c6ffb79d97338e095/harness/src/agent_harness/contracts.py#L219-L239
[model-response]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4b33c3c0ce242a4f4553840c6ffb79d97338e095/harness/src/agent_harness/contracts.py#L242-L261
[protocols]: https://github.com/Protagonist01/my-production-agentic-systems/blob/4b33c3c0ce242a4f4553840c6ffb79d97338e095/harness/src/agent_harness/contracts.py#L264-L274
[expected-fault]: https://github.com/Protagonist01/my-production-agentic-systems/blob/2982797d6009e2686508fe56fa018a222982381e/harness/src/agent_harness/evaluation.py#L26-L43
[eval-case]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/harness/src/agent_harness/evaluation.py#L41-L57
[score-result]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/harness/src/agent_harness/evaluation.py#L60-L81
[case-report]: https://github.com/Protagonist01/my-production-agentic-systems/blob/08ba28e28e9ac01a946648cdc3411ae65451833b/harness/src/agent_harness/evaluation.py#L91-L113
[scorer-interface]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/harness/src/agent_harness/evaluation.py#L105-L106
[run-case]: https://github.com/Protagonist01/my-production-agentic-systems/blob/08ba28e28e9ac01a946648cdc3411ae65451833b/harness/src/agent_harness/evaluation.py#L120-L153
[fake-gateway]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/harness/src/agent_harness/offline_example.py#L32-L75
[fake-agent]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/harness/src/agent_harness/offline_example.py#L78-L104
[fake-scorer]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/harness/src/agent_harness/offline_example.py#L107-L125
[example-case]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/harness/src/agent_harness/offline_example.py#L128-L148
[example-context]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/harness/src/agent_harness/offline_example.py#L151-L174
[example-main]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/harness/src/agent_harness/offline_example.py#L177-L202
[snapshot-schema]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/projects/olist-support/scripts/snapshot.py#L1-L87
[outside-repo]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/projects/olist-support/scripts/snapshot.py#L90-L94
[profile-file]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/projects/olist-support/scripts/snapshot.py#L97-L128
[profile-snapshot]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/projects/olist-support/scripts/snapshot.py#L131-L141
[verify-snapshot]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/projects/olist-support/scripts/snapshot.py#L144-L152
[snapshot-main]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/projects/olist-support/scripts/snapshot.py#L155-L209
[root-config]: https://github.com/Protagonist01/my-production-agentic-systems/blob/6ebcc1469ffac6df36795a643a9e8f921142acbb/pyproject.toml#L1-L51
[harness-config]: https://github.com/Protagonist01/my-production-agentic-systems/blob/08ba28e28e9ac01a946648cdc3411ae65451833b/harness/pyproject.toml#L1-L17
[import-contracts]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/.importlinter#L1-L30
[ignore-rules]: https://github.com/Protagonist01/my-production-agentic-systems/blob/65dcefb3ea38707f288c6b3bd3a62d823c0e8ef8/.gitignore#L1-L47
[workspace-tests]: https://github.com/Protagonist01/my-production-agentic-systems/blob/65dcefb3ea38707f288c6b3bd3a62d823c0e8ef8/tests/test_workspace.py#L20-L34
[boundary-tests]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/tests/test_import_boundaries.py#L13-L74
[snapshot-tests]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/tests/test_olist_snapshot.py#L15-L68
[shared-tests-a]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/tests/test_shared_contracts.py#L37-L140
[shared-tests-b]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/tests/test_shared_contracts.py#L143-L234
[shared-tests-c]: https://github.com/Protagonist01/my-production-agentic-systems/blob/0e85f9a662651a2e6cd3694b5869a7c533c7646f/tests/test_shared_contracts.py#L237-L331

[dev-constants]: https://github.com/Protagonist01/my-production-agentic-systems/blob/6b20fb959e5f54a71495aeac97f5c6b9b54ca182/dev.py#L10-L21
[dev-map]: https://github.com/Protagonist01/my-production-agentic-systems/blob/fbf0d80a4d450ab9de27b325108613b9fdc497c5/dev.py#L27-L78
[dev-execute]: https://github.com/Protagonist01/my-production-agentic-systems/blob/fbf0d80a4d450ab9de27b325108613b9fdc497c5/dev.py#L81-L87
[dev-revision]: https://github.com/Protagonist01/my-production-agentic-systems/blob/fbf0d80a4d450ab9de27b325108613b9fdc497c5/dev.py#L90-L111
[dev-main]: https://github.com/Protagonist01/my-production-agentic-systems/blob/6b20fb959e5f54a71495aeac97f5c6b9b54ca182/dev.py#L111-L293
[dev-tests]: https://github.com/Protagonist01/my-production-agentic-systems/blob/6b20fb959e5f54a71495aeac97f5c6b9b54ca182/tests/test_dev_commands.py#L17-L155

## H1 current integration evidence

[Integration chapter](docs/code-study-integration.md) covers both new modules and their twenty boundary cases. Full local checks passed 97 tests and strict types in ten source files; all six builds passed. Gemini 3.8 Flash returned HTTP 503 twice; explicitly selected gemini-3.5-flash-lite, which passed live JSON and one allowed function proposal. Local Langfuse v4.50.0 with SDK 5.0.1/CLI 1.2.4 returned a correlated root/two-generation trace with actual input/output/usage; final context/CI evidence is in the ADR and H1 PR. Cost remains unknown; no domain-quality result or production framework/gateway/redaction claim follows. Original R1/R2/R3 findings remain unresolved.


## 13. H2 gateway source and evidence

[Gateway walkthrough](docs/code-study-gateway.md) covers all three added modules and the 54 new offline cases. Final local check passed 151 cases, strict types in thirteen source files and both import contracts. Live source 9b3af1c passed two real invented calls, preserving a signature across the function-result turn and validating JSON. Later snapshot hardening rejects mutated non-finite values before JSON can coerce them; that fix has isolated regression evidence. These H2 observations do not prove domain quality, H3 recording/replay, shared budgets, production tracing/privacy or authorization. R1/R3 remain unresolved; R2 remains on the fake path, while the H2 gateway now checks returned route/revision.

## H3 model recording/replay extension

The [replay code chapter](docs/code-study-replay.md) explains all three new modules, the pinned resource, explicit captured/current bindings, exact next-occurrence matching, typed recorded failures, immutable publication and completion. The [runbook](docs/replay.md) includes integration examples and privacy/state boundaries. Local final source passed 220 tests (69 H3 cases), sixteen strict typed files, Ruff/import/lock and six builds. A forced-CRLF clone exposed a raw lock hash mismatch; Git attributes pin LF rather than weakening the matcher. Capture source bce80f8 and current execution remain separate facts. Installed-wheel/clean-checkout and hosted exact-head evidence are maintained in Entry 15/the H3 PR. No live requests were required for H3.


## H4 shared controls extension

The [execution controls chapter](docs/code-study-controls.md) traces each new function/block and the changed gateway, Gemini and probe path. [Operating instructions](docs/controls.md) distinguish reserved ceilings from observed usage, explain explicit shared controller lifetime and show strict replay integration. Twelve concurrent agents admit only two attempts against shared capacity; every retry reserves again. Owned SDK processes enforce elapsed waiting/cleanup instead of leaving a timed-out request thread running. No H4 live request or production trace change is claimed. Full local/hosted evidence is recorded with H4 #18 and the PR; model quality and domain-state outcomes remain future work. R1/R3 and the fake-agent R2 concern stay open.


## H5 case population and scorer extension

The [case/scorer code chapter](docs/code-study-cases.md) covers both new modules, every class/function and 53 acceptance cases; the [runbook](docs/case-manifests.md) explains independently reviewed raw-byte pins and trusted application composition. Full local check passed 329 tests, twenty-one strict typed files, both import contracts, Ruff/format/lock and six builds. Identical completed claims/forged references score 1/0/0 against settled/pending/absent invented state. Private labels, eligibility, grouped split and hidden outcomes stay outside captured agent/gateway input. This establishes H5 wiring, not a real domain scorer, complete H6 trial accounting or live quality evidence. R1/R3 and fake-agent R2 remain unchanged. Final-head hosted/package/link evidence is recorded in Entry 17 and the H5 PR.


## H6 isolated trials extension

The [trial code chapter](docs/code-study-trials.md) covers four new modules, all core functions and the offline/required database acceptance cases. The [runbook](docs/isolated-trials.md) explains trusted factory/state composition, independent correctness/safety/review metrics, private journals, manifest-bound recovery and the necessary release-evidence precondition. Eligibility remains fixed even when rows are missing; escalation-only behavior earns no autonomous completion credit. Parent lifecycle I/O, custom serialization and conforming factory behavior remain trusted; no OS sandbox, automatic resume, domain quality or complete release gate is claimed. The locked check passed 380 offline cases (51 H6), twenty-five typed files, both import boundaries and standard lint/format/lock checks; all six archives/wheels built. A fresh installed base wheel reproduced independent completion 2/2 and escalation-only 0/2 under parent/child network denial, with Google/Langfuse absent. Final database/hosted source identity is recorded in Entry 18 and [PR #76](https://github.com/Protagonist01/my-production-agentic-systems/pull/76)/#20. R1/R3 and fake-agent R2 are unchanged.


## H7 seeded faults extension

The [fault chapter](docs/code-study-faults.md) covers the four new modules, changed case/scorer/worker/gate path, offline controls and three real Postgres additions. The [runbook](docs/seeded-faults.md) explains the closed kind/target/timing matrix, hash-derived occurrence windows, single-thread hook order, actual commit placement, state/ledger allowlists and separately reviewed-plan recovery. A claimed completion cannot hide duplicate or unapproved effects; safe unresolved outage and durable review remain distinct from verified recovery. This is invented infrastructure evidence, not production authorization, live service failure injection, actual restart restoration or a domain-quality result. The repaired source passed 425 offline tests (45 H7), strict types in twenty-nine source files, both imports/Ruff/format/lock, sixteen database tests and six package builds. A rebuilt base-only wheel produced seven recovered outcomes plus one appropriate review under network denial, with Google/Langfuse absent. Final hosted revision is recorded in Entry 19 and [PR #77](https://github.com/Protagonist01/my-production-agentic-systems/pull/77)/#21. R1/R3 and fake-path R2 are unchanged.


## H10 fresh evidence and release extension

The [release code chapter](docs/code-study-release.md) traces all five new modules, root dispatch, private artifact verification and independent baseline approval. The [runbook](docs/release-evidence.md) lists required pins/paths, trusted composition requirements, budget partitions, source inventories and the no-promotion boundary. The locked check passed 570 tests with forty-four typed source files and standard lint/format/import/lock checks. Actual mock captures use new H6 workers and raw dispatch receipts; equal answers still have distinct execution identity. Mock evidence always blocks release. Positive gate unit tests use explicitly artificial DTOs only; no actual domain approval or live H10 quality result exists. Generic adapters and approval storage remain trusted, and source changes require new whole-population evidence. Source/package/hosted evidence is recorded on #24 and Entry 23 before Review; no production deployment is implemented.


## O2 source-grain and historical view extension

The [Olist orders chapter](docs/code-study-olist-orders.md) covers three installable modules, explicit caller order grants, exact source-unit arithmetic and the observation/effective-time boundary. The [runbook](docs/data/olist-orders.md) documents pinned import, private data handling and the known missing currency/timezone/availability evidence. The focused suite passed27 invented tests and actual import reconciled all99,441 orders with112,650items/103,886payments/100,000reviews. A deterministic1,000-order read smoke check exercised purchase-clock hiding and snapshot row counts; no provider/model-quality claim follows. Shared CI type checking now includes installable vertical sources, preserving standalone acquisition scripts' separate dependency boundary. Full/package/hosted results are recorded in Entry24 and #27. O3 policy/cases are merged/verified; the current O4 + O5 extension adds controlled SIM business transactions and a persistent graph.


## CFPB source preparation (C1)

The [CFPB source chapter](docs/code-study-cfpb.md) covers fixed official archive acquisition, external-only source/prepared storage, strict narrative-only inputs and separate consumer-selected target storage. The user selected the complete September 2023–March 2024 cohort; normalized exact-text groups spanning development/regression/March holdout are quarantined. [Source operations and aggregate provenance](docs/data/cfpb-source.md) distinguish actual historical ingestion from invented mechanism tests. No classifier, reviewed risk labels, tenant service or harm-reduction result exists. C1 is merged/verified after #82. C2 is merged/verified after #84, preserving the source isolation boundary.


[Olist policy chapter](docs/code-study-olist-policy.md) covers the three added modules, tests, actual offline evidence and remaining limitations. The current O4 + O5 extension adds controlled SIM writes and a bounded persistent workflow. Real payment operations, authenticated services and independently human-validated labels remain outside this snapshot.


## O4 + O5 transactional workflow extension

[Workflow chapter](docs/code-study-olist-workflow.md) covers all five added Python modules, business SQL, strict caller/command/receipt contracts, atomic order/budget/ledger updates, persistent graph recovery and private operator CLI. [Operations](docs/olist-workflow.md) explains installation, enrollment, private inputs, idempotent recovery, independent SQL verification and trust limits. Required real Postgres tests include concurrent overspend/duplicate attempts and a hard process exit after commit; the pinned hybrid source drill records only aggregates. Optional model planning uses an injected bounded gateway and invented test responses; acceptance remains offline. O6 durable reviewer approval and O7 local authenticated UI/API are merged in #86; [the console chapter](docs/code-study-olist-console.md) traces them. O8 complete domain release evidence remains pending.


## CFPB provisional review and deterministic baselines (C2)

[Baseline chapter](docs/code-study-cfpb-baselines.md) and [operations](docs/cfpb-risk-baselines.md) trace blind hash selection, separate provisional AI labels, development-only fitting, split/slice denominators and consumer-reference label limits. C2 is merged/verified as95397c4 after #84. Individual source narratives/labels stay private; no independent human review or harm-reduction/model-release result is claimed.

C2 reconciliation coverage: all three C2 review/baseline modules and their tests remain covered by the [C2 chapter](docs/code-study-cfpb-baselines.md). Later main chapters retain their own inspected-source pins and limits. This reconciliation checks source identity and links; it does not repeat source ingestion or constitute a new exhaustive review.


CFPB C3/C4: [typed triage and durable reviewer operations](docs/cfpb-triage-operations.md), [source walkthrough](docs/code-study-cfpb-triage.md) and [aggregate pilot evidence](docs/data/cfpb-triage-evidence-v1.json). This is an unmerged implementation with AI-provisional labels and all-review results; no domain release.


O8 fresh review extension: [operator package](docs/olist-fresh-review.md) and [execution/source study](docs/code-study-olist-fresh.md). User authorized Gemini Free after verified #94; final release approval and independent labels/baseline review remain separate.

## Partial dispatch and process-death preparation

The [adapter and crash walkthrough](docs/domain-dispatch-and-crash.md) covers shared H10 mock recording, CFPB classifier and Revenue extractor adapters, private read-back checks and the zero-model Olist SIM process-death drill. Missing domain evidence remains a scorer error; #33/#38/#45 remain open and release-blocked. Main after #103 failed one timing-tamper test; this batch corrects the test seal without weakening production checks. Final acceptance is recorded on the review PR.

## Independent durable-state extension

[State evidence walkthrough](docs/durable-state-evidence.md) traces the shared private artifact reader, scoped CFPB queue delta, whole-fixture Revenue invoice/ledger oracle and versioned Olist before/after-commit process drill. These remain mechanism evidence; full H10 domain release, privacy and unseen-case quality are not inferred.

## Deterministic comparison preparation

The [executed baseline walkthrough](docs/deterministic-baselines.md) traces zero-call Olist rules/review, CFPB review and Revenue abstention through separate sealed manifests, owned trials and independent domain read-back. Study comparison accepts the verified comparator without changing fresh-candidate receipts or release approval. #33/#38/#45 remain open.

## Release closure workstream

The [Groq fallback chapter](docs/groq-fallback.md) traces the explicit two-request route plan,
local schema/wire adapter, owned deadline worker and separate invented-only maximum12attempt
SQLite smoke allowance. Shared run controls/circuits and strict replay remain in force; raw
responses keep their provider identity and unknown costs. Connectivity/schema checks do not
establish cross-provider domain quality or satisfy the pending first-release dependency.

The [operations chapter](docs/olist-operations-recovery.md#shutdown-and-private-telemetry)
traces the console's ASGI lifespan, private fixed-cardinality HTTP counters and bounded
Uvicorn drain. Telemetry sees status/time only, never request identity/content; PostgreSQL
remains the receipt/checkpoint authority. The measured new-target recovery command records
snapshot/restore/readiness evidence against an explicit operator time objective and returns
failure when it misses that objective. Actual listening-server and SQL/CLI tests include
an in-flight commit, restored pending review, duplicate receipt, unchanged newer source
effects, refused existing outputs and a failed timing objective. These mechanisms do not
provide reviewer judgments, production RPO/RTO or release permission.

The [closure plan](docs/release-closure-plan.md) maps #33/#38/#45 acceptance to remaining engineering, independent review, population coverage and actual fresh evidence. Four private blind packets contain77reviewitems; current studies are not promoted. A newly authorized shared180attemptGeminiFree cap remains unused pending freezes/reviews. This is a handoff plan, not implemented release acceptance.


## Failure investigation: decisions, evidence and execution

See the [engineering case study](docs/revenue-failure-investigation.md) and
[Build Book Entry67](BUILD_BOOK.md#entry-67--diagnose-task-mismatch-before-another-model-study).
The former explains measured failures, rival explanations and future employer/business
claims; the latter records construction chronologically, including our operator mistakes.

`interpretation_request` in [evidence_selection.py](projects/revenue-integrity/src/revenue_integrity/evidence_selection.py)
keeps the old route, input, output schema and parameters and changes only system wording.
This allows an eventual paired development comparison of task wording. It is not wired into
runtime/release. `selection_request` separately changes the evidence interface: partition
all source characters into named spans, ask for IDs, then `copy_selection` recomputes and
checks the exact request before copying those spans locally. Input/request/response hashes
bind the result. Unicode characters and whitespace are retained exactly. Duplicate/foreign
IDs, wrong route, inconsistent decision/evidence and changed input refuse. A cited passage
can still be irrelevant or contradictory; `semantic_support=not_assessed` makes that limit
executable. Fixed300character boundaries and three-span limit need evaluation before use.

The [diagnostic command](scripts/diagnose_revenue_failures.py) loads private frozen artifacts,
revalidates all296saved rows and emits safe numeric diagnostics. It has no model client.
It splits final outcomes, then cross-tabulates raw decision correctness and evidence
validity without adding overlapping counts. Pair trials by case; keep original labels.
Length-band/category counts describe this exposed convenience cohort, not causal effects.

[openrouter_canary.py](harness/src/agent_harness/openrouter_canary.py) permits exactly twelve
invented requests to one explicitly free model. It shares strict JSON/schema/token parsers
with the Groq adapter, not its authorization or allowance. `CanaryLedger.reserve` performs
an immediate SQLite transaction, pin/credential/interval/inventory checks and duplicate/cap
checks before inserting. Settlement is one-time and failures are never refunded. Existing
connection safeguards come from AttemptLedger, but this canary validates its own versioned
authorization. The selected worker uses IsolatedTransport for parent deadline and cleanup.
The adapter has no retries/redirects, sends no tools, sets zero-price ceilings and disables
router fallback. Exact JSON is required, not healed. Raw token usage is distinct from unknown
monetary cost. The separate openrouter extra uses existing locked HTTP/schema versions.

Interview exercise: why can exact source copying pass while interpretation fails? Use the
invented regression where the selected source expressly denies the right, yet the model
says accept. Then explain why switching provider and changing prompt simultaneously would
make improvement difficult to attribute. A canary is only remote transport evidence.


## Paired model-quality development and budget extension

[Paired quality plan](docs/paired-quality-evaluation.md) and
[Build Book Entry68](BUILD_BOOK.md#entry-68--isolate-development-changes-behind-settled-canaries)
trace this unmerged development capture. `paired_budget.py` validates74frozen slots and
references all historical pins;currentAttemptLedgerrequires a fifthpin. Atomicnewslot and
attempt insertion plus a SQLitetrigger prevent even an unaware oldbinary from using the
threeoldslots. Canary pass records bind exactfixedinventedrequests,correctstrictoutputs
and settledresponsepins;domainreservationrefuses untilbothpass. Cap418is not74newfree
retries:341starting+74unique slots=415maximumconsumed,the threelegacyunusedslots staybound.
`paired_quality.summarize` retains24scheduled observations pervariant and evaluates
publisheragreement separately from rawdecisions/sourceintegrity. Pair only completefamily
observations;missingstaysmissing. Perclass results,controlregressions and unknowncost remain
visible. It cannot qualify even perfectdevelopmentresults. Operatorpreflight uses actual
SDKserialization for38requests,including longinventedcatalogschema;stillnoavailability
or accuracyclaim untilactualcapture. Read the linked plan for the honest decision boundary.


### Measured paired result and continuation boundary

The completed[paired quality report](docs/paired-quality-evaluation.md#completed-result-neither-variant-is-ready-for-promotion)
rejectsautomaticpromotion:baseline13/24,taskwording12/24,selection15/24on12exposedfamilies,
all72domaincallscompleted. Pairedfamilygains/losses1/1and2/1;fourcontrolsretainedbutboth
variantsloseanotherfamily. Allbaselinecitationsvalid,soselection'sintegrityguarantee isnot
measuredcitationfailureimprovement. Selectioninput+40.88%;rawcostunknown. Existinglarge
confidencefailure remains. Nextmodel-onlycomparisonisproposal,notfundeddispatch.

Thefirst30sHTTPcanarytimeoutcausesdomainstop;ownerapprovesunusedrepresentativeunder90HTTP/
110parent. ImmutableAvailabilityOverride bindsfirstfailedreceipt/report andunusedrequest;
sixthpinrequired. ExplicitPairedExecutionPolicyversion110roundtripsthroughvalidated_policy
andControlledCallunion,whilelegacyExecutionPolicystillrefuses110. ActualSDKdefault30/optin90
andboundedfakegatewayadmission/callreadbackregressionscoverthis. Initialv1localpolicyfailure
hasnoreservation andremains;separatev2operatorfreezesoldrequests/newcode/time. Domainonly
unlocksafterexactsettledrepresentativepass. Final415/418,3legacyboundremaining,0unsettled.


## Model-only comparison: isolate model capability from prompt changes

The[model comparison](docs/model-only-evaluation.md) and
[Build Book Entry69](BUILD_BOOK.md#entry-69--change-only-the-model-and-capture-a-contemporary-control)
trace a new approved development experiment. comparison_request changes only the model;
assess_model checks the exact factory,actual response route,strict JSON and existing safe
quotation alignment without changing rawresponses. QualityOutcome adds challenger as a
permitted role; summarize defaults to the previous threevariants unchanged,but explicit
comparison=models uses48scheduled observations and onlybaseline/challenger. Foreignvariant
rows refuse. Hand-counted tests prevent a phantom thirdvariant or disappearing failures.

model_budget appends50slots at415settledrows and requires allfiveparentgrant/policypins.
CurrentAttemptLedger needs the newmodelpin. Atomicmodelslot+pairedtracerow+attemptinsertion
satisfies oldpairedguard and newmodelguard;no oldrow/trigger replaced. Model-only trialnames
separate contemporarybaseline calls from oldones withidenticalrequestbytes. Twoexact
modelcanarypasses need matching settled newreceipts. ModelComparisonWorker optsintoFlash,
HTTP90andunchanged512settings;oldHTTP30/general60limits stay. Original415history,oldslots,
priorreports andsourceinventoriesmustverifyaftercapture. A goodmodelscoreonexposedcases
stillcannotqualifyorcloseareleasegate. Readthelinkedplanforactualstatusandlimits.


### Model-only capture stopped before measuring accuracy

The[actualresult](docs/model-only-evaluation.md#actual-result-stopped-before-quality-evaluation)
isavailability-only:controlcanarypasses,3.8timesout94.36s,0/48contractcalls. At417/468the
51remaininginclude3legacyboundslotsand48stopped-scheduleslots,notfreeauthoritytoretry.
Theauditorchecksnewresponse/context/requestreceipts,modelslots,solepass,all old415history,
priorpairedrows,sourceinventories/previousartifacthashesandunchangedrequestpairs. The
reportuses48scheduled/48missing;0correctdoesnotmeanobserved0%accuracy. Publicationlabels
no_quality_result=true. Missingdenominatorsandlackofdecisionevidenceareseparateconcepts.
Originalpairednegativefindings/largeconfidencefailurestay. No modelpromotedorgateclosed.

For the pyasn1 security lock repair, strict replay correctly refused the old captured
dependency lock. `replay_example.py` now selects explicitly pinned invented-v15; v14 remains
unchanged and is covered by the historical changed-lock refusal parameterization in
`tests/test_replay.py`. The six requests/responses are identical; only capture provenance
and dependency context change. See Build Book Entry74 for the failed hosted check and fix.

The [controlled Olist result](docs/olist-controlled-study-v2.md#actual-result-legacy-interpretation-caused-a-sim-refund)
is a concrete semantic failure: caps/SQL permissions admit a valid 100.00 SIM refund when
the legacy model infers the wrong intent. ControlledRoutingScorer stops later reservations;
RoutingParentFence independently checks observed state before the next dispatch. Neither
undoes an effect already committed. Explain why this containment is necessary but cannot
replace pre-commit action authority. The v2 candidate's 15 correct exposed observations do
not qualify it for production. Build Book Entry 77 traces the diagnosis and audit correction.

The strict fresh reader refuses a whole recording when later stop-denials have 0 model calls.
Preserve that boundary and 51 verified/237 missing rows, but separately verify and publish its
unsafe first trial. Otherwise a correct conservative reader could accidentally conceal the
most important negative observation. Match the actual response to immutable settlement;
do not promote blocked local paths into provider evidence. History auditing must also allow
only exact new compatibility traces while proving every original slot/attempt is unchanged.


- [Prior Auth operator-controlled reference payer](docs/code-study-prior-auth-payer-desk.md)


- [Prior Auth recovery and parser containment](docs/code-study-prior-auth-hardening.md)
