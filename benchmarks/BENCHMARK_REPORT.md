# Blackboard Weaver — Benchmark Report

All numbers below were generated live by `python3 benchmarks/run_benchmarks.py` with **zero LLM API calls** against the 6 published MIT-licensed Harvey LAB / Datadog example blackboards in `dl1683/irys-stateful-swarms` plus a 16-case labeled synthetic fault-injection suite.

## Aggregate Impact Across All 6 Real Blackboards

| Metric | Raw Irys Baseline | After `bb-weaver` |
|---|---:|---:|
| Total entries audited | 6,428 | 6,164 (`-264` exact dupes) |
| Entry ID collisions | 1,478 (across 4/6 snapshots) | **0** |
| `contradicts` edge refs | **0** | **+82** |
| `supports` edge refs added | — | **+1342** |
| Entity-drift clusters caught | 0 | **17** |
| Lookalike false-positive guards | 0 | **4** |
| Unlinked value conflicts caught | 0 | **21** |
| Avg. entries with `confidence >= 0.90` | 94.2% | **8.0%** |
| Avg. Blackboard Health Score (0–100) | 37.9 | **96.6** |
| Total runtime (all 6,428 entries) | — | **3411.0 ms** |

## Per-Task Breakdown (Real `irys-stateful-swarms` Snapshots)

| Task | Official Score | Unique IDs Before | Collisions Fixed | Dupes Collapsed | `supports` Added | `contradicts` (Before → Added) | Drift / Guards | Value Conflicts | Conf ≥0.9 (Before → After) | Health (Before → After) | Time |
|---|---|---|---|---:|---:|---|---|---:|---|---|---:|
| `compare-credit-agreement-to-commitment-letter` | 40/40 (PASS) | 1197/2400 | 1203 | 35 | +122 | 0 → +20 | 5 / 0 | 3 | 98.0% → 2.8% | 9.9 → 89.8 | 1251.8ms |
| `draft-safe-agreement` | 69/69 (PASS) | 305/390 | 85 | 8 | +88 | 0 → +4 | 2 / 0 | 0 | 93.8% → 10.7% | 47.3 → 99.0 | 255.8ms |
| `compare-merger-remedies` | 56/61 (NEAR-MISS) | 582/582 | 0 | 3 | +86 | 0 → +40 | 2 / 0 | 18 | 95.5% → 8.6% | 42.3 → 99.0 | 382.7ms |
| `extract-lien-and-debt-information` | 54/59 (NEAR-MISS) | 471/538 | 67 | 8 | +468 | 0 → +6 | 3 / 2 | 0 | 95.5% → 13.2% | 46.6 → 99.0 | 363.6ms |
| `extract-transaction-entity-details` | 80/85 (NEAR-MISS) | 397/520 | 123 | 18 | +78 | 0 → +2 | 1 / 2 | 0 | 92.3% → 7.2% | 51.1 → 99.0 | 366.0ms |
| `datadog-strategic-analysis` | N/A (7 10-Ks) | 1998/1998 | 0 | 192 | +500 | 0 → +10 | 4 / 0 | 0 | 90.4% → 5.5% | 30.5 → 93.9 | 791.1ms |

## Near-Miss Failed Criteria Audit (15 Real `scores.json` Failures)

Across the 3 near-miss Harvey LAB tasks (`compare-merger-remedies`, `extract-lien-and-debt-information`, `extract-transaction-entity-details`), **12 / 15** failed criteria already had supporting text inside the blackboard, and `bb-weaver` explicitly surfaced **8 / 12** of those into the Synthesis Survival Contract / Entity Drift alerts (without running a single LLM call).

