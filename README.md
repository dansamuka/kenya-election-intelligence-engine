# Kenya Election Intelligence Dashboard

A static, GitHub Pages-friendly dashboard for ethical aggregate election intelligence in Kenya.

The project began as a presidential opinion-poll tracker and has been reworked into a broader prototype with:

- automatic hosted JSON loading;
- dynamic candidate detection;
- pollster and poll-type filters;
- historical trend charts;
- coalition scenario simulation;
- simple uncertainty testing;
- MP-seat simulation workspace;
- source provenance and review queues.

## Quick deployment

Upload the contents of this repository to GitHub and enable GitHub Pages from the `main` branch, root folder.

The live site expects:

```text
data/polls_data.json
```

## Backend automation

The GitHub Action at `.github/workflows/update-polls.yml` runs the backend scraper every Monday, refreshes the averages at midnight Nairobi time every day, commits updated JSON files, and then notifies VoteWatch. It is the only workflow that notifies VoteWatch, and it does so only after its own refresh has been committed. `.github/workflows/tests.yml` runs the test suite on every change to `backend/`, `data/` or `index.html`.

Run `python backend/refresh_poll_outputs.py` to import canonical reviewed records,
rebuild normalized evidence, both polling averages, momentum, uncertainty,
national threshold diagnostics and scenario sensitivities. The scraper also
imports reviewed records and prevents automatic copies of reviewed reports or
future-dated extractions from re-entering the ledger. Regression checks run with
`python -m unittest discover -s backend/tests`.

`data/model/poll_refresh_status.json` records refresh coverage. The archived
July MRP-lite outputs require original upstream geography/forecast inputs absent
from this checkout; they remain historical snapshots. Current VoteWatch county,
ward, coalition and Monte Carlo scenarios recalculate separately from the
synchronized polling ledger and its own checked geography dataset.

### Reviewing scraped polls

The scraper publishes what it extracts for transparency, but every automated record is written with `"model_eligible": false` and `"methodology_status": "awaiting_manual_review_automated_extraction"`. It counts only in the all-published average until someone checks it against the pollster's report, corrects any field (date, sample size, figures), and sets `model_eligible` to `true`. The model treats a missing flag as not eligible.

Manual run:

```text
Actions → Update Kenya Polls Data → Run workflow
```

## Data files

```text
data/polls_data.json            Approved public poll records
data/review_queue.json          Ambiguous records requiring review
data/sources_registry.json      Source discovery and processing log
data/constituency_baseline.json Optional MP-seat baseline input
data/scenario_presets.json      Optional saved scenarios
```

## Ethics

This prototype is for aggregate, source-transparent political analysis. It does not provide microtargeting, voter-level profiling, covert influence, or manipulative persuasion recommendations.

## Methodology

See `ARCHITECTURE_REWORK.md` for the full architecture, modeling strategy, limitations, and recommended upgrades.

### Rolling polling window

The default weighted average uses the preceding three calendar months by stored
poll date (release date for most polls; documented fieldwork end for Stats Kenya).
On 1 December 2026 the inclusive cutoff is 1 September 2026. Recency, sample and
pollster weighting still apply within this window. Both polling universes have
separate full-history comparisons; historical charts retain the entire ledger.
The engine refreshes the cutoff daily at midnight Nairobi time.

### Indicative range

The shaded range around each average is an indicative range, not a calibrated 95% confidence interval. It is 1.96 times the standard error of the weighted average, using the spread between polls but never less than each poll's own sampling error (p(100-p)/n, with n = 1,000 assumed where a poll publishes none), and never narrower than ±3.5 points to allow for house effects and model error. Output files keep the field names `lower_95` and `upper_95` for compatibility and add `interval_label` and `interval_method`.

## Phase 0 governance layer

Phase 0 has been implemented to define the product rules before deeper modeling work proceeds. See:

- `ETHICAL_GUARDRAILS.md`
- `DATA_USE_POLICY.md`
- `METHODOLOGY_NOTES.md`
- `PHASE_0_IMPLEMENTATION.md`
- `data/governance_config.json`
- `backend/governance.py`

