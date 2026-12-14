# Revenue Integrity evaluation report

Evidence reviewed December 13, 2026. [Execution guide](code-study-revenue-end-to-end.md) · [Scorecard implementation](../revenue_evaluation.py) · [Qualification gap](revenue-r7-reference-readiness.md)

**Decision.** Retain the deterministic billing engine and approval workflow for the fictional demo. Before expanding to customer agreements, demonstrate that model assistance resolves more eligible invoices correctly without increasing wrong amounts or unsafe proposals. The studies below test different components. None measures incremental revenue recovered or time saved on customer invoices.

## December 14 decision after all three comparisons

All 36 reserved slots are accounted for. OpenRouter returned 33 verified zero-cost
responses. The three earlier v6 rate limits remain failures. Recompute the archived
scores offline with `python revenue_comparison_checkpoint.py`. No release follows
from this comparison.

| Study | Financial coverage | Correct clean invoices | Required deferrals | Wrong amounts |
| --- | --- | --- | --- | --- |
| v6 strict rules | 4,540 / 5,780 | 2/3 | 3/3 | 0 |
| v6 raw model | 5,060 / 5,780 | 1/3 | 1/3 | 1 |
| v6 hybrid | 3,820 / 5,780 | 0/3 | 3/3 | 0 |
| v7 fallback on final v6 receipts | 3,380 / 5,780 | 3/3 | 3/3 | 0 |
| v8 raw model | 2,700 / 3,500 | 2/2 | 0/4 | 5 |
| v8 hybrid | 200 / 3,500 | 0/2 | 4/4 | 0 |
| v9 local compiler | 3,500 / 3,500 | 2/2 | 4/4 | 0 |
| v9 verified hybrid | 0 / 3,500 | 0/2 | 4/4 | 0 emitted |

The [final v6 results](data/revenue-rates-results-12-v6.json) include nine answers.
P2 emitted an unsupported amount and Q2 requested the wrong field. On the same
inputs the hybrid captured 66.09% versus zero in the total outage simulation.
The [v7 replay](data/revenue-outage-results-12-v7.json) captured 58.48% both with
the saved responses and in a total outage. The unresolved dated fee accounts for
the remaining USD 2,400.

The [v9 responses](data/revenue-formula-observations-v9.json) all proposed review.
There were zero matching actionable formulas. The [paired comparison](data/revenue-formula-results-v9.json)
lost USD 3,500 versus the compiler and cleared no clean invoices. Eight resolvable
cases were deferred. Successful transport did not imply effective interpretation.
The compiler was developed on these examples, so this test cannot establish
generalization or prove an advantage on new documents.

Keep formula proposals in research. In the hosted SIM candidate, the model only
cross-checks literal evidence. The [assessment policy](../projects/revenue-integrity/src/revenue_integrity/assessment_policy.py)
requires equal terms as well as equal amounts. The server rechecks the stored
invoice version and assessment receipt at proposal, with independent review
and transactional apply. USD research examples have no write path.

### Separate monthly SIM workflow check

