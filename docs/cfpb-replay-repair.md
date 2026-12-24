# CFPB supervised replay and queue repair

Run the desk with one web process for a guided demonstration. A reviewer with assigned
cases starts or resets their own temporary session with an empty JSON object at
POST /api/v2/replay using the same origin and CSRF checks as evaluation work.
GET that path for the queue. Append /{case_id} for detail and /{case_id}/work
for the usual WorkCommand POST. A reset changes every ID. A missing session or
old case returns 404. Sign-in, process restart or eviction can require a new replay.
The process holds up to 64 sessions and 512 command receipts per session.
The four fixed scenarios are authored examples, including the priority error
and unavailable provider. No inference, real capture, ledger entry, durable
decision or time-saving evidence comes from replay. Keep the source note visible.

## Historical repair

The pre-fix visibility regression on disposable PostgreSQL returned no claim.
Deploy the corrected writer before resuming work. Stop web and worker writers.
Use the migration connection in an explicit transaction. Inspect only identifiers
and counts in the restricted operator environment.

```sql
SELECT tenant_id, case_id, version, accepted_at IS NOT NULL AS accepted,
       EXISTS (SELECT FROM cfpb_eval.events e
               WHERE (e.tenant_id,e.case_id)=(c.tenant_id,c.case_id)
               AND kind IN ('correct','accept')) AS has_decision
FROM cfpb_eval.cases c WHERE final_result='null'::jsonb;
```

Save the eligible IDs and versions privately. Call evaluation_store.repair_missing_judgments
on that transaction only for a reviewed database. Verify the affected count matches
the unaccepted rows without decision events. Roll back on any discrepancy. A repeat
should change zero rows. No automatic startup repair runs. Preserve leases, attempts,
events and real decisions. Check model-status for reserved but unpublished cases
before restarting workers. Never clear a reservation to trigger a new call.

For rollback before commit use transaction rollback. After commit keep the SQL NULL
correction and pause writers if reverting the application. Reinstall the fixed writer
before reopening the desk. Do not restore JSON null over later work.

The status command counts all evaluation cases. Unfinished jobs include obsolete
jobs fenced by human decisions. Claimable jobs span all model bindings. Expired leases
can overlap both counts. Model-status covers the two registered cases only.
A reservation proves admission, not provider return. A published failure is a
review handoff. Unknown usage stays unknown.
