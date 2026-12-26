"""Interprétation S / I / R à partir du diamètre et de thresholds.json."""
import json
import math
from pathlib import Path

_TABLE = json.loads((Path(__file__).parent / "thresholds.json").read_text(encoding="utf-8"))


class UnknownThreshold(KeyError):
    """Antibiotique ou référentiel absent de thresholds.json (message lisible par l'utilisateur)."""

    def __str__(self):
        return str(self.args[0]) if self.args else ""


def classify(antibiotic, diameter_mm, standard="CLSI"):
    """-> "S" | "I" | "R"  (R si diamètre <= r_max, S si diamètre >= s_min, sinon I)

    Lève UnknownThreshold (sous-classe de KeyError) si le référentiel ou l'antibiotique est inconnu,
    ValueError si le diamètre n'est pas un nombre positif ou nul.
    """
    if standard not in _TABLE or standard.startswith("_"):
        raise UnknownThreshold(f"Référentiel inconnu : {standard}.")
    if antibiotic not in _TABLE[standard]:
        raise UnknownThreshold(f"Pas de seuil {standard} pour l'antibiotique « {antibiotic} ».")
    if not isinstance(diameter_mm, (int, float)) or isinstance(diameter_mm, bool) \
            or not math.isfinite(diameter_mm) or diameter_mm < 0:
        raise ValueError(f"Diamètre invalide : {diameter_mm!r}.")
    r_max, s_min = _TABLE[standard][antibiotic]
    if diameter_mm <= r_max:
        return "R"
    return "S" if diameter_mm >= s_min else "I"


def known_antibiotics(standard="CLSI"):
    """Antibiotiques ayant un seuil dans le référentiel (liste vide si référentiel inconnu)."""
    if standard.startswith("_") or not isinstance(_TABLE.get(standard), dict):
        return []
    return sorted(_TABLE[standard])
