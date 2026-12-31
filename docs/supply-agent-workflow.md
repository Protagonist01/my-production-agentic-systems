# Supply demo agent · Phase 2

## Decision

Freeze the [immediate accuracy penalty](supply-freeze-results.md) for the
opt-in SIM agent. Each source starts from a server-owned audit. A verified
mistake immediately reduces its influence. Three mistakes in the last four
verified reports suspend it. The planner may use two regional reads, including
at most one spare stale-source probe after locking its plan. Quiet-period
protection and the experimental restart policy stay off.

The choice of **whether to read**, **which region to examine next** and
**whether to change the plan** belongs to the optimizer. The model cannot
authorize a payment or supply the tenant, shipment, budget, price or outcome.

## From incident to feedback

1. A signed-in operator posts a scoped incident ID to `/api/assess`.
   [ProfiledService](../supply_profiled_runtime.py) checks the role and scope,
   binds the agent to this tenant and incident, then runs the existing
   [LangGraph workflow](../projects/supply-chain-disruption/src/supply_chain/workflow.py).
   It reads remaining budget, committed receipts and current SQL facts.
2. [SupplyAgent](../supply_agent.py) checks verifier availability and replays
   the tenant's audit journal. If the service is unavailable or the journal
   cannot be used, the same optimizer runs solely on shipment facts. Missing,
   stale or conflicting shipment facts still prevent a new action.
3. [The optimizer](../supply_adaptive.py) prices waiting, expediting and
   rerouting under the shared event limit. It asks for a bulletin only where
   additional information can improve the plan, or as a bounded stale-source
   check. An incident has two durable read slots, one per distinct region.
   A crash or failed read consumes its slot. A repeated incident cannot reset
   this budget. A replan may have less evidence than the first assessment.
4. The feed adapter checks source, region, tenant and timestamps before the
   [interpreter](../supply_reports.py) sends the text alone with a fixed
   instruction and schema. A clear or congested reading needs an exact quote.
   Unknown, unverifiable and failed responses have no influence. A quote can
   support an incorrect interpretation. Only the independent verifier can
   correct that mistake. Bulletin content has no action or identity fields.
5. The planner recomputes the portfolio after each usable read. The journal
   must persist the checks before the planner can return a report-based action.
   A concurrent feedback update invalidates that assessment and triggers
   shipment-only planning. A queued check means a report was read, regardless
   of whether a later proposal was approved.
6. PostgreSQL owns the proposals, exact approvals, debits, receipts and
   notices. Actions over 25 SIM require a separate reviewer. The 100 SIM
   action cap, 500 SIM event cap, 30-minute windows and two-replan limit
   are unchanged. A confirmer records simulated execution. Delivery and
   regional conditions are separate facts.
7. A trusted server process reads `journal.load().pending()` and calls
   `agent.settle(check.report, actual, received=server_time)` after observing
   a verified regional outcome. Matching duplicates are idempotent at a
   monotone receipt clock. Conflicting or unmatched answers are rejected.
   Settlement can arrive out of report order. New evidence affects a later
   decision only. There is no browser endpoint for supplying ground truth.

## Failure and recovery policy

An explicit unavailable or unknown service status disables all new reads.
As a second signal, two unanswered checks at least one hour old since
the last verified reply also disable reads across the tenant's regions.
This covers a region that had never been queried before the outage.
The hour follows the existing trust maturity window. Two checks are a
conservative demo setting. It has no statistical calibration.
A slow service can trigger it. Outstanding checks remain available to the
verifier. Recovery from silence requires a late verified answer and a healthy
service. If every outstanding answer is permanently lost, establish a new
independent audit generation. Never reset an existing journal to force recovery.
Service health alone never clears a source's accuracy penalty.

## Wiring and boundaries

Supply the existing application factory with trusted server dependencies.

```python
from supply_agent import Journal, SupplyAgent
from supply_profiled_runtime import application
from supply_profiling import Recorder

recorder = Recorder(limit=30000)
journal = Journal(private_path, audits, initialize=first_provisioning)
agent = SupplyAgent(journal, fetch_bulletin, generate, verifier_available, recorder)
app = application(connect, recorder, origin=loopback_origin, trial_id=trial_id, agent=agent)
```

- Set `first_provisioning=True` exactly once. Reopen the same private SQLite file
  with the original audit tuple and `False` on restart. Keep it outside the
  repository and web root. A different tenant or audit binding is rejected.
  The file contains scoped identifiers and structured signals, no raw texts
  or model credentials. Protect the file and directory like operational data.