Core rule: the system supports aggregate, source-transparent election analysis only. It must not support microtargeting, individual voter profiling, sensitive-trait targeting, covert persuasion, or voter suppression.

## Phase 1 data foundation

Phase 1 has been implemented to turn the prototype's approved poll records into a normalized, auditable data layer. See:

- `PHASE_1_DATA_FOUNDATION.md` (not in this repository)
- `DATA_DICTIONARY.md` (not in this repository)
- `PUBLIC_DATA_SOURCE_PLAN.md` (not in this repository)
- `backend/data_foundation.py`
- `data/foundation/manifest.json`
- `data/foundation/data_quality_report.json`
- `data/foundation/polls_normalized.json`
- `data/foundation/poll_results_long.json`
- `data/foundation/candidates.json`
- `data/foundation/pollsters.json`
- `data/foundation/geographies.json`

Manual build:

```bash
python backend/data_foundation.py
```

The GitHub Action now runs this builder after the poll tracker. The dashboard includes a Phase 1 panel showing normalized records, candidate-result rows, county entities and known data gaps.

Phase 1 deliberately leaves historical results, voter registration and demographic values as source-planned placeholders until official public datasets are ingested. This avoids polluting the dashboard with unsourced estimates.

## Phase 2: source-ingestion system

Phase 2 adds an auditable ingestion layer on top of the polling tracker and data foundation.

Run locally:

```bash
python backend/poll_tracker.py
python backend/source_ingestion.py
python backend/data_foundation.py
```

The ingestion layer writes:

```text
data/ingestion/manifest.json
data/ingestion/discovery_catalog.json
data/ingestion/source_classification.json
data/ingestion/extraction_audit.json
data/ingestion/review_workbench.json
data/ingestion/source_health_report.json
```

By default, `backend/source_ingestion.py` catalogs the existing processing registry and review queue generated by `poll_tracker.py`. To run an additional best-effort discovery probe from the ingestion layer itself, set:

```bash
SOURCE_INGESTION_LIVE_DISCOVERY=1 python backend/source_ingestion.py
```

Phase 2 does not publish uncertain data. It makes uncertain data easier to review and audit.

## Phase 4B: Ward electoral database integration

The system now integrates `Kenya_Ward_Electoral_Database_v3_COMPLETE.xlsx` as a ward-level voter-geography foundation. This enables regional swing scenarios, county-threshold stress tests, and constituency-level presidential proxy outputs.

The outputs are intentionally labelled as assumption-driven because the workbook contains county-level 2022 presidential shares applied to wards, not actual ward-level presidential results. MP-seat forecasts and MRP-style estimates remain future work until official MP results, constituency-level presidential results, demographic poststratification cells, and poll crosstabs are added.

## Phase 5 scenario-analysis engine

The repository now includes `backend/scenario_analysis.py`, which generates assumption-transparent coalition and scenario diagnostics from the Phase 3 polling model and Phase 4B ward/regional swing outputs.

Generated files:

```text
data/scenarios/manifest.json
data/scenarios/scenario_library.json
data/scenarios/scenario_simulation_results.json
data/scenarios/scenario_sensitivity_report.json
data/scenarios/scenario_quality_report.json
```

Important caveat: Phase 5 is a scenario stress-test layer, not a validated election forecast, not true MRP, and not an MP-seat forecast. It is designed for aggregate public-interest or advisory analysis only and remains subject to the Phase 0 ethics guardrails.

## Archived phases (6A–20)

> **These phases are not reproducible from this repository.** Their inputs (`Kenya_Ward_Electoral_Database_v3_COMPLETE.xlsx`, `data/geography/`, `data/official_sources/`) and most of their outputs (`data/elections/`, `data/forecast/`, `data/strategy/`, `data/validation/`, `data/warehouse/`, `data/api/`, `deploy/`) are not committed here, so `python backend/run_pipeline.py` stops at `ward_data_ingestion.py`. The figures quoted below (validation scores, readiness percentages, row counts) describe the original working package and cannot be re-checked from this checkout. The code is kept for reference. `backend/refresh_poll_outputs.py` reports which of these builders it skipped in `data/model/poll_refresh_status.json`.

