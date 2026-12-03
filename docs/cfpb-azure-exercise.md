# CFPB Azure evaluation exercise

The first hosted revision uses the existing Canada Central Container Apps environment
and private Azure PostgreSQL server. The evaluation database is `cfpb_demo`. Keep the
source archive, this workstation's smoke receipts, and the OpenRouter key outside the
serving image and app configuration. The bootstrap registers one invented complaint and
one reviewer. The hosted worker can put the case into review without dispatching a model.
The separately executed Nemotron smoke confirms local model connectivity and application
validation. Publishing Nemotron decisions through the desk requires a versioned model
binding that both the worker and publication fence enforce.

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
