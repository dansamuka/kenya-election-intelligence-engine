"""Regression checks for reviewed evidence and its calculation boundaries."""
import json
import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from reviewed_polls import load_reviewed_records, merge_reviewed_records
from polling_model import build_polling_average, normalize_poll_record
from constituency_model import national_presidential_model
from poll_tracker import dedupe_poll_records


class PollRefreshTests(unittest.TestCase):
    def setUp(self):
        self.poll = next(r for r in load_reviewed_records() if r["pollster"] == "Infotrak Research" and r["date"] == "2026-12-01")

    def test_complete_breakdown_and_distinct_dates(self):
        self.assertAlmostEqual(sum(self.poll["figures"].values()) + sum(self.poll["response_categories"].values()), 100)
        self.assertEqual(self.poll["methodology"]["fieldwork_end"], "2026-11-26")
        self.assertEqual(self.poll["release_date"], "2026-12-01")

    def test_held_poll_only_affects_all_published_average(self):
        base = dict(self.poll, date="2026-11-12", source_url="reviewed-baseline", model_eligible=True, figures={"William Ruto":31})
        strict = build_polling_average([base, self.poll], as_of=datetime(2026,12,1))
        all_polls = build_polling_average([base, self.poll], include_unvalidated=True, as_of=datetime(2026,12,1))
        self.assertEqual(strict[0]["weighted_average"], 31)
        ruto = next(r for r in all_polls if r["candidate"] == "William Ruto")
        self.assertGreater(ruto["weighted_average"], 31)
        self.assertLess(ruto["weighted_average"], 37)
        self.assertEqual(ruto["latest_poll_date"], "2026-12-01")
        self.assertEqual(ruto["unvalidated_poll_count"], 1)
        self.assertFalse(any(r["candidate"] in self.poll["response_categories"] for r in all_polls))

    def test_import_is_idempotent_and_updates_review_decisions(self):
        before = dict(self.poll, model_eligible=True)
        merged = merge_reviewed_records([before], [self.poll])
        self.assertEqual(merged, [self.poll])
        self.assertEqual(merge_reviewed_records(merged, [self.poll]), merged)

    def test_rolling_window_boundary_and_history_comparison(self):
        records = [dict(self.poll, model_eligible=True, date=date, figures={"William Ruto":value}) for date,value in [("2026-08-31",99),("2026-09-01",20),("2026-11-30",40)]]
        recent = build_polling_average(records, as_of=datetime(2026,12,1))
        history = build_polling_average(records, as_of=datetime(2026,12,1), window_months=None)
        self.assertEqual(recent[0]["raw_poll_count"],2)
        self.assertEqual(recent[0]["window_start"],"2026-09-01")
        self.assertEqual(history[0]["raw_poll_count"],3)
        self.assertGreater(history[0]["weighted_average"],recent[0]["weighted_average"])
        diagnostic=national_presidential_model(recent)
        self.assertEqual(diagnostic["status"],"descriptive_threshold_model")
        self.assertEqual(diagnostic["leader"]["weighted_average"],recent[0]["weighted_average"])
        self.assertEqual(build_polling_average(records,as_of=datetime(2027,3,1)),[])

    def test_calendar_window_clamps_to_leap_month_end(self):
        row=dict(self.poll, model_eligible=True, date="2024-02-29")
        result=build_polling_average([row],as_of=datetime(2024,5,31))
        self.assertEqual(result[0]["window_start"],"2024-02-29")

    def test_future_extractions_and_automated_copies_are_removed(self):
        manual = dict(self.poll, model_eligible=True, extraction_status="MANUALLY_VERIFIED")
        auto = dict(manual, date="2026-11-30", poll_type="popularity_rating", extraction_status="AUTO_ACCEPTED", sample_size=2027)
        future = dict(auto, date="2099-11-30", source_url="future-source")
        self.assertIsNone(normalize_poll_record(future, include_unvalidated=True))
        self.assertEqual(merge_reviewed_records([manual, auto, future], []), [manual])
        same_key_auto = dict(manual, extraction_status="AUTO_ACCEPTED", sample_size=2027, figures={"William Ruto":2})
        self.assertEqual(merge_reviewed_records([manual, same_key_auto], []), [manual])
        self.assertEqual(merge_reviewed_records([same_key_auto, manual], []), [manual])


