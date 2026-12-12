"""Regression tests for the 12 December 2026 audit fixes.

Covers: sample-size parsing, poll-date parsing, explicit model eligibility,
scraper de-duplication, Nairobi-date consistency, the indicative range and the
published ledger itself.
"""
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import polling_model  # noqa: E402
import reviewed_polls  # noqa: E402
from extractors.pdf_parser import extract_dates, extract_sample_size  # noqa: E402
from poll_tracker import build_public_record, dedupe_poll_records  # noqa: E402
from polling_model import build_polling_average, normalize_poll_record  # noqa: E402
from reviewed_polls import merge_reviewed_records  # noqa: E402


def poll(**overrides):
    base = dict(
        geography="Kenya", pollster="Test", poll_type="preferred_presidential_candidate",
        sample_size=1000, model_eligible=True, date="2026-11-01", source_url="u",
        figures={"A": 40, "B": 30},
    )
    base.update(overrides)
    return base


class SampleSizeParsingTests(unittest.TestCase):
    def test_a_year_is_not_a_sample_size(self):
        self.assertIsNone(extract_sample_size("Fieldwork was conducted in 2026 among adults"))
        self.assertIsNone(extract_sample_size("Kenya's Road to 2027: November 2026 release"))

    def test_thousands_separators_and_common_phrasings(self):
        self.assertEqual(extract_sample_size("a nationally representative sample of 1,500 respondents"), 1500)
        self.assertEqual(extract_sample_size("Sample size: 2,046"), 2046)
        self.assertEqual(extract_sample_size("Sample size was 1800"), 1800)
        self.assertEqual(extract_sample_size("(N=2,400)"), 2400)
        self.assertEqual(extract_sample_size("n = 1500"), 1500)

    def test_implausible_values_are_rejected(self):
        self.assertIsNone(extract_sample_size("sample of 40"))
        self.assertIsNone(extract_sample_size("sample of 1,000,000"))


class PollDateParsingTests(unittest.TestCase):
    def test_explicit_release_date_wins(self):
        text = ("Infotrak Voice of the People Poll. Media release on 1st December 2026. "
                "Fieldwork was conducted between 24-26 November 2026. Report prepared 7 Nov 2026.")
        poll_date, fieldwork = extract_dates(text)
        self.assertEqual(poll_date, "2026-12-01")
        self.assertIn("24-26 November 2026", fieldwork)

    def test_fieldwork_end_is_used_without_a_release_date(self):
        poll_date, _ = extract_dates("Interviews conducted from 24-26 November 2026 by phone.")
        self.assertEqual(poll_date, "2026-11-26")

    def test_future_dates_are_rejected(self):
        poll_date, _ = extract_dates("Released on 1 December 2099. Survey of adults.")
        self.assertNotEqual(poll_date, "2099-12-01")


class ExplicitEligibilityTests(unittest.TestCase):
    def test_missing_flag_is_not_model_eligible(self):
        unreviewed = poll(source_url="scraped", figures={"A": 60, "B": 20})
        del unreviewed["model_eligible"]
        reviewed = poll()
        strict = {r["candidate"]: r for r in build_polling_average([reviewed, unreviewed], as_of=datetime(2026, 12, 1))}
        everything = {r["candidate"]: r for r in build_polling_average(
            [reviewed, unreviewed], include_unvalidated=True, as_of=datetime(2026, 12, 1))}
        self.assertEqual(strict["A"]["weighted_average"], 40)
        self.assertGreater(everything["A"]["weighted_average"], 40)
        self.assertIsNone(normalize_poll_record(unreviewed))

    def test_scraped_records_are_held_for_review(self):
        parse_result = SimpleNamespace(
            figures={"William Ruto": 37}, poll_date="2026-12-01", fieldwork_dates=None, poll_type="popularity_rating",
            question_text=None, sample_size=None, status="AUTO_ACCEPTED", confidence=0.98, reason="",
        )
        record = build_public_record({"pollster": "Infotrak Research", "pdf_url": "x.pdf"}, parse_result)
        self.assertIs(record["model_eligible"], False)
        self.assertIsNone(normalize_poll_record(record))


