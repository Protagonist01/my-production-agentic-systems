# Supply intervention experiment v2

Freeze before first scoring. All cases are invented. This is a planning comparison,
with no provider, carrier, database writes or release decision.

* Keep the v1 simulator, price catalog, approval controls and console unchanged.
  Compare waiting, existing rules, existing optimizer, revised estimates alone and
  the same optimizer with at most two read-only regional observations. No access
  to hidden outcomes, family or seed during planning. No tuning on evaluation seeds.
* Use seeds 41001–41032 per family. Replay six v1 holdout families on fresh seeds.
  At the standard 10 SIM/hour the maximum time savings of 2 and 7 hours in the
  v1 holdout cannot justify prices of 20 and 80 respectively. Test non-inferiority
  to waiting here, and report ineligible shipments separately.
* Primary comparison uses 32 new mixed-service incidents of twelve shipments
  (three regions, delay 1–20 hours, 5/10/20/30 SIM per hour, occasional capacity
  loss). Regions share disruptions. An independent noisy service report is available
  before intervention. Two thirds of regions are congested in expectation.
  Compare identical shocks with reports absent and deliberately inverted. Also
  replay at a flat 10 SIM/hour. Keep these stress results separate.
* Freeze approximate effectiveness assumptions as low/central/high hours saved.
  In clear conditions expedite saves 2/3/4 and reroute 7/10/12. Under congestion
  expedite saves -2/0/2 and reroute -1/3/6. Use equal weights within each regime,
  cap gains by predicted delay, preserve losses. Unknown conditions use a 1:2
  clear-to-congested prior. These are assumptions, not fitted carrier estimates.
* Rank observations by expected improvement after optimizing the entire portfolio
  under both possible signals. Request only positive-value information, replan on
  each response, and stop when further observations have no value or the limit is
  reached. Model reads as instantaneous and free. Compare against the no-read
  variant to isolate their value before operational costs.
* Primary endpoint is total realized intervention plus delay cost versus waiting.
  Report incident wins/ties/losses and worst excess cost, spend, decisions,
  unresolved shipments, unsafe counts, observation attempts and revisions. A
  descriptive win requires lower total cost with no unsafe or missing eligible
  actions. No automatic promotion. Report losses even when the aggregate improves.
  Same-seed stress runs are paired, not additional independent samples.
