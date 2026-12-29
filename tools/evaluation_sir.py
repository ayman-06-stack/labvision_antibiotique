"""LAB-24 : accord de catégorie S/I/R et erreurs VME / ME / mE à partir des diamètres mesurés.

Pourquoi ce script. Les jeux Roboflow ne disent pas quel antibiotique est sur quel disque ni quelle
espèce a été ensemencée : l'accord S/I/R ne peut donc pas être calculé « pour de vrai ». Ce qui peut
l'être, et qui répond à la vraie question (« l'erreur de mesure en mm change-t-elle la catégorie
rendue ? »), c'est de prendre chaque paire (diamètre de référence, diamètre mesuré) et de la
classer avec les seuils EUCAST de CHAQUE antibiotique du tableau Enterobacterales, puis de compter
les désaccords. On obtient, par antibiotique, le risque de basculement de catégorie dû à la seule
erreur de mesure, et on identifie les antibiotiques les plus sensibles (seuils serrés).

Référence utilisée : `diameter_mm_gt` de docs/results/measurements.csv, c'est-à-dire le diamètre
reconstruit à partir des boîtes annotées des jeux Roboflow. Ce n'est pas une lecture humaine à la
règle : les chiffres ci-dessous majorent le désaccord réel autant qu'ils peuvent le minorer, et ne
remplacent pas une évaluation sur des antibiogrammes dont l'espèce et l'antibiotique sont connus.

Seules les images `val` et `test` sont comptées (le modèle a vu les images `train`).

Usage :
    python tools/evaluation_sir.py [chemin/measurements.csv]
Produit : docs/results/accord_sir.csv, docs/results/accord_sir.md
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ml_engine.classifier import classify, in_atu, standard_source, _TABLE  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MEASUREMENTS = ROOT / "docs" / "results" / "measurements.csv"
OUT_CSV = ROOT / "docs" / "results" / "accord_sir.csv"
OUT_MD = ROOT / "docs" / "results" / "accord_sir.md"
HELD_OUT = ("val", "test")


def error_type(ref, pred):
    """VME : résistant rendu sensible. ME : sensible rendu résistant. mE : désaccord impliquant I."""
    if ref == pred:
        return "OK"
    if ref == "R" and pred == "S":
        return "VME"
    if ref == "S" and pred == "R":
        return "ME"
    return "mE"


def paires(path=MEASUREMENTS):
    d = pd.read_csv(path)
    d = d[d.split.isin(HELD_OUT) & d.diameter_mm_gt.notna()]
    return d[["split", "image", "diameter_mm", "diameter_mm_gt"]].reset_index(drop=True)


def accord(d, antibiotics=None):
    antibiotics = antibiotics or sorted(_TABLE["EUCAST"]["Enterobacterales"])
    lignes = []
    for code in antibiotics:
        bp = _TABLE["EUCAST"]["Enterobacterales"][code]
        ref = [classify(code, v) for v in d.diameter_mm_gt]
        pred = [classify(code, v) for v in d.diameter_mm]
        types = [error_type(a, b) for a, b in zip(ref, pred)]
        n = len(types)
        lignes.append(dict(
            antibiotique=code, nom=bp["nom"], disque=bp["disk"], S_min=bp["S_min"], R_lt=bp["R_lt"],
            n=n,
            accord_pct=round(100 * types.count("OK") / n, 1),
            VME=types.count("VME"), ME=types.count("ME"), mE=types.count("mE"),
            dans_ATU_pct=round(100 * sum(in_atu(code, v) for v in d.diameter_mm) / n, 1) if bp["atu"] else 0.0,
        ))
    return pd.DataFrame(lignes).sort_values("accord_pct")


def main(path=MEASUREMENTS):
    d = paires(path)
    t = accord(d)
    t.to_csv(OUT_CSV, index=False)

    erreur = (d.diameter_mm - d.diameter_mm_gt)
    md = [
        "# LAB-24 : accord de catégorie S/I/R (erreur de mesure seule)\n",
        f"_Généré par `tools/evaluation_sir.py` à partir de `measurements.csv` "
        f"(images {' + '.join(HELD_OUT)}, {len(d)} disques, {d.image.nunique()} images)._\n",
        f"Seuils : {standard_source('EUCAST')}\n",
        "## Ce qui est mesuré\n",
        "Chaque paire (diamètre de référence, diamètre mesuré par le modèle) est classée avec les seuils de",
        "chaque antibiotique du tableau Enterobacterales. Le tableau donne donc, par antibiotique, la part",
        "de disques pour lesquels l'erreur de mesure **ne change pas** la catégorie rendue, et le nombre",
        "d'erreurs graves : **VME** (résistant rendu sensible), **ME** (sensible rendu résistant),",
        "**mE** (désaccord impliquant la catégorie I).\n",
        "La référence est le diamètre reconstruit depuis les boîtes annotées des jeux Roboflow, pas une",
        "lecture humaine à la règle, et l'antibiotique de chaque disque est une hypothèse de calcul :",
        "ces chiffres mesurent la **sensibilité des seuils à l'erreur de mesure**, pas la performance",
        "clinique du logiciel. Celle-ci demande des antibiogrammes dont l'espèce et l'antibiotique sont connus.\n",
        f"## Erreur en mm sur ces {len(d)} disques\n",
        f"- erreur moyenne absolue : {erreur.abs().mean():.2f} mm",
        f"- biais : {erreur.mean():.2f} mm",
        f"- RMSE : {(erreur ** 2).mean() ** 0.5:.2f} mm",
        f"- à moins de 2 mm : {(erreur.abs() <= 2).mean() * 100:.1f} % · à moins de 3 mm : {(erreur.abs() <= 3).mean() * 100:.1f} %\n",
        "## Accord par antibiotique (du moins bon au meilleur)\n",
        t.to_markdown(index=False),
        "",
        "## Lecture\n",
        f"- accord médian : **{t.accord_pct.median():.1f} %** (de {t.accord_pct.min():.1f} % à {t.accord_pct.max():.1f} %)",
        f"- total VME : **{int(t.VME.sum())}** · total ME : **{int(t.ME.sum())}** sur {int(t.n.sum())} classements",
        "- les antibiotiques les plus exposés sont ceux dont `S_min` et `R_lt` encadrent une zone étroite,",
        "  ou dont les seuils tombent là où les zones mesurées sont les plus nombreuses ;",
        "- un résultat dans la zone d'incertitude technique (colonne `dans_ATU_pct`) doit de toute façon",
        "  être répété ou rendu comme incertain, conformément à EUCAST.\n",
    ]
    OUT_MD.write_text("\n".join(md), encoding="utf-8")
    print(t.to_string(index=False))
    print(f"\nÉcrit : {OUT_CSV.relative_to(ROOT)} et {OUT_MD.relative_to(ROOT)}")
    return t


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else MEASUREMENTS)
