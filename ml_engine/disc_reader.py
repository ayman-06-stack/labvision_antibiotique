"""Lecture du code imprimé sur les disques (« CIP 5 », « AK 30 »...) par OCR (RapidOCR, hors ligne).

Le résultat est une SUGGESTION à confirmer par l'utilisateur, jamais une identification définitive.
Une suggestion n'est faite que si le code ET la charge du disque sont lus de façon répétée, et que la
charge est celle du tableau EUCAST : le seuil d'un disque CTX 5 µg ne vaut pas pour un CTX 30 µg.
Sans la bibliothèque rapidocr, aucune suggestion n'est faite et le choix reste manuel.
"""
import logging
from collections import defaultdict

import numpy as np

log = logging.getLogger(__name__)

# code imprimé -> code LabVision (les abréviations varient selon le fabricant)
PRINTED = {
    "AM": "AMP", "AMP": "AMP", "AMC": "AMC", "FEP": "FEP", "CTX": "CTX", "CRO": "CRO", "CAZ": "CAZ",
    "ATM": "ATM", "ETP": "ETP", "IPM": "IPM", "IMP": "IPM", "MEM": "MEM", "CIP": "CIP", "LEV": "LVX",
    "LVX": "LVX", "GM": "GEN", "CN": "GEN", "GEN": "GEN", "AK": "AMK", "AN": "AMK", "AMK": "AMK",
    "TOB": "TOB", "SXT": "SXT", "LE": "LVX", "GN": "GEN", "AUG": "AMC", "MRP": "MEM", "CTR": "CRO", "CPM": "FEP",
    # sans seuil applicable dans l'application : le disque est nommé mais reste « N »
    "TZP": "TZP", "PTZ": "TZP", "FOX": "FOX", "TE": "TET", "TET": "TET", "TGC": "TGC", "FOS": "FOS", "FF": "FOS",
    "F": "NIT", "FM": "NIT", "NIT": "NIT", "C": "CHL", "CHL": "CHL", "NA": "NAL", "E": "ERY", "ERY": "ERY",
    "DA": "CLI", "CD": "CLI", "CC": "CLI", "CLI": "CLI", "VA": "VAN", "VAN": "VAN", "P": "PEN", "PEN": "PEN",
    "OX": "OXA", "TEC": "TEC", "LZD": "LZD", "LNZ": "LZD", "RA": "RIF", "RD": "RIF", "RIF": "RIF", "W": "TMP",
    "CXM": "CXM", "NOR": "NOR", "OFX": "OFX", "MXF": "MXF", "SAM": "SAM", "FA": "FUS", "FD": "FUS", "K": "KAN",
    "S": "STR", "CZ": "CFZ", "KZ": "CFZ", "CFM": "CFM", "DO": "DOX", "MH": "MIN", "AZM": "AZM", "TIC": "TIC",
}
NAME_ONLY = set(PRINTED.values())        # complété ci-dessous : codes sans charge EUCAST
# charge (µg) imprimée attendue pour que le seuil EUCAST de thresholds.json s'applique
EUCAST_LOAD = {
    "AMP": {"10"}, "AMC": {"30"}, "FEP": {"30"}, "CTX": {"5"}, "CRO": {"30"}, "CAZ": {"10"}, "ATM": {"30"},
    "ETP": {"10"}, "IPM": {"10"}, "MEM": {"10"}, "CIP": {"5"}, "LVX": {"5"}, "GEN": {"10"}, "AMK": {"30"},
    "TOB": {"10"}, "SXT": {"25"},
}
NAME_ONLY -= set(EUCAST_LOAD)
LOADS = {"1", "2", "5", "10", "15", "20", "25", "30", "36", "75", "100", "110", "200", "300"}
STEP_DEG, SIZE = 15, 256
MIN_SCORE, MIN_ANGLES, MARGIN = 1.0, 2, 1.5
STRICT_SCORE, STRICT_ANGLES = 2.0, 3     # code d'une seule lettre ou inconnu : facile à confondre avec un code coupé

