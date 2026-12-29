# Supply feedback delivery experiment

Freeze before scoring. Evaluate the existing history-weighted planner with v2 hours,
two reads per assessment and the existing three-misses-in-four pause. No new
policy, provider calls, runtime writes or deployment. Only simulated regional
verdicts arrive. A missing verdict differs from a missing disruption bulletin.

* Use 32 independent streams of 24 hourly decisions (12 shipments each), initial
  historical audits 91000–91031 and fresh storm seeds 92000–92767. Replay each
  stream with 90% accurate sources and with the same reports inverted from hour
  6 (zero based). Keep the same incident draws and feed identities across arms.
  Compare waiting, planning without bulletins, and a static history without
  pauses. Score only actions based on information available at decision time.
* Reference checks arrive 30 minutes after a read. Fixed delays of 5.5 and
  11.5 hours make them first usable at decisions 6 and 12 hours later. Jitter
  chooses 0.5, 2.5 or 6.5 hours equally. Partial verification independently
  drops half the checks. Reuse that same mask with 5.5-hour delay. Selective
  verification keeps 90% of correct reports and 10% of wrong ones. Also withhold
  every verdict. Use deterministic per-incident and region draws. Never give
  the planner the delivery schedule, labels or simulated outcomes.
* Process only queried reports, strictly before each decision, in arrival order.
  A result for an already paused source is redundant. Log late reports refused
  by the chronological audit separately. Propagate unexpected errors. No backfill,
  retroactive changes, source reopening or new audit. Stop at the final decision,
  separating in-flight checks from permanently omitted checks. A new pause counts
  at the first decision where it applies. Exclude pre-change pauses when measuring
  detection, keep all active-at-change sources in the denominator and report
  undetected counts. Report stable-source pauses, wrong reads and coverage of
  correct versus wrong reads. Hold simultaneous checks from the same source to
  the existing strictly increasing timestamp contract.
* Primary endpoint is extra SIM cost against timely verification after reversal,
  paired within stream. Also report full-stream cost, exposure after the change,
  cost against skipping reads, and worst stream penalty. Report descriptive 95%
  bootstrap intervals for mean paired cost changes across 32 streams (5,000
  resamples, seed 530). Stress arms are repeated measures. Fail on unsafe or
  incomplete decisions, unreconciled feedback or a mismatch between no feedback
  and static history. Use source pause state for within-hour planning reuse only.
  Verify a sample against uncached execution. Do not interpret invented dependence,
  reliability or costs as freight measurements.
