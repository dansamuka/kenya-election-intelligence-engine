# Changelog

Dated changes to the poll ledger, the polling model and the automation.

## 2026-12-12 — Audit fixes

- **Sample sizes.** The PDF parser read any "n" before a number as a sample size, so "conducted in 2026" became n=2026, and it missed "sample of 1,500". Four scraped records (three TIFA popularity waves, one Infotrak popularity rating) carried n=2025 or 2026; those values are removed pending review. `backend/extractors/pdf_parser.py` now needs the word "sample" or an explicit "n =", and accepts thousands separators.
- **Review before modelling.** A record now counts as model-eligible only when `model_eligible` is explicitly `true`. The scraper writes `false` on every automated record. The five manually verified records that relied on the old default were set to `true`; the four scraped records were set to `false`. Effect: the model-eligible popularity-rating average, which rested only on the unreviewed scraped Infotrak record, is no longer produced. Presidential vote-intention averages and ranges are unchanged.
- **Poll dates.** The parser now prefers an explicit release date, then the end of fieldwork, then the first explicit full date. The scraped Infotrak November 2026 record, dated 7 November (before its 24–26 November fieldwork), is now dated 1 December 2026, the media-release date.
- **Duplicates.** Scraper de-duplication no longer groups by sample size, so a corrected sample size cannot publish a second copy of a poll.
- **Nairobi date.** "Today" is Nairobi's date everywhere. The future-date checks used UTC, so a poll dated today was dropped by the midnight (21:00 UTC) run.
- **Indicative range.** The range can no longer be narrower than the polls' own sampling error, and the dashboard calls it an indicative range rather than a 95% range.
- **Automation.** `notify-votewatch.yml` is removed: it fired before the refresh finished and duplicated the refresh workflow's notification. `update-polls.yml` is now the single notifier, also runs on edits to `data/polls_data.json`, and runs one at a time. New `tests.yml` runs the tests on every code or data change.
- **Documentation.** The README marks phases 6A–20 as archived and not reproducible from this repository, and this changelog replaces the dated notes at the end of the README.
- Regression tests: `backend/tests/test_audit_fixes.py`.

## 2026-12-02 — Poll ledger review

Corrections found while reviewing VoteWatch, which synchronizes from this ledger:

- **Infotrak, released 13 July 2026** (fieldwork 22–26 June, n=3,000). The
  automated extraction of the release page read Kalonzo Musyoka as 4% (published
  13%), added Ndindi Nyoro at 5% (not in the published list), left out Babu Owino
  (3%), dated the poll 23 July and recorded fieldwork as "22". A reviewed record in
  `data/manual_sources/infotrak_2026-07-13_presidential_preference.json` now
  supersedes it: Ruto 32, Kalonzo 13, Sifuna 12, Matiang'i 12, Gachagua 4, Babu
  Owino 3, Maraga 2, Karua 1, other candidates 1, prefer not to say 3, undecided 18.
- **Infotrak "Mulembe Nation" poll** (29 December 2025, n=600) is a survey of five
  Western counties, not a national poll, and its 31% for Sifuna came from a
  separate "most influential leader" question. It is now recorded as regional
  (`infotrak_2026-01-08_western_kenya_presidential_preference.json`, Ruto's 25%
  only), and national averages take national polls only.
- **TIFA's August and November 2025 waves** were dated 1 August and 1 November,
  before any interview took place, because the chart parser stamps each wave with
  the first of its month. They are now dated at their fieldwork ends (3 September
  and 17 November 2025), in the ledger and in `backend/extractors/pdf_parser.py`.
- **Omitted names.** In the presidential vote-intention averages, a name a poll
  does not list now counts at an equal share of that poll's "other candidates"
  figure (zero where it reports none), split among every name the ledger's
  national polls have published that it does not list. Before, the name was simply
  skipped, so a candidate listed in one poll was averaged as if every other poll
  agreed: Babu Owino stood at 7.0% in the full-history average on a single poll
  and is now 0.4%. `raw_poll_count` still counts the polls that publish the name;
  `imputed_poll_count` counts the others. Popularity ratings are not imputed.
- **Manual review tiers.** When duplicate copies of a poll are deduplicated, every
  `MANUALLY_VERIFIED*` tier now outranks automated extraction; the external tier
  had ranked below `AUTO_ACCEPTED`.

Regression checks for each are in `backend/tests/test_poll_refresh.py`.

## 2026-12-01 — Poll refresh

The Infotrak release reported by NTV and corroborating coverage is recorded in
`data/manual_sources/infotrak_2026-12-01_presidential_preference.json`. It reports
Ruto 37%, Sifuna 29%, Kalonzo 8%, Matiang'i 7%, Gachagua 7%, Nyoro 2%, Karua 1%
and Maraga 0.7%, plus other candidates 0.3%, undecided 7% and no response 1%.
The release date is distinct from the reported 24–26 November fieldwork.

The original pollster report has not been directly reviewed. The observation is
included in the all-published descriptive average and held out of the
model-eligible-only average. Separate opposition-ticket/flagbearer questions and
partial regional press figures are not independent national observations.