- The trusted fetcher takes tenant and region and returns a `Bulletin` or
  `None`. The generator takes a `ModelRequest` and returns JSON text.
  Use bounded adapters. This study uses local replay and scripted responses.
  No provider credentials, live calls or new remote endpoints are enabled.
- The journal is a single-host demo store. It is separate from the SQL action
  ledger. It has no automatic host-loss recovery or multi-replica coordination.
  Existing source limits of 64 checks and seven days per audit still apply.
  The server must provision and rotate audits and collect actual verifier
  replies. No automatic release, deployment or production data import occurs.
- Omitting the agent preserves the legacy console. The integrated path uses
  the existing local console API and service. For an incident-scoped worker,
  pass `agent.planner(grant.tenant_id, event_id)` into `ProfiledWorkflow`
  with the matching server-side grant. Never reuse this binding for another
  incident. A separate legacy worker does not inherit it automatically.

## Reproducible evaluation

From the installed workspace, start Docker and run the following tests.
The database fixture owns a temporary isolated PostgreSQL trial.

```powershell
python -m pytest -q tests/test_supply_agent_journal.py
python -m pytest -s -q -o "addopts=--strict-config --strict-markers" tests/integration/test_supply_agent_workflow.py
```

The [workflow evaluation](../tests/integration/test_supply_agent_workflow.py)
checks signed-in requests, SQL readback, rejection, replay and confirmation.
The [journal tests](../tests/test_supply_agent_journal.py) cover persistence,
scope, invalid responses, races, late replies and stale-source recovery.
Timing spans are nested and must not be summed. They exclude human waiting
and live provider time.

## Local results

**Model replay.** Twelve prior Gemini request fingerprints matched. The replay
used the original 11 answers and one HTTP 503, with no outbound requests.
Each bulletin was paired with the same constructed shipment characteristics
and its own fresh audit. Four clear readings led to pending reroutes that
were independently approved by a simulated reviewer role. Four congested
readings, three abstentions and one provider failure led to waits. All 12
had exactly one receipt and a confirmed SIM state. Total action spend was
320 SIM. Eight usable reports generated eight verification checks. Each
received a scripted answer after 45 simulated minutes. The other four
attempts still consumed their read slots. This is a test of the plumbing
with known inputs. No new model accuracy or shipment savings were measured.

**Authenticated HTTP path.** The operator, reviewer and confirmer used
separate sessions with origin and CSRF checks. The API rejected an unrelated
text command, an injected action, a forged price and a foreign incident
before model access. The operator could not self-approve. Repeating apply
after exact review left one 80 SIM debit. Confirmation produced an in-app
notice and left regional verification pending. After reopening the journal,
a contradictory region outcome still reduced trust. The API accepts
structured incidents. These checks do not measure open-ended chat accuracy.

**New feedback sequence.** Six distinct incidents shared one journal. Each
started with a newly constructed agent. The scripted interpreter returned
the same clear signal when asked. The independent verifier varied its replies.

| Hour | Evidence available | Decision | SQL result |
| ---: | --- | --- | --- |
| 0 | Audited source | Reroute | Reviewer rejected, no debit |
| 1 | One overdue reply | Expedite | Confirmed, 20 SIM |
| 2 | Two overdue replies | Shipment only, wait | Confirmed, zero spend |
| 3 | Late correct answer, explicit service outage | Shipment only, wait | Confirmed, zero spend |
| 4 | Service restored, partial feedback | Expedite | Confirmed, 20 SIM |
| 5 | Older success and more recent error | Wait | Confirmed, zero spend |

Only three reads were used. The two outage decisions made none. At hour
five the immediate accuracy penalty made another read unattractive. This
sequence verifies the transitions. It cannot establish the best threshold
for outages or their frequency.

**Local performance.** Two runs of the 12-case service replay produced
identical counts. Each used 340 PostgreSQL connection opens and 1,008
SQL executions across the full set of operations. Local p95 assessment
time varied from 3.57 to 10.74 seconds. The nested planner p95 varied
from 59 to 387 ms. Each p95 is the maximum of only 12 observations.
The Windows Docker host was under memory pressure and the slower run
overlapped other tests. These are diagnostic timings. The model stage
replayed JSON, so its duration excludes remote inference. Before changing
the optimizer, benchmark connection reuse and board readback on an isolated
host and repeat the same receipt, scope and approval checks.
