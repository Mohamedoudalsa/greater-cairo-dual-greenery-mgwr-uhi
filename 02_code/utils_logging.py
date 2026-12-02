"""
Utility module for transparent, auditable logging of all data acquisition,
API calls, spatial processing, and statistical modeling steps into
`02_code/verification_log.json`.
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(r"D:\ouda\future research\Reserach Group Egypt\Project 7")
DATA_RAW = PROJECT_ROOT / "01_data" / "01_raw"
DATA_PROC = PROJECT_ROOT / "01_data" / "02_processed"
CODE_DIR = PROJECT_ROOT / "02_code"
FIG_DIR = PROJECT_ROOT / "03_figures"
TABLE_DIR = PROJECT_ROOT / "04_tables"
MANUSCRIPT_NAMED = PROJECT_ROOT / "05_manuscript" / "named_version"
MANUSCRIPT_ANON = PROJECT_ROOT / "05_manuscript" / "anonymized_version"
SUBMISSION_DIR = PROJECT_ROOT / "06_submission_docs"
LOG_PATH = CODE_DIR / "verification_log.json"

# Projected CRS for Greater Cairo (UTM Zone 36N)
CRS_UTM = "EPSG:32636"
CRS_WGS84 = "EPSG:4326"


def append_log(step: str, status: str, details: dict) -> None:
    """Append a structured, timestamped audit entry to verification_log.json."""
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    if LOG_PATH.exists():
        try:
            with open(LOG_PATH, "r", encoding="utf-8") as f:
                log_data = json.load(f)
        except json.JSONDecodeError:
            log_data = {"project": "Greater Cairo Dual-Perspective UHI MGWR", "entries": []}
    else:
        log_data = {
            "project": "Greater Cairo Dual-Perspective UHI MGWR",
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "entries": [],
        }

    entry = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "step": step,
        "status": status,
        "details": details,
    }
    log_data["entries"].append(entry)
    log_data["last_updated_utc"] = entry["timestamp_utc"]

    with open(LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(log_data, f, indent=2, ensure_ascii=False)