_engine, _loaded = None, False


def get_engine():
    """Charge l'OCR une seule fois. None si rapidocr n'est pas installé."""
    global _engine, _loaded
    if not _loaded:
        try:
            from rapidocr import RapidOCR
            _engine = RapidOCR()
        except Exception as exc:
            log.warning("Lecture des codes indisponible (pip install rapidocr) : %s", exc)
            _engine = None
        _loaded = True
    return _engine


def decide(readings):
    """readings = [(code lu, confiance, charge lue, confiance), ...], une entrée par angle.

    -> {"printed": "CIP 5", "suggestion": "CIP"} ; suggestion vide si la charge n'est pas celle
    d'EUCAST ou si le code est inconnu ;
    les deux vides si la lecture est douteuse.
    """
    score, count = defaultdict(float), defaultdict(int)
    for code, c_conf, load, l_conf in readings:
        code, load = code.strip().upper(), load.strip()
        if load in LOADS and (code in PRINTED or (code.isascii() and code.isalpha() and 2 <= len(code) <= 4)):
            score[code, load] += c_conf * l_conf
            count[code, load] += 1
    nothing = {"printed": "", "suggestion": ""}
    if not score:
        return nothing
    ranked = sorted(score, key=score.get, reverse=True)
    best = ranked[0]
    strict = len(best[0]) == 1 or best[0] not in PRINTED
    if score[best] < (STRICT_SCORE if strict else MIN_SCORE) or count[best] < (STRICT_ANGLES if strict else MIN_ANGLES):
        return nothing
    if len(ranked) > 1 and score[best] < MARGIN * score[ranked[1]]:
        return nothing
    code, load = PRINTED.get(best[0], ""), best[1]
    return {"printed": f"{best[0]} {load}", "suggestion": code if code in NAME_ONLY or load in EUCAST_LOAD.get(code, ()) else ""}


def _read_line(engine, line):
    out = engine(line, use_det=False, use_cls=False, use_rec=True)
    return (out.txts[0], float(out.scores[0])) if out.txts else ("", 0.0)


def _read_disc(engine, image, bbox):
    import cv2
    x1, y1, x2, y2 = bbox
    cx, cy, diameter = (x1 + x2) / 2, (y1 + y2) / 2, ((x2 - x1) + (y2 - y1)) / 2
    readings = []
    for angle in range(0, 360, STEP_DEG):            # orientation du disque inconnue
        m = cv2.getRotationMatrix2D((cx, cy), angle, SIZE / diameter)
        m[:, 2] += [SIZE / 2 - cx, SIZE / 2 - cy]
        disc = cv2.warpAffine(image, m, (SIZE, SIZE), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        load, l_conf = _read_line(engine, disc[122:204, 50:206])         # ligne du bas : charge
        code, c_conf = _read_line(engine, disc[44:132, 34:222])          # ligne du haut : code
        if load.strip() in LOADS and code.strip().upper() not in PRINTED:
            # code d'une seule lettre : illisible au milieu d'une ligne large, on resserre le cadre
            letter, conf = _read_line(engine, disc[50:130, 84:172])
            if len(letter.strip()) == 1 and letter.strip().upper() in PRINTED:
                code, c_conf = letter, conf
        readings.append((code, c_conf, load, l_conf))
    return decide(readings)


def read_codes(image_path, discs):
    """Une réponse de decide() par disque, dans le même ordre. Ne lève jamais : l'analyse doit continuer."""
    empty = [{"printed": "", "suggestion": ""} for _ in discs]
    engine = get_engine()
    if engine is None:
        return empty
    try:
        import cv2
        image = cv2.imdecode(np.fromfile(str(image_path), np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            return empty
        return [_read_disc(engine, image, d["bbox"]) for d in discs]
    except Exception as exc:
        log.warning("Lecture des codes des disques impossible : %s", exc)
        return empty