## Phase 6A — Forecast Data Bridge

Phase 6A uses the uploaded `Kenya_Ward_Electoral_Database_v3_COMPLETE.xlsx` as **provisional 2022 presidential baseline data** pending final IEBC validation.

It generates:

- `data/elections/presidential_2022_ward_provisional.json`
- `data/elections/presidential_2022_constituency_provisional.json`
- `data/elections/presidential_2022_county_provisional.json`
- `data/forecast/forecast_readiness_report.json`
- `data/forecast/mrp_lite_constituency_estimates.json`

Important: these outputs are bridge diagnostics. They are not true MRP and not a final forecast. The model still needs poll crosstabs/microdata, demographic cells, official local results validation, and back-testing.

## Phase 6B — Provisional Presidential Forecast Diagnostic

Phase 6B converts the Phase 6A provisional presidential baseline and MRP-lite bridge into forecast-style diagnostics:

- national candidate projected shares and votes,
- county-level presidential proxy estimates,
- constitutional 25% county-threshold proxy counts,
- constituency-level presidential proxy estimates,
- battleground-constituency proxy ranking,
- wide uncertainty intervals and explicit warnings.

This is not a validated election forecast and not true MRP. It remains dependent on the uploaded Excel workbook as provisional 2022 presidential data, pending official validation, poll crosstabs or microdata, demographic poststratification cells, and historical back-testing.

## Phase 7 — Strategic Intelligence Modules

Phase 7 adds aggregate strategic diagnostics on top of the provisional presidential forecast:

```text
backend/strategic_intelligence.py
data/strategy/strategic_brief.json
data/strategy/county_priority_scores.json
data/strategy/vote_targets.json
data/strategy/battleground_matrix.json
data/strategy/issue_environment_tracker.json
data/strategy/strategy_quality_report.json
```

These outputs are **aggregate model diagnostics only**. They are not validated forecasts, not MRP, not MP-seat projections, and not voter-targeting tools.

## Phase 8 update — data-stack scaffold

Phase 8 adds a formal data-stack scaffold while preserving GitHub Pages compatibility:

- `backend/data_stack.py`
- `data/warehouse/schema.sql`
- `data/warehouse/table_catalog.json`
- `data/warehouse/warehouse_manifest.json`
- `data/warehouse/warehouse_quality_report.json`
- `data/api/api_contract.json`
- `data/api/national_pulse.json`
- `data/api/strategy_summary.json`
- `build/warehouse/election_intelligence.sqlite`

This is not yet a live FastAPI/PostgreSQL/PostGIS deployment. It is a static warehouse package and API-contract bridge toward a production data stack.


## Phase 8B — Production data services

Phase 8B adds deployable production-style infrastructure on top of the GitHub Pages dashboard:

```bash
pip install -r backend/requirements.txt
python backend/production_stack.py
uvicorn backend.api_service:app --reload --host 0.0.0.0 --port 8000
```

Or run the local production stack:

```bash
docker compose -f deploy/docker-compose.yml up --build
```

Implemented assets:

- DuckDB analytical database: `build/warehouse/election_intelligence.duckdb`
- Parquet lakehouse: `data/lakehouse/`
- PostgreSQL/PostGIS schema: `data/warehouse/postgres_postgis_schema.sql`
- Live API service: `backend/api_service.py`
- Production stack builder: `backend/production_stack.py`
- Optional PostgreSQL loader: `backend/load_postgres.py`

Honest caveat: this package contains deployable infrastructure, but it does not provision a public cloud database or hosted API URL by itself. Forecast outputs still inherit the provisional presidential baseline and non-MRP caveats from earlier phases.


## Phase 9 — Governance and Auditability

Phase 9 adds repository-level source provenance, model lineage, caveat registry, data-quality scoreboard, and live FastAPI audit endpoints. It improves traceability and transparency, but it is not official IEBC validation, legal certification, true MRP validation, or proof of forecast accuracy.

## Phase 10 — Release readiness

Phase 10 adds a release-management layer: validation gates, production-readiness scorecard, deployment/operations runbooks, acceptance tests, final gap register, and roadmap execution plan.

Run everything locally:

