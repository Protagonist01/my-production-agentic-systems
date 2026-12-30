# Supply Chain SIM on Azure

## Scope and architecture

Prepare one invite-only demo on the [shared Canada Central platform](azure-agent-database-operations.md).
The dedicated database is `supply_demo`. The [runtime](../supply_azure.py)
uses the same console, LangGraph workflow, immediate accuracy penalty, SQL
authority and approval rules as [Phase 2](supply-agent-workflow.md).
The packaged demonstration replays a pinned Gemini answer to an invented
bulletin. Only its matching request fingerprint is accepted. It contains
no provider credentials or live model allowance. The fresh evaluation
is a separate experiment.

The [pool](../supply_pool.py) permits four sessions per revision with a
three-second checkout deadline and at most eight waiting borrowers.
One replica allows two overlapping revisions to use up to eight sessions.
The runtime role should have CONNECTION LIMIT 8. Every store context retains
its own commit or rollback. A connection must finish session reset before
reuse. Prepared statement caching is disabled to match DISCARD ALL.
The [journal](../supply_cloud_store.py) persists scoped read slots and
ordered observations and replies in PostgreSQL. It uses a short transaction
lock for writes and a revision check after inference. Only a separate verifier
role can append regional outcomes. No transaction is held during the model call.

## Rollout rehearsal

1. Build for linux/amd64 from the workspace root. Check the exact lock, the
   non-root user, image inventory and vulnerability scan. Publish only after
   approval to a registry the environment is authorized to pull from.
   Record the immutable image digest. The template expects a pullable
   digest. Configure registry identity separately if using private images.

   ```powershell
   docker build --platform linux/amd64 -f containers/supply-azure/Dockerfile -t supply:phase3 .
   docker run --rm --network none supply:phase3 --help
   ```

2. Compile [database.bicep](../deploy/supply-azure/database.bicep) and
   [demo.bicep](../deploy/supply-azure/demo.bicep). Preview both against
   the existing resource group using Azure what-if. Review location,
   cost, database capacity, private DNS, peer access and the exact image.
   The database template targets the existing Flexible Server. It creates
   only the new logical database. No app revision should be exposed until
   the role isolation rehearsal passes.
3. From the private network, provision distinct logins `supply_migration`,
   `supply_runtime` and `supply_verifier` with separate secrets. None
   should inherit administrator, owner or peer roles. Revoke PUBLIC
   CONNECT and TEMPORARY on supply_demo and CREATE on its public schema.
   Grant CONNECT to the three roles and CREATE on this database only to
   the migration role. Verify runtime-to-peer and peer-to-Supply denials,
   denied DDL, denied ledger erasure and denied verifier writes from runtime.
4. Use a separate short-lived job in the private environment with the
   image command `migrate`. Set `SUPPLY_MIGRATION_DSN` to the migration
   login DSN and supply three distinct temporary passwords via secrets
   `SUPPLY_OPERATOR_PASSWORD`, `SUPPLY_REVIEWER_PASSWORD` and
   `SUPPLY_CONFIRMER_PASSWORD`. Set `SUPPLY_SCENARIO_AT` to a fixed UTC
   ISO timestamp for the walkthrough. The initial enrollment is one-shot.
   A duplicate event fails the transaction. Never reset the database on
   startup. This fixture expires after two hours and its report after
   thirty minutes. Use a separately enrolled scenario for later sessions.
5. Deploy the app template with `environmentName`, a new `appName`,
   pinned `image`, one operator network IPv4 `reviewerAddress`, the exact
   same `scenarioAt` and secure `runtimeDsn`. Both DSNs must specify
   host, dbname, user, password and sslmode=verify-full, optionally port.
   The runtime uses system root certificates. Keep passwords and DSNs out
   of commands, shell history, template files, outputs and logs. Never
   mount migration or verifier credentials in the web app.
6. Check HTTPS, hostname and origin enforcement, secure cookies, anonymous
   denial, CSRF, login and the pending 80 SIM reroute. Verify self-review
   denial, separate approval, apply twice, one receipt, confirmation
   and notice. A confirmed SIM action does not verify a regional report.
   Only a trusted verifier with independent observations should call
   `PostgresJournal.verify` against the matching audit generation.
7. Recycle the app. Confirm the same receipt, read slots and pending
   verification survive. In an isolated copy, interrupt the database.
   `/health/live` must stay healthy while `/health/ready` returns 503.
   Recover storage and reread receipts before any retry. Restore a
   backup into a new database on a separate test server, compare ledger
   counts, grants and trust revisions, and time the exercise. Revert
   traffic to the last compatible digest if validation fails. Never
   roll back committed effects or run initial migration to undo a rollout.

## Boundaries

The web adapter relies on Container Apps enforcing HTTPS and the single
allowed address at ingress. Only the platform should reach port 8080.
Health probes carry the configured hostname. The app translates validated
HTTPS requests to the existing in-process loopback API and sets Secure on
its cookies. Local tests cannot establish private DNS, certificate trust,
cloud performance, host-loss recovery or registry access. Those checks
require a deployed revision. This package makes no carrier bookings,
payments or delivery claims.
