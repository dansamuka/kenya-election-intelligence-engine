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


if __name__ == "__main__":
    unittest.main()
