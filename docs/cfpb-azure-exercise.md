# CFPB Azure evaluation exercise

The first hosted revision uses the existing Canada Central Container Apps environment
and private Azure PostgreSQL server. The evaluation database is `cfpb_demo`. Keep the
source archive, this workstation's smoke receipts, and the OpenRouter key outside the
serving image and app configuration. The bootstrap registers one invented complaint and
one reviewer. The hosted worker can put the case into review without dispatching a model.
The separately executed Nemotron smoke confirms local model connectivity and application
validation. The separate Nemotron job uses a versioned model binding enforced by the worker
and the PostgreSQL publication path.

## Preview and deploy

1. Find the existing Azure environment and PostgreSQL server through an authenticated
   subscription. Record their names, locations and network relationship, available
   database connections, and proposed incremental cost. The templates expect those
   resources in the selected group.
2. Build `containers/cfpb-azure/Dockerfile` for Linux amd64. Dispatch the
   **Publish CFPB evaluation image** workflow with a successful main CI commit.
   Use the tested image digest from its run summary. Keep packages private unless
   the repository's publishing policy already allows that image to be public.
3. Run Azure Resource Manager what-if separately for
   [database.bicep](../deploy/cfpb-azure/database.bicep) and
   [demo.bicep](../deploy/cfpb-azure/demo.bicep). Pass the runtime DSN via a private
   parameter file outside Git. The owner chose HTTPS access without an IP restriction
   for the initial exercise. Leave `reviewerNetwork` empty. Reviewer accounts and
   case authorization remain required. Use only invented cases on this deployment.
   Supply one approved CIDR to restrict ingress later. Review the preview before applying.
4. Provision `cfpb_demo_runtime` as a separate login with a budget of at most four
   connections and no administrative roles. Revoke database CONNECT and TEMPORARY from
   PUBLIC on `cfpb_demo`. Grant CONNECT to the named runtime and migration roles.
   Verify both directions of database isolation, no schema creation by the runtime,
   and no ability to overwrite or delete audit events. Do this from the existing
   private network using the shared plan for cross-agent access checks.
5. Run the image with `bootstrap` in a trusted one-time job with
   `CFPB_DEMO_ADMIN_DSN` and `CFPB_DEMO_REVIEWER_PASSWORD`. The migration
   transaction installs both pinned schemas and provisions the reviewer. An existing
   schema causes refusal. Run `seed` with the restricted `CFPB_DEMO_RUNTIME_DSN`
   to enroll the invented case. A second seed cannot replace or duplicate the case.
6. Apply the app template. Test both health endpoints and anonymous denial. Sign in
   using the reviewer's private password. Run the image once with `worker` and the
   runtime DSN. Verify the case reaches review without a provider attempt. Accept
   the disposition, then replay the same command and verify one resulting receipt.

## Run the hosted Nemotron exercise

1. Publish one CI-verified image and use its digest for the job and desk. Run
   `enable-model` once with the CFPB migration DSN in a separate private job.
   It adds the attempt ledger and extends only the existing invented reviewer's
   case assignments. Repeating the migration preserves both assignments and receipts.
   Remove the migration credential from the one-time job after the run.
2. Run `seed-model` with the restricted runtime DSN. It registers the invented
   urgent transfer and unrelated-request fixtures once. Repeating it preserves
   their state. The regular worker skips these cases.
3. Use a manual, single-replica job with zero platform retries. Pass the runtime
   DSN and `CFPB_OPENROUTER_API_KEY` as Azure secret references to the model job.
   Invoke `model-worker` once per registered case. The job commits a PostgreSQL
   reservation before making the NVIDIA Nemotron Free request. Only the exact
   registered text can be sent. A timeout, malformed result or crash consumes
   a reserved attempt. Each case has one slot and there are two slots in total.
4. Run `model-status` with the runtime DSN to reconcile reservations and stored
   results. For a successful exercise, inspect both case outcomes, verified
   token usage and USD 0. Sign in to the desk and check both outcomes are
   waiting for a reviewer. Compare the scopes to the scenario expectations
   and retain any failures. These two checks are connectivity and workflow
   evidence. Qualification requires its own frozen evaluation.

## Exercise evidence still to collect

Keep the intake journal on persistent private storage. Use the poller to take public
CFPB metadata samples. Keep replay narratives private and separate from the serving
database's invented seed. Drive sustained arrivals through the approved import path,
interrupt the worker, and reconcile queue and command receipts after restart. An
independent monitor should use the private `status` command for pending case age and
worker backlog. Read the last successful poll from the separate intake journal and
alert if either stream stops progressing. Exercise the alert against a deliberately stopped worker. Restore a
backup to a separate target, read back cases and audit receipts, and rehearse
switching to the last tested app revision. Record the actual host, revision, image
digest, recovery times, and supported limits. See the [operations exercise](cfpb-operations-exercise.md)
and [shared operating plan](azure-agent-database-operations.md).
