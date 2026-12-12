"""Load explicitly reviewed poll records without repeating network discovery.

Only evidence files with a canonical ``records`` list are importable. Narrative
evidence and historical comparison graphics are never inferred to be new polls.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]


def load_reviewed_records(directory: Path | None = None) -> list[dict[str, Any]]:
    records = []
    for path in sorted((directory or ROOT / "data/manual_sources").glob("*.json")):
        evidence = json.loads(path.read_text(encoding="utf-8"))
        for record in evidence.get("records", []):
            required = {"date", "pollster", "poll_type", "source_url", "figures", "model_eligible"}
            if not required <= record.keys() or not isinstance(record["figures"], dict):
                raise ValueError(f"Invalid canonical poll record in {path.name}")
            if not isinstance(record["model_eligible"], bool):
                raise ValueError(f"Explicit boolean model eligibility required in {path.name}")
            records.append(record)
    return records


def merge_reviewed_records(existing: list[dict[str, Any]], reviewed: list[dict[str, Any]]) -> list[dict[str, Any]]:
    def key(record: dict[str, Any]) -> tuple:
        return tuple(record.get(k) for k in ("pollster", "source_url", "date", "poll_type"))

    # A reviewed report supersedes automatic interpretations of that same source.
    # Historical waves remain available when explicitly reviewed as separate rows.
    manual_sources = {
        (r.get("pollster"), r.get("source_url"))
        for r in existing + reviewed if str(r.get("extraction_status", "")).startswith("MANUALLY_VERIFIED")
    }
    # Nairobi's date, the same "today" the polling model uses. With UTC, a poll
    # dated today was dropped as "future" by the 00:00 Nairobi (21:00 UTC) run.
    today = datetime.now(ZoneInfo("Africa/Nairobi")).date().isoformat()
    merged = {}
    for r in existing + reviewed:
        if r.get("date", "") > today:
            continue
        if r.get("extraction_status") == "AUTO_ACCEPTED" and (r.get("pollster"), r.get("source_url")) in manual_sources:
            continue
        merged[key(r)] = r
    return sorted(merged.values(), key=lambda r: (r.get("date", ""), r.get("pollster", "")))


def main() -> None:
    path = ROOT / "data/polls_data.json"
    existing = json.loads(path.read_text(encoding="utf-8"))
    merged = merge_reviewed_records(existing, load_reviewed_records())
    path.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Reviewed poll ledger: {len(existing)} → {len(merged)} records")


if __name__ == "__main__":
    main()
