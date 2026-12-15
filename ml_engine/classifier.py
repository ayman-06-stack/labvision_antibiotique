"""Interprétation S / I / R à partir du diamètre et de thresholds.json."""
import json
from pathlib import Path

_TABLE = json.loads((Path(__file__).parent / "thresholds.json").read_text(encoding="utf-8"))


def classify(antibiotic, diameter_mm, standard="CLSI"):
    """-> "S" | "I" | "R"  (R si diamètre <= r_max, S si diamètre >= s_min, sinon I)"""
    r_max, s_min = _TABLE[standard][antibiotic]
    if diameter_mm <= r_max:
        return "R"
    return "S" if diameter_mm >= s_min else "I"