class ReviewedCorrectionTests(unittest.TestCase):
    """Corrections from the 2 December 2026 review of the poll ledger."""

    def setUp(self):
        self.ledger = json.loads((ROOT / "data/polls_data.json").read_text(encoding="utf-8"))

    def test_july_infotrak_poll_matches_the_published_release(self):
        rows = [r for r in self.ledger if r["pollster"] == "Infotrak Research" and r["source_url"] == "https://www.infotrakresearch.com/2743-2/"]
        self.assertEqual(len(rows), 1)
        poll = rows[0]
        self.assertEqual(poll["date"], "2026-07-13")
        self.assertEqual(poll["figures"]["Kalonzo Musyoka"], 13)
        self.assertEqual(poll["figures"]["Babu Owino"], 3)
        self.assertNotIn("Ndindi Nyoro", poll["figures"])
        self.assertTrue(poll["extraction_status"].startswith("MANUALLY_VERIFIED"))

    def test_regional_poll_is_kept_out_of_national_averages(self):
        rows = [r for r in self.ledger if "mulembe" in r["source_url"]]
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["geography"].lower().startswith("kenya"))
        self.assertIsNone(normalize_poll_record(rows[0], include_unvalidated=True))
        national = dict(rows[0], geography="Kenya", model_eligible=True)
        self.assertIsNotNone(normalize_poll_record(national))

    def test_tifa_waves_are_not_dated_before_their_fieldwork(self):
        dates = sorted(r["date"] for r in self.ledger if r["pollster"] == "TIFA Research" and r["date"] < "2026-01-01")
        self.assertNotIn("2025-08-01", dates)
        self.assertNotIn("2025-11-01", dates)
        self.assertIn("2025-09-03", dates)
        self.assertIn("2025-11-17", dates)

    def test_a_name_a_poll_omits_shares_its_other_candidates_figure(self):
        base = dict(geography="Kenya", pollster="Test", poll_type="preferred_presidential_candidate", sample_size=1000, model_eligible=True)
        a = dict(base, date="2026-11-01", source_url="a", figures={"A": 40, "B": 30, "C": 6}, response_categories={"Other candidates": 2})
        b = dict(base, date="2026-11-01", source_url="b", figures={"A": 42, "B": 31}, response_categories={"Other candidates": 4})
        c = dict(base, date="2026-11-01", source_url="c", figures={"A": 41, "B": 29})
        rows = {r["candidate"]: r for r in build_polling_average([a, b, c], as_of=datetime(2026, 12, 1))}
        # equal weights: C is 6 where published, 4 (all of b's other) and 0 (no other reported)
        self.assertAlmostEqual(rows["C"]["weighted_average"], round((6 + 4 + 0) / 3, 2))
        self.assertEqual(rows["C"]["raw_poll_count"], 1)
        self.assertEqual(rows["C"]["imputed_poll_count"], 2)
        self.assertEqual(rows["C"]["latest_poll_value"], 6)
        self.assertAlmostEqual(rows["A"]["weighted_average"], 41)

    def test_other_figure_is_shared_among_all_unlisted_names(self):
        base = dict(geography="Kenya", pollster="Test", poll_type="preferred_presidential_candidate", sample_size=1000, model_eligible=True)
        old = dict(base, date="2026-01-01", source_url="old", figures={"A": 40, "D": 5})
        a = dict(base, date="2026-11-01", source_url="a", figures={"A": 40, "C": 6})
        b = dict(base, date="2026-11-01", source_url="b", figures={"A": 42}, response_categories={"Other candidates": 4})
        recent = {r["candidate"]: r for r in build_polling_average([old, a, b], as_of=datetime(2026, 12, 1))}
        # b's 4% is split between C and D, the two published names b does not list,
        # even though D only appears in a poll outside the three-month window
        self.assertAlmostEqual(recent["C"]["weighted_average"], round((6 + 2) / 2, 2))
        self.assertNotIn("D", recent)

    def test_popularity_ratings_are_not_imputed(self):
        base = dict(geography="Kenya", pollster="Test", poll_type="popularity_rating", sample_size=1000, model_eligible=True, date="2026-11-01")
        rows = {r["candidate"]: r for r in build_polling_average(
            [dict(base, source_url="a", figures={"A": 40, "C": 6}), dict(base, source_url="b", figures={"A": 42}, response_categories={"Other candidates": 4})],
            as_of=datetime(2026, 12, 1))}
        self.assertEqual(rows["C"]["weighted_average"], 6)
        self.assertEqual(rows["C"]["imputed_poll_count"], 0)

    def test_every_manual_review_tier_outranks_automated_extraction(self):
        manual = {"source_url": "u", "pollster": "P", "poll_type": "t", "sample_size": 100, "date": "2026-07-13",
                  "figures": {"A": 1, "B": 2, "C": 3}, "extraction_status": "MANUALLY_VERIFIED_EXTERNAL", "extraction_confidence": None}
        auto = dict(manual, date="2026-07-23", extraction_status="AUTO_ACCEPTED", extraction_confidence=0.98)
        self.assertEqual(dedupe_poll_records([auto, manual]), [manual])
        self.assertEqual(dedupe_poll_records([manual, auto]), [manual])


if __name__ == "__main__":
    unittest.main()
