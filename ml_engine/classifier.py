"""Interprétation S / I / R du diamètre d'une zone d'inhibition, à partir de thresholds.json.

Les seuils sont ceux des tableaux officiels (EUCAST v16.1, Enterobacterales) : voir la clé
`_source` de thresholds.json. Règle EUCAST : le diamètre est arrondi au millimètre entier,
puis S si >= S_min, R si < R_lt, sinon I (certains antibiotiques n'ont pas de catégorie I :
S_min == R_lt).

Contrat (docs/contrat.md) : classify(antibiotic, diameter_mm, standard) -> "S" | "I" | "R".
L'espèce est un paramètre facultatif : par défaut le groupe Enterobacterales, seul groupe
renseigné aujourd'hui.
"""
import json
import math
from pathlib import Path

_TABLE = json.loads((Path(__file__).parent / "thresholds.json").read_text(encoding="utf-8"))

DEFAULT_SPECIES = "Enterobacterales"

# Espèces rattachées à un groupe du tableau EUCAST (les seuils propres à l'espèce passent avant).
SPECIES_GROUP = {
    "E.coli": "Enterobacterales",
    "E. coli": "Enterobacterales",
    "K.pneumoniae": "Enterobacterales",
    "K. pneumoniae": "Enterobacterales",
    "P.mirabilis": "Enterobacterales",
    "P. mirabilis": "Enterobacterales",
    "Enterobacter": "Enterobacterales",
    "Citrobacter": "Enterobacterales",
    "Salmonella": "Enterobacterales",
    "Serratia": "Enterobacterales",
}


class UnknownThreshold(KeyError):
    """Référentiel, espèce ou antibiotique absent de thresholds.json (message lisible tel quel)."""

    def __str__(self):
        return str(self.args[0]) if self.args else ""


def _standard_table(standard):
    table = _TABLE.get(standard)
    if standard.startswith("_") or not isinstance(table, dict):
        raise UnknownThreshold(f"Référentiel inconnu : {standard}.")
    if not table:
        raise UnknownThreshold(f"Le référentiel {standard} n'est pas renseigné dans ce logiciel "
                               f"(aucun seuil disponible).")
    return table


def _species_keys(standard, species):
    """Clés à essayer, de la plus précise à la plus générale."""
    table = _standard_table(standard)
    keys, group = [], SPECIES_GROUP.get(species)
    for key in (species, group):   # espèce hors table : aucun seuil, jamais ceux d'un autre groupe
        if key and key in table and key not in keys:
            keys.append(key)
    return table, keys


def breakpoint_for(antibiotic, standard="EUCAST", species=DEFAULT_SPECIES):
    """Dictionnaire du seuil ({nom, disk, S_min, R_lt, atu, note}). Lève UnknownThreshold."""
    table, keys = _species_keys(standard, species)
    for key in keys:
        if antibiotic in table[key]:
            return dict(table[key][antibiotic], espece=key, standard=standard, code=antibiotic)
    raise UnknownThreshold(f"Pas de seuil {standard} pour l'antibiotique « {antibiotic} » "
                           f"(espèce : {species}).")


def _checked_diameter(diameter_mm):
    if not isinstance(diameter_mm, (int, float)) or isinstance(diameter_mm, bool) \
            or not math.isfinite(diameter_mm) or diameter_mm < 0:
        raise ValueError(f"Diamètre invalide : {diameter_mm!r}.")
    return math.floor(float(diameter_mm) + 0.5)   # EUCAST : lecture au mm entier


def classify(antibiotic, diameter_mm, standard="EUCAST", species=DEFAULT_SPECIES):
    """-> "S" | "I" | "R"

    Lève UnknownThreshold (sous-classe de KeyError) si le référentiel, l'espèce ou
    l'antibiotique est inconnu, ValueError si le diamètre n'est pas un nombre positif ou nul.
    """
    bp = breakpoint_for(antibiotic, standard, species)
    millimetres = _checked_diameter(diameter_mm)
    if millimetres >= bp["S_min"]:
        return "S"
    return "R" if millimetres < bp["R_lt"] else "I"


def in_atu(antibiotic, diameter_mm, standard="EUCAST", species=DEFAULT_SPECIES):
    """Vrai si le diamètre tombe dans la zone d'incertitude technique EUCAST (résultat à répéter)."""
    atu = breakpoint_for(antibiotic, standard, species).get("atu")
    if not atu:
        return False
    return atu[0] <= _checked_diameter(diameter_mm) <= atu[1]


def known_antibiotics(standard="EUCAST", species=DEFAULT_SPECIES):
    """Antibiotiques ayant un seuil pour ce référentiel et cette espèce (liste vide si inconnu)."""
    try:
        table, keys = _species_keys(standard, species)
    except (UnknownThreshold, AttributeError):
        return []
    codes = set()
    for key in keys:
        codes.update(table[key])
    return sorted(codes)


# Antibiotiques que l'on peut nommer mais pas interpréter ici : le disque reste « N ».
NOT_INTERPRETABLE = {
    "TZP": "Pipéracilline-tazobactam", "TET": "Tétracycline", "CHL": "Chloramphénicol", "FOX": "Céfoxitine",
    "NAL": "Acide nalidixique", "TGC": "Tigécycline (seuil E. coli seulement)",
    "NIT": "Nitrofurantoïne (seuil E. coli seulement)", "FOS": "Fosfomycine (seuil E. coli seulement)",
    "ERY": "Érythromycine", "CLI": "Clindamycine", "VAN": "Vancomycine", "PEN": "Pénicilline G",
    "OXA": "Oxacilline", "TEC": "Teicoplanine", "LZD": "Linézolide", "RIF": "Rifampicine", "TMP": "Triméthoprime",
    "CXM": "Céfuroxime", "NOR": "Norfloxacine", "OFX": "Ofloxacine", "MXF": "Moxifloxacine",
    "SAM": "Ampicilline-sulbactam", "FUS": "Acide fusidique", "KAN": "Kanamycine", "STR": "Streptomycine",
    "CFZ": "Céfazoline", "CFM": "Céfixime", "DOX": "Doxycycline", "MIN": "Minocycline", "AZM": "Azithromycine",
    "TIC": "Ticarcilline", "AUTRE": "Autre antibiotique",
}


def antibiotic_choices(standard="EUCAST"):
    """[(code, libellé)] des antibiotiques interprétables, avec leur nom et la charge du disque."""
    out = []
    for code in known_antibiotics(standard):
        bp = breakpoint_for(code, standard)
        out.append((code, f"{code} - {bp['nom']}, disque {bp['disk']}"))
    return out


def standard_source(standard="EUCAST"):
    """Phrase de provenance des seuils, à afficher dans les rapports (chaîne vide si inconnue)."""
    return _TABLE.get("_source", {}).get(standard, "")
