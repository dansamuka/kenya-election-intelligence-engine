"""Regression checks for the December 29 Swiss Poll evidence."""
import json
import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from reviewed_polls import load_reviewed_records, merge_reviewed_records
from polling_model import build_polling_average, normalize_poll_record


class DecemberSwissPollTests(unittest.TestCase):
    def setUp(self):
        self.poll = next(r for r in load_reviewed_records()
                         if r["pollster"] == "Swiss Poll International" and r["date"] == "2026-12-29")
        self.ledger = json.loads((ROOT / "data/polls_data.json").read_text(encoding="utf-8"))

    def test_exact_transcription_and_methodology_hold(self):
        self.assertEqual(self.poll["figures"], {
            "William Ruto": 37.2, "Kalonzo Musyoka": 29.3, "Edwin Sifuna": 16.4,
            "Rigathi Gachagua": 5.3, "Fred Matiang'i": 5, "Ndindi Nyoro": 4.1,
        })
        self.assertEqual(self.poll["response_categories"], {"Undecided": 2.1, "Other candidates": 0.6})
        self.assertAlmostEqual(sum(self.poll["figures"].values()) +
                               sum(self.poll["response_categories"].values()), 100)
        self.assertEqual(self.poll["sample_size"], 5560)
        self.assertEqual(self.poll["methodology"]["fieldwork_end"], "2026-12-20")
        self.assertFalse(self.poll["model_eligible"])
        self.assertIsNone(normalize_poll_record(self.poll))
        self.assertIsNotNone(normalize_poll_record(self.poll, include_unvalidated=True))

    def test_ledger_and_average_boundaries(self):
        self.assertEqual(self.ledger.count(self.poll), 1)
        self.assertEqual(merge_reviewed_records(self.ledger, [self.poll]), self.ledger)
        before = [r for r in self.ledger if r != self.poll]
        as_of = datetime(2026, 12, 29)
        self.assertEqual(build_polling_average(before, as_of=as_of),
                         build_polling_average(self.ledger, as_of=as_of))
        published = build_polling_average(self.ledger, include_unvalidated=True, as_of=as_of)
        ruto = next(r for r in published if r["candidate"] == "William Ruto" and
                    r["latest_poll_date"] == "2026-12-29")
        self.assertIn(self.poll["source_url"], ruto["source_urls"])
        self.assertGreater(ruto["unvalidated_poll_count"], 0)