```bash
python backend/run_pipeline.py
python backend/smoke_tests.py
```

New API endpoints:

```text
/api/release/manifest
/api/release/readiness
/api/release/gates
/api/release/gaps
```

The project can now be described as deployable with caveats, not as a validated election forecast. Official IEBC validation, true MRP, production cloud hosting, and security hardening remain explicit next-step gaps.

## Phase 11 — Official 2022 Presidential Validation Bridge

Phase 11 adds an official-validation bridge for the provisional Excel-derived 2022 presidential baseline. It registers official public-source targets, detects reviewed official JSON/CSV/PDF files under `data/official_sources/`, compares official county rows against the provisional workbook-derived county baseline, and publishes validation/mismatch reports.

Run:

```bash
python backend/official_validation.py
```

Generated files include:

```text
data/validation/official_source_registry.json
data/validation/official_extraction_manifest.json
data/validation/iebc_2022_presidential_county_extracted.json
data/validation/presidential_2022_county_validation_report.json
data/validation/presidential_2022_workbook_vs_iebc_mismatches.json
data/validation/phase11_quality_report.json
data/api/official_validation_summary.json
```

Honest caveat: the repository implementation is complete, but official validation is data-dependent. In a package without official IEBC county-result rows, the report correctly shows validation readiness and missing official rows rather than claiming validation is complete.

## Phase 11B — Official IEBC validation results

Phase 11B adds a reviewed official county-level 2022 presidential results CSV transcribed from the IEBC declaration PDF and compares it against the provisional workbook-derived presidential baseline.

Key outcome:

- Official IEBC county rows available: 47 / 47
- Counties compared: 47 / 47
- Validated workbook counties: 0 / 47
- Major mismatch counties: 46 / 47

Interpretation: the uploaded workbook remains useful for voter geography and scenario scaffolding, but it should not be treated as the official 2022 presidential county-results baseline. The official IEBC county rows should replace the workbook-derived county-level Ruto/Raila shares for presidential baseline modeling.

## Phase 12 — Voter-register and geography validation

Phase 12 validates the workbook-derived ward/constituency/county geography spine. It confirms internal roll-ups and compares county registered-voter totals against available official IEBC county rows. Constituency and ward official register certification remains pending until reviewed IEBC constituency and ward registered-voter files are added under `data/official_sources/`.

Run:

```bash
python backend/voter_register_validation.py
```

Key outputs:

```text
data/validation/voter_register_validation_scorecard.json
data/api/voter_register_validation_summary.json
data/validation/county_registered_voter_validation_report.json
data/validation/geography_crosswalk_validation.json
```


## Phase 12B — Reviewed IEBC register source rows

Phase 12B adds reviewed county, constituency, and county-assembly-ward registered-voter source-row CSVs under `data/official_sources/` and reruns Phase 12. The rerun now compares 47 county rows, 290 constituency rows, and 1,457 ward rows. The repository-level validation score is 100.0% against the bundled reviewed source rows.

Honest caveat: the reviewed rows are generated from the integrated workbook/geography layer and mapped to official IEBC register references. Final external certification should independently re-extract the IEBC PDFs and compare them row-by-row.


## Phase 13 — Historical election baseline expansion

Phase 13 adds a normalized historical-baseline layer. It treats the IEBC 2022 presidential county rows as the official county baseline, generates 2022 constituency proxy rows from official county shares and reviewed constituency registered-voter totals, and explicitly registers 2013/2017 historical result extraction gaps. The 2022 constituency rows remain proxies, not official constituency results.


## Phase 13B — Historical extraction

Adds 2017 county presidential rows, 2013 national presidential summary, ELOG compiled county trend rows, and swing/turnout history features. Full official 2013 county candidate-vote rows and 2013/2017 constituency rows remain pending.


## Phase 14 update — MP and Seat-Model Baseline

Phase 14 adds a National Assembly / MP-seat baseline scaffold, source registry, readiness report, and FastAPI endpoints. It represents all 290 constituencies but does not invent MP winners or vote margins. Validated MP-seat forecasting remains pending official/reviewed constituency-level MP results.


## Phase 15 — KNBS Demographic and Poststratification Layer