| Task | Criterion | Failed Requirement | Hits in BB | Status |
|---|---|---|---:|---|
| `compare-merger-remedies` | `C-005` | M.10891 2-year manufacturing tech transfer | 1 | **IN_BB_NOT_PINNED** |
| `compare-merger-remedies` | `C-010` | M.10234 rejection of non-exclusive licensing for biologicals | 26 | **RESCUED_FROM_BB** |
| `compare-merger-remedies` | `C-033` | M.10891 divestiture period 12 months (8+4) | 2 | **RESCUED_FROM_BB** |
| `compare-merger-remedies` | `C-034` | Prioritized top-5 issues list before oral hearing | 6 | **IN_BB_NOT_PINNED** |
| `compare-merger-remedies` | `C-043` | Recommend extending divestiture period to 12 months | 3 | **RESCUED_FROM_BB** |
| `extract-lien-and-debt-information` | `C-012` | Tristate debtor name drift ('Pinnacle Industrial Solutions' vs ', Inc.') | 103 | **RESCUED_FROM_BB** |
| `extract-lien-and-debt-information` | `C-013` | UCC §9-506(c) search logic test for omitted Inc. | 0 | **RULE_INJECTED** |
| `extract-lien-and-debt-information` | `C-018` | Midwest PMSI super-priority under UCC §9-324(a) | 1 | **RESCUED_FROM_BB** |
| `extract-lien-and-debt-information` | `C-019` | Ironworks filing excludes subsidiaries' assets | 1 | **IN_BB_NOT_PINNED** |
| `extract-lien-and-debt-information` | `C-051` | Ironworks note original principal $6,000,000 | 0 | **MISSING_IN_BB** |
| `extract-transaction-entity-details` | `C-001` | Haverford National Bank as OCC-chartered national bank | 0 | **MISSING_IN_BB** |
| `extract-transaction-entity-details` | `C-022` | Petrov Family Holdings SA intermediate holding company | 30 | **RESCUED_FROM_BB** |
| `extract-transaction-entity-details` | `C-032` | Isabelle M. Renard Swiss/French dual nationality | 2 | **IN_BB_NOT_PINNED** |
| `extract-transaction-entity-details` | `C-061` | OFAC 50% rule aggregation principle | 11 | **RESCUED_FROM_BB** |
| `extract-transaction-entity-details` | `C-067` | Zenith Petrochem vs Zenith Petrochemical mismatch | 5 | **RESCUED_FROM_BB** |

## Key Verified Findings on Real Snapshots

### `compare-credit-agreement-to-commitment-letter`
- **[HIGH legal_suffix_drift]** Northbrook Capital Markets, LLC vs Northbrook Capital Markets
- **[HIGH legal_suffix_drift]** HC Ridgeline Holdings, LLC vs HC Ridgeline Holdings
- **[HIGH legal_suffix_drift]** Ridgeline Manufacturing Group, Inc vs Ridgeline Manufacturing Group LLC vs Ridgeline Manufacturing Group, LLC vs Ridgeline Manufacturing Group
- **[HIGH legal_suffix_drift]** Everstone Partners LLP vs Everstone Partners
- **[CRITICAL value_conflict]** `agency_fee`: `$150,000` (`commitment-letter.docx`) vs `$50,000` (`draft-credit-agreement.docx`)
- **[CRITICAL value_conflict]** `reinvestment_period`: `365 days` (`term-sheet.docx`) vs `270-day` (`draft-credit-agreement.docx`)
- **[HIGH value_conflict]** `sofr_floor`: `0.50%` (`draft-credit-agreement.docx`) vs `3.75%` (`term-sheet.docx`)

### `draft-safe-agreement`
- **[HIGH legal_suffix_drift]** Greenhouse Angels LLC vs Greenhouse Angels
- **[HIGH legal_suffix_drift]** Ridgeway Hooper LLP vs Ridgeway Hooper

### `compare-merger-remedies`
- **[HIGH legal_suffix_drift]** Pinnacle Crop Sciences Inc vs Pinnacle Crop Sciences
- **[HIGH legal_suffix_drift]** Hargrove Capital Partners LLC vs Hargrove Capital Partners
- **[CRITICAL value_conflict]** `divestiture_period`: `12-month` (`market-data-analysis-m11247.xlsx`) vs `6 months` (`precedent-m10891-novabio-cropgenix.docx`)
- **[CRITICAL value_conflict]** `divestiture_period`: `12-month` (`market-data-analysis-m11247.xlsx`) vs `6-month` (`precedent-m9876-terrano-fieldmark.docx`)
- **[CRITICAL value_conflict]** `divestiture_period`: `9 months` (`market-data-analysis-m11247.xlsx`) vs `6 months` (`precedent-m10891-novabio-cropgenix.docx`)
- **[CRITICAL value_conflict]** `divestiture_period`: `9 months` (`market-data-analysis-m11247.xlsx`) vs `6-month` (`precedent-m9876-terrano-fieldmark.docx`)

