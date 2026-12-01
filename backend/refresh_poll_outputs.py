#!/usr/bin/env python3
"""Refresh polling outputs offline; rebuild geography models only with their inputs."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    scripts = ["reviewed_polls", "data_foundation", "polling_model", "constituency_model", "scenario_analysis"]
    for name in scripts:
        subprocess.run([sys.executable, f"backend/{name}.py"], cwd=ROOT, check=True)

    missing = [p for p in ["data/geography/wards.json"] if not (ROOT / p).is_file()]
    if not missing:
        for name in ["forecast_data_bridge", "presidential_forecast", "strategic_intelligence", "mrp_lite_v2", "data_stack"]:
            subprocess.run([sys.executable, f"backend/{name}.py"], cwd=ROOT, check=True)

    status = {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "polling_calculations": "refreshed",
        "refreshed_builders": scripts,
        "geography_forecast_refresh": "blocked_missing_inputs" if missing else "refreshed",
        "missing_inputs": missing,
        "legacy_mrp_outputs": "historical_snapshot_not_refreshed" if missing else "refreshed",
        "note": "The current poll tracker and VoteWatch calculate from refreshed national polling. Archived MRP-lite county/constituency estimates require the original geography inputs; national polls alone do not supply county observations.",
    }
    (ROOT / "data/model/poll_refresh_status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(status, indent=2))


if __name__ == "__main__":
    main()