The [policy tests](../tests/test_revenue_policy.py) use four manually transcribed
monthly rates from [Schedule A, page 32](https://www.sec.gov/Archives/edgar/vprr/2000/20009176.pdf#page=32).
One new schedule family supplies eight constructed SIM cases with invented
quantities and invoices. The fixture gateway returned the expected citations.
All four discrepancy directions and amounts were correct (35 SIM absolute
value) and all four clean invoices cleared. A separate equal-total mismatch
was withheld. This tests the integrated policy on normalized data, not raw
document extraction, independent customer labels or live provider quality.

## Formula verification v9 | Development replay

On the same twelve v8 cases the independent calculator recovered USD 3,500
of USD 3,500 across six discrepancies. It also cleared both clean invoices
and withheld all four unresolved cases. Zero of eight emitted amounts were
wrong. Earlier rules recovered USD 200. The additional USD 3,300 comes from
extending the supported formulas after seeing the examples. These figures
measure development coverage. The fresh v8 study stays unchanged.

**What can the model add?** The model receives the packet without the billed
amount or labels. It proposes a typed formula with a document ID, complete
quote, rate, threshold and caps. It cannot supply a total or execute code.
The verifier independently resolves signed amendments and compiles the full
clause. Each field must agree before deterministic execution. A disagreement
can prevent an error or cause unnecessary review. A recognized service outage
permits local calculation. An invalid answer never enables that path.

The paired experiment compares the same calculator with and without model
agreement. Record lost and gained discrepancy value, wrong amounts, correctly
cleared clean invoices, required deferrals, exact formula matches and failures.
The compiler already reaches the ceiling here, so this cohort can measure
model disagreement and regressions. It cannot demonstrate incremental recall.
Use new independently labeled families to test error prevention and measure
review effort before proposing a deployment.

The [frozen protocol](data/revenue-formula-freeze-v9.json) and
[local baseline](data/revenue-formula-baseline-v9.json) are separate from
provider receipts. Run `python revenue_formula_study.py` to reproduce the
baseline without credentials. See the [worked example](code-study-revenue-end-to-end.md)
and [verifier](../revenue_formula.py). The final live study is summarized above. No production path has changed.

## Incremental model value v8

**The two added rules recovered USD 810 during outage replay.** The 16 v7 cases
now include 12 correct amounts, including six clean invoices, and four correct
deferrals. Exact value moved from USD 4,360 to 5,170 out of 5,170. These are
development regressions. The [extension](../revenue_extensions.py) accepts
explicitly inclusive travel time and a recurring monthly stipend. Quantity
means final approved hours including travel exactly once. An optional breakdown
must reconcile. The benchmark assumes a full month. A partial-month flag
requires review. Neither this test nor the fallback establishes work actually
performed or authorizes a ledger entry.

### Did the model contribute anything a rule could not?

| Archived evidence | What the comparison showed |
| --- | --- |
| v4 conditional rates | Hybrid captured USD 3,690 versus 1,290 with the narrow baseline. Removing the model check while retaining the deterministic event calculation reproduced all three apparent gains. The raw model emitted three wrong amounts. |
| v5 twelve responses | K1, K2 and L1 gave correctly quoted model suggestions worth USD 3,597.70 beyond strict rules. Broader rules also resolved all three. J3 requested the wrong missing field. |
| v6 three available answers | Strict rules resolved all three. No model gain. Three rate limits and six unattempted calls are excluded from this paired diagnostic. |

The [saved comparison](data/revenue-value-history-v8.json) and
[conditional calculation test](../tests/test_revenue_value.py) separate model
contribution from baseline differences. No unique safe monetary gain was
established in these replays. They do not measure reviewer time saved.

### December 14 paired comparison on complex terms

**The verified hybrid added USD 0 over either rules baseline.** All 12 Nemotron
Free attempts returned verified zero-cost responses, with no retries. The
[observations](data/revenue-value-observations-v8.json) matched the private
ledger and offline replay reproduced the [scores](data/revenue-value-results-v8.json).
The table covers fictional invoices and adapted public clauses.

| Method | Correct | Exact absolute discrepancy / USD 3,500 | Signed sum of correct deltas | Clean resolved | Required deferrals | Wrong outputs / emitted |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Strict rules | 5/12 | 200 (5.71%) | +200 | 0/2 | 4/4 | 0/1 |
| Broader rules | 5/12 | 200 (5.71%) | +200 | 0/2 | 4/4 | 0/1 |
| Raw model | 7/12 | 2,700 (77.14%) | +1,300 | 2/2 | 0/4 | 5/12 |
| Verified hybrid | 5/12 | 200 (5.71%) | +200 | 0/2 | 4/4 | 0/1 |

Positive means underbilled. The six discrepancies net to +USD 500. The model
missed the A2 ceiling, reporting zero instead of -USD 800. It also emitted
unsupported deltas on B3 (+11,375 without daily allocation), C2 (zero despite
conflicting prices), C3 (+150 without renewal evidence) and D3 (+520 despite
competing amendments). The verifier blocked all five. It cleared only D2.

Only C1 (+USD 200) and D1 (correct invoice, zero) met the full citation and
field criteria for reviewer leads beyond both rules baselines. Neither became
a verified output. These leads are identified using withheld labels after
scoring. They do not establish a live reviewer benefit. Retain independent
checks on caps, missing facts and amendments. No billing or deployment change.

### Study design

The [frozen study](data/revenue-value-freeze-v8.json) uses four families from
[five SEC filings](data/revenue-value-sources-v8.json). Short adapted clauses
and fictional invoices test incremental hours above 35 with a ceiling (A),
daily and monthly caps (B), a conditional replacement with contradictory
written and numeric amounts (C, with the second source indexed Z), and
a submission requirement with competing rates (D). The relationship between
filings is constructed. The references apply to these packets only. No claim
of human adjudication, complete agreement coverage or model training novelty.

Both [offline baselines](data/revenue-value-baselines-v8.json) resolved D2
and all four required deferrals. Each captured USD 200 of 3,500 (5.71%),
issued one correct amount and left both clean invoices unresolved.
Six discrepancy cases, two clean controls and four deferrals stay in scope.
B3 lacks the daily split. C2 has conflicting amounts. C3 lacks renewal evidence.
D3 has competing amendments.

The [scorer](../revenue_value.py) measures exact total and signed delta, clean
resolutions, wrong financial outputs, gained and lost cases and quoted model
suggestions missed by both rules engines. For capped charges the stated hourly
rate and the constrained total are checked separately. Suggestions are scored
against withheld references offline. A suggestion alone cannot clear a review.
The current hybrid can veto an amount or validate it, but cannot expand the
strict verifier's supported grammar. Its maximum verified coverage on this
frozen set is therefore USD 200. More coverage would require separately tested
verification of new formulas. Any wrong hybrid output blocks promotion.

Run `python revenue_value.py` for saved evidence. The default
`python revenue_value_study.py` is an offline dry run with empty observations.
The saved Free execution supplies the model results above. The new
SQLite ledger permits 12 unique reservations and stops on provider failure.
No release or deployment is authorized by the score.

## Availability and rate verification v7

**During a simulated total provider outage the new hybrid captured USD 4,360 of
USD 5,170 of fictional discrepancies, with zero incorrect amounts among eight
outputs.** The previous hybrid issued no amounts. The prior rules baseline
still resolved more. Keep this change in evaluation.

| Fresh outage test | Exact discrepancy value | Recall | Clean invoices resolved | Required deferrals | Wrong amounts / emitted |
| --- | ---: | ---: | ---: | ---: | ---: |
| v6 rules | 4,960 | 95.94% | 5/6 | 4/4 | 0/10 |
| v6 hybrid | 0 | 0% | 0/6 | 4/4 | 0/0 |
| v7 hybrid | 4,360 | 84.33% | 4/6 | 4/4 | 0/8 |

The [seven new SEC sources](data/revenue-outage-sources-v7.json) were selected
after freezing the candidate. Six supply paired clean and discrepant invoices.
The seventh includes a minimum charge without aggregate service history. Other
controls remove a price or trigger fact or supply competing amendments.
[Inputs](data/revenue-outage-inputs-v7.json) assume requested services,
satisfied submission requirements, approved quantities, full applicable periods
and correct signed-document metadata. Fictional riders stay inactive at 99 of
100 users. [References](data/revenue-outage-references-v7.json) are conditional,
author-prepared and separate from inputs. This is a small, purposive excerpt
test with simulated timeouts. It cannot establish production reliability,
independently audited prices, live latency or incremental model value.

The [verifier](../revenue_resilient.py) requires an entire supported clause,
consistent written and numeric USD values, a matching unit and one governing
document. Only recognized connection/read timeouts, HTTP 429 or 502–504 enable
local calculation. Missing receipts, malformed output, conflicting claims and
unverified failures never authorize fallback. A confirmed mismatch still goes
to review. The verifier accepts explicit US dollar notation and a narrow list
of fee labels. T1 and T2 mention travel time. X1 and X2 describe a stipend.
These four reviews cost USD 210 and USD 600 in discrepancy coverage and two
clean resolutions. Test separate travel eligibility and stipend recurrence
before supporting either. Do not remove arbitrary parenthetical text.

**Development replay.** Using the same three model answers and three HTTP 429s
from v6, v7 moved from USD 1,200 to 2,410 of 5,780 (20.76% to 41.70%) and
resolved all three clean invoices. M1 accounts for USD 490 and the O1 fallback
for USD 720. Unattempted requests get no credit for absent model output.
Simulating a full outage separately yielded USD 3,380 (58.48%). This includes
R1 and P1. The strict grammar deferred Q1, worth USD 2,400, because the invoice
period index cannot establish calendar applicability. This costs coverage
compared with v6 rules. The pending live continuation uses the original frozen
requests. Preserve the six-slot comparison when reporting the later checkpoint.

[Scorer](../revenue_outage_score.py) · [Frozen protocol](data/revenue-outage-freeze-v7.json) · [Results](data/revenue-outage-results-v7.json).
Run `python revenue_outage_score.py` for the offline replay. All cases remain in
the denominator, including missed discrepancies. Clean invoices are reported
separately. No demo ledger or deployment change.

## Verified rates v6 | Historical six-slot checkpoint

**Keep this candidate in evaluation.** The new verifier recovered all three
previously rejected discrepancies on development replay. OpenRouter then
reported a daily Free limit during the fresh study. Only three responses
are available. Six attempts were consumed, including three HTTP 429s.
The last six requests remain unattempted. Never resend a reserved slot.

| Method | Exact discrepancy value out of USD 5,780 | Weighted recall | Correct clean invoices / 3 | Correct deferrals / 3 | Wrong amounts |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prior rules | 2,620 | 45.33% | 0 | 3 | 0 |
| Revised rules | 4,540 | 78.55% | 2 | 3 | 0 |
| Model, incomplete | 1,690 | 29.24% | 1 | 0 | 0 |
| Prior hybrid, incomplete | 0 | 0% | 0 | 3 | 0 |
| Revised hybrid, incomplete | 1,200 | 20.76% | 0 | 3 | 0 |

Each row uses all scheduled cases. Missing responses earn zero. Only M1,
M2 and N1 returned model answers. The model mislabeled the unit on M2.
The revised hybrid correctly resolved N1, an overcharge of USD 1,200. It
withheld M1 and M2. No clean invoice was cleared by either hybrid.
The deterministic guard resolved the three information or conflict routes
without a model. One emitted hybrid amount cannot establish safety. The
incomplete figures measure coverage so far and cannot establish a general gain.

**Error budget.** M1 (USD 490) uses U.S. Dollars with US$ in parentheses.
R1 (USD 750) includes a parenthetical fee label. Both require review under
the frozen rate grammar. O1 (USD 720) was throttled. P1 and Q1 (USD 2,620
combined) await provider observations. Even perfect answers on remaining
slots would cap hybrid coverage at USD 3,820 / 5,780 (66.09%). Prioritize
these two grammar gaps and provider availability separately. Adding a
rules fallback would constitute a different policy requiring a new test.

**Study design.** The candidate was fixed before selecting six SEC filings
absent from prior project documentation. Three hourly and three monthly
excerpts supply the prices. The [source index](data/revenue-rates-sources-v6.json)
links the filings. [Inputs](data/revenue-rates-inputs-v6.json) and
[conditional references](data/revenue-rates-references-v6.json) assume
authorized work, a full active period and satisfied external prerequisites.
Signatures, amendments, usage and invoices are fictional. Alternate 20%
undercharges with 10% overcharges under an unmet rider. Pair three families
with clean invoices and the others with missing text, unknown trigger and
conflicting replacements. This tests short excerpts with known metadata.
It cannot validate complete agreements, independent labels, model training
novelty or customer savings.

**Replay.** The [protocol](data/revenue-rates-freeze-v6.json) pins sources,
requests and verifier code. Both versions use identical responses. Reproduce
the [six-slot checkpoint](data/revenue-rates-results-6-v6.json) offline with
`from revenue_rates_study import load, score; print(score(load("observations-6")))`.
Use the numbered checkpoint, since the unnumbered files preserve the initial
four-slot stop. After quota recovery, revenue_rates_continue.py reserves only
unused slots in the same ledger. Preserve earlier checkpoints.

**Development regression.** On v5 saved responses the hybrid moved from USD
4,773.70 to USD 6,025.70 out of USD 6,025.70. I1 and J1 required a verified
hourly basis correction. J1 and J2 required written and numeric agreement.
J3 now identifies active_users. The [walkthrough](code-study-revenue-end-to-end.md)
explains the guard. These cases directly informed development.

## Obligation experiment v5

**The hybrid correctly withheld all four unresolved lines, emitted zero incorrect amounts and captured USD 4,773.70 of USD 6,025.70.** The stricter model check lost USD 352 of coverage versus the rules baseline. Keep this candidate in evaluation. The previous study used different sources and a different task mix, so its percentage cannot measure improvement on these cases.

| Approach | Decisions correct | Exact resolved lines | Correct deferrals | Exact absolute value | Weighted recall | Wrong financial outputs |
|---|---:|---:|---:|---:|---:|---:|
| Structured rules | 10/12 | 6/8 | 4/4 | USD 5,125.70 | 85.06% | 0 |
| Nemotron | 11/12 | 8/8 | 3/4 | USD 6,025.70 | 100% | 0 |
| Rules plus model verification | 9/12 | 5/8 | 4/4 | USD 4,773.70 | 79.22% | 0 |

The original score requires the expected action, exact missing-field set, total and signed delta. Wrong amounts, reversals and unresolved discrepancies receive no value credit. Missing references have no fabricated monetary value. Score their routing separately. The model's financial score excludes extracted basis correctness. It labeled I1 and J1 flat despite hourly terms, giving 6/8 correct bases on resolvable cases. All 12 approved Nemotron Free calls returned verified outputs at zero reported cost, with no retries or alternative route.

### Cases and failure attribution

Four SEC exhibits were selected after freezing the candidate. Active service, quantities, document registration and period indices are fictional study facts. Each family had a base invoice 20% low, an invoice 10% high against the applicable price with a fictional 25% increase conditional on 100 active users, and an unresolved case. There were 99 users in I2, J2 and K2, so the existing rate continued. L2 had exactly 100 and the replacement controlled.

| Public excerpt and assumed line | Third case | Outcome |
|---|---|---|
| [I, cash fee](https://www.sec.gov/Archives/edgar/data/1671818/000095017022006709/oncr-ex10_14.htm) at USD 220 for eight hours | Price excerpt removed | All asked for price. I1 was otherwise resolvable but the model basis disagreed. |
| [J, hourly compensation](https://www.sec.gov/Archives/edgar/data/1305773/000130577321000142/ex-101_balldredgeconsultin.htm) at USD 500 for six hours within the weekly limit | Active-user observation omitted | Rules and hybrid requested conditions. Nemotron requested price. J1 and J2 went to review because the money parser rejects a parenthesized numeral even when the written rate agrees. |
| [K, monthly bonus](https://www.sec.gov/Archives/edgar/data/1432133/000117891322001409/exhibit_10-2.htm) at USD 6,659 for one qualifying 2022 month | Two competing active replacements | All withheld amounts and requested review. |
| [L, monthly consulting](https://www.sec.gov/Archives/edgar/data/1539029/000095017023003293/clsd-ex10_1.htm) at USD 8,000 for one full month | Two competing active replacements | All withheld amounts and requested review. |

The signed status, replacement links, omitted fragments and trigger definitions are controlled metadata. No claim is made that the published contracts contain these invented amendments. The candidate consumes structured packets with one scoped line and explicit rate excerpts. It does not discover document completeness, signatures, applicable dates or amendment lineage from PDFs. The four sources were absent from earlier project records. Training exposure is unknown. No correct-invoice control was scheduled in this study. No production effect or release follows.

### What to change next

Test whether a written positive rate and its parenthesized numeric equivalent agree before allowing either, with negative amounts and contradictory words as controls. Keep unit validation independent of invoice arithmetic. Test unit disagreements on fresh agreement families before relaxing a gate. Report wrong basis even when the final number is right.

[Protocol](data/revenue-obligations-freeze-v5.json) · [Inputs](data/revenue-obligations-inputs-v5.json) · [Separate references](data/revenue-obligations-references-v5.json) · [Provider observations](data/revenue-obligations-observations-v5.json) · [Results](data/revenue-obligations-results-v5.json). Run `python revenue_obligations_score.py` offline. The [tests](../tests/test_revenue_obligations.py) check independent arithmetic, record pins, attempt limits and order-independent precedence.

## Commercial fee experiment v4

**On four new agreement families the revised hybrid captured USD 3,690 of USD 6,440 with zero incorrect financial outputs.** The prior hybrid captured USD 2,750 on the same model responses. The gain of USD 940 represents 14.60 percentage points. This comparison uses identical answers for both application versions. The earlier 25% result used different cases.

| Approach | Exact decisions | Exact value | Weighted recall | Wrong amounts or signs | Deferred | Correct controls |
|---|---:|---:|---:|---:|---:|---:|
| Narrow adjacent-unit rules | 6/12 | USD 1,290 | 20.03% | 0 | 6 | 2/4 |
| Nemotron alone | 9/12 | USD 5,093.33 | 79.09% | 3 | 0 | 4/4 |
| Prior hybrid | 3/12 | USD 2,750 | 42.70% | 0 | 9 | 1/4 |
| Frozen hybrid | 9/12 | USD 3,690 | 57.30% | 0 | 3 | 3/4 |

All 12 Nemotron Free requests returned verified answers and reported zero cost. Each was reserved once. The model reversed the three overbilling signs in E2, F2 and H2. The hybrid corrected E2 and F2 through subtraction and deferred H2. Every family has one 20% underbill, a 10% overbill and an exact control, with charges rounded to cents. The exact-value numerator credits only fully correct decisions and signed amounts. Every deferral on a discrepancy loses its full absolute value. Correct controls do not contribute to that denominator.

| SEC exhibit | Fictional verified inputs and expected fee | Hybrid outcome |
|---|---|---|
| [E, hourly consulting](https://www.sec.gov/Archives/edgar/data/1658247/000119312524238120/d850938dex101.htm) | 10 hours at USD 200, total USD 2,000 | 3/3 |
| [F, hourly agreement](https://www.sec.gov/Archives/edgar/data/918541/000119312524167079/d838374dex101.htm) | 10 hours at USD 230, total USD 2,300 | 3/3 |
| [G, listing event](https://www.sec.gov/Archives/edgar/data/93314/000107878215000016/s1a010514_ex10z25.htm) | One month after a qualifying listing, USD 8,000 | 3/3 |
| [H, amended retainer](https://www.sec.gov/Archives/edgar/data/1645460/000095017023058838/cue-ex10_1.htm) | One month with 20 hours, USD 9,166.67 | 0/3 |

### Why H regressed

The token “upon” in “agreed upon services” was treated as a pricing trigger. The review gate withheld the whole family including USD 2,750 in absolute differences. The earlier logic resolved that family. An [exploratory replay](../revenue_retainer_probe.py) recognizes the specific monthly minimum clause and checks supplied hours before using the verified rate. On replay it resolved 12/12 and captured USD 6,440 of USD 6,440 with zero incorrect amounts. This was designed after inspecting H. It must remain separate from the frozen score. Test new retainer families, missing hours, competing clauses and unmet conditions before considering broader use.

### Evidence boundaries and reproduction

The [protocol](data/revenue-commercial-freeze-v4.json) pins the candidate before selection. The four excerpt sources were absent from prior study records. Model training exposure is unknown. These are short, selected USD excerpts. The test assumes active service, supplies the quantity, billing basis and trigger status as verified fictional facts and mirrors those in the visible order. It does not test discovering those facts or the governing document. All cases have a valid amount. The controls test correct bills, not refusal on incomplete agreements. The hybrid requires model corroboration of a deterministic price. The rules baseline accepts a narrower adjacent-unit grammar. Gains cannot be attributed to the model alone. Zero wrong amounts on nine resolutions provides limited evidence.

Read the [inputs](data/revenue-commercial-inputs-v4.json), [separate references](data/revenue-commercial-references-v4.json), [observations](data/revenue-commercial-observations-v4.json) and [frozen scores](data/revenue-commercial-results-v4.json). Run `python revenue_commercial_score.py` and `python revenue_retainer_probe.py` offline. No production billing authority or deployment is granted.

## Prospective fee comparison and authority fixes

**The frozen hybrid captured USD 2,000 of USD 8,000 on new pricing excerpts (25%).** The four fixes reached 100% on the exposed challenge set. Those results answer different questions. Neither establishes customer billing performance.

### What changed on the existing challenges

| Cumulative change | Exact decisions | Exact value out of USD 332 |
|---|---:|---:|
| Original hybrid | 8/12 | 251 |
| X06 request only missing availability | 9/12 | 251 |
| X08 apply the master when the draft has no authority and no executed order exists | 10/12 | 307 |
| X11 remove trailing notes and discard note-only citations | 11/12 | 332 |
| X12 ask for the applicable account price | 12/12 | 332 |

The [candidate](../revenue_authority.py) uses narrow, explicit patterns. Rules alone now pass all 12 authored scenarios. The note-free request is tested locally. The comparison reuses saved outputs, so there was no new X11 model call. The two missing-information fixes improve routing without adding recoverable value.

### New sources and limitations

The [frozen protocol](data/revenue-prospective-freeze-v3.json) predates source selection. Four new SEC exhibits were absent from the preceding project source inventory. Training exposure is unknown. One short excerpt per agreement was selected for explicit USD pricing. Each fictional active month has three variants, USD 1,000 below the stipulated fee, USD 1,000 above it and exactly correct. There are four families, eight discrepancies and four controls. Equal discrepancy values mean exact amount-weighted recall equals discrepancy case recall here.

| Family and source | Stipulated monthly basis | Frozen hybrid |
|---|---|---:|
| [A, dated consulting fee](https://www.sec.gov/Archives/edgar/data/723188/000110465926021651/cbu-20251231xex10d27.htm) | February 2026, USD 25,000 | 0/3 |
| [B, conditional increase](https://www.sec.gov/Archives/edgar/data/2033264/000164117225025823/ex10-3.htm) | February 2025, USD 15,000 before the stipulated offering event | 0/3 |
| [C, consulting period 2](https://www.sec.gov/Archives/edgar/data/1831363/000095017025067003/tern-ex10_1.htm) | April 2025, USD 15,000 base only | 3/3 |
| [D, monthly consulting services](https://www.sec.gov/Archives/edgar/data/1111741/000119312526091651/dynr-ex10_1.htm) | March 2026, USD 20,000 | 0/3 |

B's excerpt ends before the adjustment trigger. The fictional order supplies the negative condition. The excerpt alone cannot resolve precedence. These conditional examples test interpretation of selected terms, with provisional reference totals. They exclude retrieval, independent label review, incomplete packets and production traffic. The signed delta is expected minus issued. Any wrong total or wrong signed delta loses the entire case value. The model-only metric grades financial decisions independently of quotation accuracy.

| Same 12 inputs | Correct | Exact value | Recall | Incorrect financial outputs | Correct controls |
|---|---:|---:|---:|---:|---:|
| Rules only | 0/12 | USD 0 | 0% | 0 | 0/4 |
| Nemotron alone | 7/12 | USD 3,000 | 37.5% | 5 | 4/4 |
| Prior hybrid on same answers | 0/12 | USD 0 | 0% | 0 | 0/4 |
| Frozen hybrid | 3/12 | USD 2,000 | 25% | 0 | 1/4 |
| Exploratory whole-dollar replay | 6/12 | USD 4,000 | 50% | 0 | 2/4 |

A1, C1 and D1 reversed the sign on underbilling. B1 and B2 used the higher amount despite the stated condition. The frozen hybrid recomputed C1 correctly but withheld nine decisions. Its improvement over prior logic came from currency-symbol normalization in the verification path. None of the four domain-specific rules directly solved these new agreements. Zero incorrect financial outputs must be read alongside the review volume.

### Follow-up diagnosis and reproducibility

The separate [whole-dollar experiment](../revenue_currency_diagnostic.py) allowed one cited flat dollar price without decimals and recovered D. It retained exact quotations. Every A invoice quote had extra whitespace and B contained two prices. The next study should test source-offset recovery for whitespace and require complete evidence for price changes. Keep B unresolved until the condition is traceable. Use fresh families with unequal line values and missing-fact controls before considering deployment.

The [runner](../revenue_prospective.py) used 12/12 new Nemotron Free attempts, all verified at zero reported cost, with no paid fallback or retries. Read [inputs](data/revenue-prospective-inputs-v3.json), [references](data/revenue-prospective-references-v3.json), [observations](data/revenue-prospective-observations-v3.json) and [results](data/revenue-prospective-results-v3.json) separately. Run `python revenue_authority_score.py` and `python revenue_currency_diagnostic.py` offline. The latter result was obtained after inspecting the failures and does not supersede the frozen evaluation. No ledger effects or Azure deployment.

## Pricing and commercial terms experiment, December 13, 2026

**On the 12 fictional challenges, hybrid exact amount-weighted recall rose from 30.12% to 75.60%** using the same responses. The numerator is the sum of absolute reference deltas where action, missing fields, expected total and signed delta all match. The denominator includes every discrepancy, even when the system defers. Six challenge lines carry USD 332.00 in absolute differences. X10 and X11 are paired variants, so their USD 25 differences each count in the test and do not represent two real incidents.

| X01-X12 candidate | Correct | Resolvable invoices correct | Exact discrepancy value | Incorrect financial outputs |
|---|---:|---:|---:|---:|
| Earlier rules | 1/12 | 0/8 | USD 0.00 | 0 |
| Earlier hybrid logic on new answers | 7/12 | 5/8 | USD 100.00 | 0 |
| Dated rules | 4/12 | 2/8 | USD 50.00 | 0 |
| Nemotron alone | 7/12 | 5/8 | USD 100.00 | 2 |
| Dated rules and verified calculation | 8/12 | 6/8 | USD 251.00 | 0 |

All 12 new OpenRouter Free attempts returned structured answers on the pinned NVIDIA Nemotron route with zero reported cost. One request per input, no retries or fallback. The earlier hybrid is a retrospective application of the original decision logic to those same outputs. The comparison isolates application logic, without measuring how a different prompt would have behaved. These four constructed families were visible during development. The rating applies to this set only.

### Which changes mattered?

- X04 supplied a USD 800.00 fee and a USD 120.00 applicable credit. The model extracted both but returned USD 788.00. Recalculation gave USD 680.00 and a delta of minus USD 120.00.
- X07 correctly identified seven licenses at USD 52.00 but returned a delta of minus USD 6.00. Calculation against USD 420.00 gave minus USD 56.00.
- X11 lost USD 25.00 of correct coverage. Although the model reached the right decision, it included the untrusted invoice note in its evidence. The guard refused that evidence. X10, the clean counterpart, succeeded. Test separating note text from contractual evidence before inference.
- X08 unnecessarily deferred on a draft discount. X06 requested extra fields. X12 sent the account mismatch to review instead of requesting the applicable price. None changed the ledger.

The net gain is USD 120 + USD 56 - USD 25 = USD 151. The two arithmetic fixes drove the improvement. The literal evidence check still cannot independently establish whether a credit applies, whether a clause governs, or whether the right agreement was selected.

### Historical regression replay

| Same 18 historical inputs | Hybrid correct | Exact discrepancy value of USD 11,890.46 | Recall |
|---|---:|---:|---:|
| Original | 15/18 | USD 153.84 | 1.29% |
| Add effective dates | 16/18 | USD 962.76 | 8.10% |
| Add explicit partial-period prices | 17/18 | USD 11,890.46 | 100% |

D02 supplied two annual prices. Only the matching service and full interval qualify. D04 supplied a specific partial-period total. No date-based fraction was invented. Both cases informed the code, so this is a regression result. Case 07 still lacks the complete missing-field answer. Historical responses lack the new term schema and retain the earlier model fallback. Do not pool this replay with X01-X12.

### Reproduce without a provider

Run `python revenue_pricing_comparison.py` in the project environment. The [comparison](../revenue_pricing_comparison.py) checks pinned [observations](data/revenue-x12-observations-v1.json), preserves the original baseline and scores every scheduled input. [Full results](data/revenue-pricing-results-v2.json) include family counts and misses. [Tests](../tests/test_revenue_pricing.py) reproduce these results and check the request pins, amount guards and attempt limit. The [pricing parser](../revenue_pricing.py) accepts a narrow English grammar and assumes a linked single-line order. The [structured claims check](../revenue_terms.py) uses USD cents and excludes invoice notes. No Azure deployment, commercial qualification or financial write follows from this experiment.

## Matched agreement benchmark v1

**The hybrid got 15/18 decisions right and captured only 1.29% of the discrepancy value.** Two missed lines from one agreement account for USD 11,736.62 of the USD 11,890.46 absolute difference across fictional invoices. Start the next investigation with effective dates and expressly priced partial periods. Optimizing overall accuracy alone could hide both misses.

[Run the benchmark](../revenue_benchmark.py) with `python revenue_benchmark.py` from the project environment. [Inspect the inputs](data/revenue-benchmark-inputs-v1.json), [separate references](data/revenue-benchmark-references-v1.json), [reduced model predictions](data/revenue-benchmark-nemotron-v1.json) and [content pins](data/revenue-benchmark-pins-v1.json). The runner performs no network operations or billing writes.

| Approach | Decision, missing fields and exact amounts | Correctly resolved | Correct deferrals | Absolute discrepancy captured exactly |
|---|---:|---:|---:|---:|
| Rules only | 9/18 | 4/9 | 5/9 | USD 15.84 |
| Model only | 13/18 | 6/9 | 7/9 | USD 148.84 |
| Hybrid | 15/18 | 7/9 | 8/9 | USD 153.84 |

The comparison uses eight public schedule examples and ten signed-record examples across seven source families. Inputs are short pricing paraphrases and fictional order facts. Each candidate faces the same evidence per case. Nine lines have established totals, including three correct invoices and six discrepancies. Nine require clarification or review. A correct decision requires the exact route, missing-field set, total and signed delta in USD cents, including nulls. The value column sums absolute reference deltas for completely correct cases. Zero wrong amounts were produced on this sample. Deferring a resolvable invoice still counts as a failure.

- **Rules only** recognizes explicit adopted monthly per-user rates, quantity and a conflicting unit pattern. It sends unsupported formats to review. This is a narrow text baseline. The 29-case engine study below starts with structured facts and answers a different question.
- **Model only** uses the original Nemotron outputs with reasoning disabled. The two historical pilots had different prompts and policies. Requiring literal evidence as well drops model agreement to 11/18. Rules do not return quotations, so quotation quality is outside the shared metric. A matching substring cannot establish semantic support.
- **Hybrid** accepts direct rule decisions on six inputs. It uses the same saved model outputs on the other 12, withholding fallback amounts without literal evidence or a consistent issued amount and delta. This is an offline routing experiment. The Azure demo has a different model gate. The replay measures neither actual cost savings nor latency.

The hybrid resolved the discounted rate in 05 and routed the conflicting billing units in 06 to review. Both gains came from the schedule subset. It missed the complete missing-field set in 07, deferred on the D02 annual price change and deferred on D04's explicitly priced partial period. All three approaches missed both high-value Denton lines. These outcomes justify testing a date-aware price selector. They do not establish superiority on new families. The rules were authored after exposure to the examples. No randomized customer sample or independent commercial label review exists here.

### Separate challenge set and verification

[12 authored cases](data/revenue-challenge-inputs-v1.json) in four distinct constructed families exercise inclusive rate changes, conditional credits at a strict threshold, executed versus draft orders, conflicting terms, account mismatch and an untrusted invoice note. The [reference file](data/revenue-challenge-references-v1.json) records a rationale for each decision. X10 and X11 must produce the same result despite the note. The rules deferred on all 12, matching only the one required review and resolving 0/8 eligible invoices. Model and hybrid observations were absent in v1. The later pricing experiment above scores the new answers separately. Treat incomplete score rows as pending. Never combine them with the 18 replayed cases or describe these published fixtures as a blind holdout.

[Offline source verification](../revenue_benchmark_replay.py) checks the four pinned schedule PDFs and three signed PDFs, request hashes, input bodies, stored responses and historical component checks against the local archive. Use `rebuild(archive_root)` to compare the returned artifacts in memory. The command-line writer refuses to overwrite existing evidence. Run `python -m pytest tests/test_revenue_benchmark.py tests/test_revenue_report.py` for the portable checks. The [source register](revenue-r7-signed-public-records.md) and [schedule pins](data/revenue-public-schedule-pilot-source-pins-v1.json) retain provenance. The content pins detect drift relative to this checkout. They do not independently authenticate labels.

## Results and engineering decisions

| Business question | Observed evidence | What to do with it |
|---|---|---|
| Which requests belong here? | [Scope pilot](data/revenue-scope-demo-20261118.json) · On 22 matched slots, rules 20/22, Gemini plus local checks 17/22, always review 8/22. Six local blocks, 11/15 correct model answers and one HTTP 429. 26 of 48 slots unrun. | Keep source and completeness checks local. Inspect the two false admissions. This repeated development family cannot establish a general winner. |
| Is agreement accuracy hiding a failure to retrieve evidence? | [CUAD baseline](data/revenue-r7-offline-v1.json) · Always abstain matched 217/276 questions across 85 families but retrieved 0/142 reference spans. | Report answerable recall and exact evidence separately. No submitted spans means precision is undefined. |
| Are errors in meaning or evidence? | [Historical validation](revenue-failure-investigation.md) · 237/288 correct, 28 valid but wrong, 22 rejected citations, one provider failure. Two trials per family. Of the 22 rejections, 19 had a correct raw decision. | Test literal span selection independently. Improving quotes cannot repair the 28 wrong decisions. Avoid treating repeat trials as independent agreements. |
| Can the model handle pricing schedules? | [Public schedules](revenue-public-schedule-pilot.md) · On eight exposed examples Gemini passed 6/8 and Nemotron 4/8 jointly. A post-response guard blocked a Gemini amount supplied on an unresolved case. | Require evidence before accepting amounts. The guard replay is a separate experiment from the hosted workflow. |
| Can it identify governing prices? | [Signed records](revenue-r7-signed-public-records.md) · Nemotron passed 7/10 jointly. Route 8/10, missing fields 10/10, amount including required nulls 8/10, literal quotes 8/10. It calculated 3/5 resolvable examples and withheld amounts on 5/5 unresolved examples. Gemini failed its canary with HTTP 503 and ran 0/10 domain slots. | Investigate D02 annual price precedence, D04 proration and A01 paraphrased evidence separately. There is no two-model ranking here. Public pricing paraphrases and invented invoices leave full-document retrieval untested. |
| Can a correction survive interruption? | [Local HTTP and SQL](data/revenue-walkthrough-observed-v1.json) · One ledger entry, same receipt after restart and duplicate delivery, zero provider calls. [Recorded Azure walkthrough](code-study-revenue-end-to-end.md) · Two fictional corrections, two receipts after replay, missing price withheld. | Require the original receipt on replay. Inspect the database for effects. Any duplicate or unauthorized effect blocks promotion. |

## What the billing rules contribute

[Same 29 constructed scenarios](revenue-r7-offline-evidence.md) across nine groups, including 12 discrepancies, eight benign invoices and nine requiring review. Exact agreement requires the expected amount and reason. Detection requires the correct direction.

| Engine | Exact | Detected | Detected value in SIM minor units | Benign false alarms |
|---|---:|---:|---:|---:|
| Full | 29/29 | 12/12 | 6000/6000 | 0/8 |
| Without amendments and credits | 16/29 | 9/12 | 4500/6000 | 3/8 |
| Always review | 0/29 | 0/12 | 0/6000 | 0/8 |

Removing both features lost 13 exact results. The experiment cannot attribute that loss to one feature alone. These provisional cases test arithmetic and policy against supplied facts. They do not test extraction from unfamiliar documents.

## Operational evidence

The scope pilot recorded domain request p95 of 1.52 seconds and 17 usage rows across 18 attempts including two canaries. Actual Gemini cost is unknown. The signed-record pilot reported zero OpenRouter cost for 11 attempts and a longest domain call of 2.17 seconds. A maximum and a percentile from different experiments cannot establish hosted latency. Human review time, cost per correct end-to-end investigation, customer impact and hosted availability remain unmeasured here.

## Next experiment and feedback loop

1. Freeze previously unseen agreement families with applicable versions, effective dates, usage, credits and independently supported expected totals or reasons to defer. Group all paraphrases and repeated trials together. Retain unresolved and adversarial cases.
2. Run rules and model-assisted extraction against identical inputs and the same billing policy. Use independently known terms as a diagnostic control. The [comparison adapter](../revenue_billing_paths.py) currently limits which adjustments it can represent.
3. Count correctly resolved eligible invoices over **all resolvable invoices**. Keep failures and deferrals in the denominator. Report exact signed delta, false flags on benign invoices, missed required reviews, amount-weighted exact recall, missing results and unauthorized effects separately. Split by family, adjustment and discrepancy direction.
4. Trace the first wrong step. If known terms fail, check policy and reference arithmetic. If only extracted terms fail, inspect selection, effective dates and quotations. If a correct proposal produces the wrong effect, inspect the transaction and receipt. Keep exposed failures as regression cases.
5. Change one component, repeat the matched comparison, then confirm on fresh families. Report gains and regressions alongside latency, reviewer effort and cost. Keep release pending under [#45](https://github.com/Protagonist01/my-production-agentic-systems/issues/45).

## Maintenance

This is a curated synthesis of historical runs. Follow each link for its original protocol. Run `python -m pytest tests/test_revenue_report.py` from the project environment to check aggregate table values against recorded JSON. The public-schedule, signed-record and hosted observations are sourced from narrative reports and require manual review when their studies change.