class DedupeTests(unittest.TestCase):
    def test_corrected_sample_size_does_not_create_a_second_copy(self):
        figures = {"A": 40, "B": 30, "C": 10}
        old = poll(extraction_status="AUTO_ACCEPTED", extraction_confidence=0.98, sample_size=2026, figures=figures)
        fixed = dict(old, sample_size=None)
        rescraped = dict(old, sample_size=1500)
        self.assertEqual(len(dedupe_poll_records([old, fixed, rescraped])), 1)

    def test_different_waves_from_one_report_stay_separate(self):
        a = poll(extraction_status="AUTO_ACCEPTED", figures={"A": 40, "B": 30, "C": 10})
        b = poll(extraction_status="AUTO_ACCEPTED", date="2026-05-01", figures={"A": 35, "B": 33, "C": 12})
        self.assertEqual(len(dedupe_poll_records([a, b])), 2)


class _NairobiMidnight(datetime):
    """21:30 UTC on 12 December 2026, which is 00:30 on 13 December in Nairobi."""

    @classmethod
    def now(cls, tz=None):
        moment = datetime(2026, 12, 12, 21, 30, tzinfo=timezone.utc)
        return moment.astimezone(tz) if tz else moment.replace(tzinfo=None)


class NairobiDateTests(unittest.TestCase):
    def test_poll_dated_today_in_nairobi_survives_the_midnight_run(self):
        record = poll(date="2026-12-13")
        with mock.patch.object(reviewed_polls, "datetime", _NairobiMidnight), \
                mock.patch.object(polling_model, "datetime", _NairobiMidnight):
            self.assertEqual(merge_reviewed_records([record], []), [record])
            self.assertIsNotNone(normalize_poll_record(record))


class IndicativeRangeTests(unittest.TestCase):
    def test_range_never_narrower_than_sampling_error(self):
        # Two identical small polls: zero spread, but each has ~7-point sampling error.
        rows = build_polling_average(
            [poll(sample_size=50, figures={"A": 50}), poll(source_url="v", sample_size=50, figures={"A": 50})],
            as_of=datetime(2026, 12, 1),
        )
        self.assertAlmostEqual(rows[0]["uncertainty_margin"], 9.8, places=1)
        self.assertEqual(rows[0]["interval_label"], "indicative_range")

    def test_floor_still_applies(self):
        rows = build_polling_average([poll(sample_size=5000), poll(source_url="v", sample_size=5000)],
                                     as_of=datetime(2026, 12, 1))
        self.assertGreaterEqual(rows[0]["uncertainty_margin"], 3.5)


class PublishedLedgerTests(unittest.TestCase):
    def setUp(self):
        self.ledger = json.loads((ROOT / "data/polls_data.json").read_text(encoding="utf-8"))

    def test_every_record_states_eligibility_explicitly(self):
        for record in self.ledger:
            self.assertIsInstance(record.get("model_eligible"), bool, (record["date"], record["pollster"]))

    def test_no_automated_record_is_model_eligible(self):
        for record in self.ledger:
            if record.get("extraction_status") == "AUTO_ACCEPTED":
                self.assertIs(record["model_eligible"], False, (record["date"], record["pollster"]))

    def test_no_automated_sample_size_looks_like_a_year(self):
        for record in self.ledger:
            if record.get("extraction_status") == "AUTO_ACCEPTED" and record.get("sample_size"):
                self.assertFalse(1990 <= record["sample_size"] <= 2035, (record["date"], record["pollster"]))

    def test_no_poll_is_dated_before_its_fieldwork_ends(self):
        infotrak = [r for r in self.ledger if r["pollster"] == "Infotrak Research" and "NOV-2026" in str(r.get("source_url"))]
        for record in infotrak:
            self.assertGreaterEqual(record["date"], "2026-11-26")


if __name__ == "__main__":
    unittest.main()