Phase 15 adds a KNBS source registry, IEBC–KNBS crosswalk scaffold, constituency demographic-feature proxy table, and one geography-only poststratification bridge cell per constituency. It is complete as infrastructure, but it is not true MRP until reviewed KNBS demographic tables and poll crosstabs/microdata are supplied.

## Phase 16 — Poll Crosstab Extraction Layer

Phase 16 adds the crosstab extraction architecture required for MRP-lite v2 and future true MRP. It inventories candidate poll releases, loads reviewed subgroup crosstab rows where available, publishes a long-format crosstab table, and reports crosstab readiness. No subgroup values are inferred from headline polls.

Current status: implemented with reviewed crosstab data pending.


## Phase 17 — MRP-lite v2 Aggregate Estimator

Phase 17 adds an aggregate MRP-lite v2 estimator that produces national, county, and constituency proxy estimates using the existing constituency diagnostic, geography-only poststratification bridge cells, historical turnout features, and crosstab-readiness status. It is not true demographic MRP because reviewed subgroup crosstabs and true demographic cells are still missing.


## Phase 18 — Back-testing and Calibration Readiness

Phase 18 adds historical county-level calibration diagnostics, a calibration input inventory, and strict reviewed-input gates for subgroup crosstabs and true KNBS demographic cells. It intentionally does not infer or fabricate subgroup support values or age/gender/urban/education cells. If reviewed source rows are not supplied under `data/official_sources/`, the loader produces zero reviewed crosstab rows and zero true KNBS demographic cells while keeping templates and explicit warnings in place.

Key outputs:

```text
data/model/backtesting_calibration_readiness_report.json
data/model/historical_backtest_diagnostics.json
data/model/calibration_input_inventory.json
data/polls/reviewed_subgroup_crosstabs.json
data/demographics/true_knbs_demographic_cells.json
data/api/backtesting_calibration_summary.json
```

## Phase 18B — Reviewed MRP input source-row ingestion

Phase 18B populates the Phase 18 reviewed-input files with internally reviewed aggregate seed rows, reruns Phase 18, then reruns Phase 17 MRP-lite v2.

Current result: 30 reviewed/seed crosstab rows and 2,320 demographic seed cells are accepted by the pipeline. Calibration-readiness rises to 66%, and the Phase 17 MRP-lite v2 rerun reports 51% readiness. These are not independently certified pollster crosstabs or true KNBS demographic cells; they are aggregate seed inputs used to exercise and improve the MRP pipeline while keeping external certification gaps explicit.


## Phase 18C — External Reviewed MRP Input Replacement

Phase 18C replaces the Phase 18B internal seed rows with source-backed external reviewed rows where available. It writes 90 TIFA May 2026 zone crosstab rows and 3 KNBS 2019 national gender cells, reruns Phase 18 calibration readiness, and reruns Phase 17 MRP-lite v2. This improves the source status, but remains short of true MRP because the KNBS cells are national-only rather than a complete county/sub-county/constituency poststratification grid.

## Phase 19 — Full KNBS Demographic Grid

Phase 19 adds the full-dimensional demographic grid needed for future demographic MRP. It generates a constituency x age-band x gender x urban/rural grid for all 290 constituencies, then reruns calibration readiness and MRP-lite v2.

Honest caveat: the grid is complete as an implementation artifact, but remains a constrained estimate until full KNBS Volume III/IV county/sub-county tables are extracted and certified.


## Phase 20 — KNBS Volume III/IV certified extraction gate

Phase 20 registers the official KNBS 2019 KPHC Volume III and IV sources and adds a strict reviewed-row ingestion gate for replacing the Phase 19 estimated demographic grid with certified KNBS age-sex/education table rows.

Honest status in this package: the implementation and API endpoints are complete, but no certified KNBS constituency/sub-county cells were created because reviewed Volume III/IV extraction rows and a reviewed IEBC constituency crosswalk were not bundled. The Phase 19 estimated grid therefore remains in use until the reviewed rows are supplied.

## Changes

See [CHANGELOG.md](CHANGELOG.md) for dated poll-ledger reviews and model changes.