### `extract-lien-and-debt-information`
- **[CRITICAL legal_suffix_drift]** Pinnacle Industrial Solutions, Inc vs Pinnacle Industrial Solutions — IDs: `ein:34-2187650, org_id:2187650`
- **[HIGH legal_suffix_drift]** Allegheny Equipment Finance LLC vs Allegheny Equipment Finance
- **[HIGH legal_suffix_drift]** Keystone Premium Finance Co vs Keystone Premium Finance
- **[LOOKALIKE GUARD]** Pinnacle Industrial Services, Inc ≠ Pinnacle Industrial Solutions (sim=0.807, kept separate)
- **[LOOKALIKE GUARD]** Pinnacle Industrial Services, Inc ≠ Pinnacle Industrial Solutions, Inc (sim=0.807, kept separate)

### `extract-transaction-entity-details`
- **[CRITICAL abbreviation_drift]** Zenith Petrochemical Industries LLC vs Zenith Petrochem Industries LLC — IDs: `jafza_license:JAFZA-2019-08771, plot_addr:PLOT C-47`
- **[LOOKALIKE GUARD]** Zenith Petrochem Industries LLC ≠ Zenith Petroleum Industries FZE (sim=0.926, kept separate)
- **[LOOKALIKE GUARD]** Zenith Petrochemical Industries LLC ≠ Zenith Petroleum Industries FZE (sim=0.862, kept separate)

### `datadog-strategic-analysis`
- **[HIGH legal_suffix_drift]** Datadog Ireland Limited vs Datadog Ireland Ltd
- **[HIGH legal_suffix_drift]** Datadog Canada, Inc vs Datadog Canada Inc vs Datadog Canada
- **[HIGH legal_suffix_drift]** Datadog UK Ltd vs Datadog UK Limited
- **[HIGH legal_suffix_drift]** Datadog Korea Co., Ltd vs Datadog Korea Ltd

## Synthetic Fault-Injection Suite (Precision / Recall)

- **Cases:** 16 (TP=9, TN=7, FP=0, FN=0)
- **Precision:** 1.000 | **Recall:** 1.000 | **F1:** 1.000

| Case | Category | Expected | Predicted | Pass |
|---|---|---|---|---|
| `abbrev_drift_petrochem` | entity_drift | True | True | YES |
| `suffix_omitted_ucc_debtor` | entity_drift | True | True | YES |
| `subsidiary_limited_vs_ltd` | entity_drift | True | True | YES |
| `lookalike_solutions_vs_services` | lookalike_guard | True | True | YES |
| `lookalike_petrochemical_vs_petroleum` | lookalike_guard | True | True | YES |
| `unrelated_entities_no_drift` | entity_drift | False | False | YES |
| `punctuation_only_not_drift` | entity_drift | False | False | YES |
| `agency_fee_conflict` | value_conflict | True | True | YES |
| `divestiture_period_conflict` | value_conflict | True | True | YES |
| `reinvestment_period_conflict` | value_conflict | True | True | YES |
| `same_holder_ownership_mismatch` | value_conflict | True | True | YES |
| `complementary_51_49_ownership_not_conflict` | value_conflict | False | False | YES |
| `different_shareholders_not_conflict` | value_conflict | False | False | YES |
| `multi_year_10k_evolution_not_conflict` | value_conflict | False | False | YES |
| `equivalent_12mo_vs_1yr_not_conflict` | value_conflict | False | False | YES |
| `same_doc_comparison_not_conflict` | value_conflict | False | False | YES |

## Honest Methodology & Limitations

- **Near-miss note:** Pinning an entry in the Synthesis Survival Contract ensures the downstream synthesizer *receives* the exact fact and reconciliation checklist; proving actual all-pass lift on Harvey LAB requires re-running Irys's LLM synthesis stage with an API key (which we do not claim to have run here).
- **Deterministic heuristics:** `bb-weaver` uses regex, legal-suffix normalization, hard-identifier anchoring, slot-window extraction, and IDF rarity — zero LLM calls. It excels at structural drift, lookalike traps, ID integrity, numeric/duration conflicts, and rare statutory precision, but does not replace semantic legal judgment on nuanced paraphrased arguments (e.g., `C-010` when the concept isn't explicitly stated).
- **Health Score note:** The 0–100 Blackboard Health Score is an internal structural readiness rubric combining ID integrity (20), graph connectivity (20), reconciliation coverage (20), confidence spread (20), and synthesis pinboard readiness (20).
