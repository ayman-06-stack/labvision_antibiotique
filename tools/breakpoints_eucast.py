"""Seuils EUCAST (diffusion en disque) et classification S/I/R. À faire relire par un référent."""
import numpy as np

EUCAST_SOURCE = "EUCAST Clinical Breakpoint Tables v16.1 (valide du 2026-06-24 au 2026-12-31), Enterobacterales, diffusion en disque"
SPECIES_GROUP = {"E.coli": "Enterobacterales", "K.pneumoniae": "Enterobacterales", "P.mirabilis": "Enterobacterales",
                 "Enterobacter": "Enterobacterales", "Citrobacter": "Enterobacterales"}

# code, nom, charge du disque, S_min (S si >=), R_lt (R si <), zone d'incertitude technique, remarque
_ENT = [
 ("AMP", "Ampicilline iv",                              "10 µg",      14, 14, None,     "pas de catégorie I"),
 ("AMC", "Amoxicilline-acide clavulanique iv",          "20-10 µg",   19, 19, (19, 20), "ignorer l'éventuelle fine zone interne"),
 ("FEP", "Céfépime",                                    "30 µg",      27, 24, None,     ""),
 ("CTX", "Céfotaxime (hors méningite)",                 "5 µg",       20, 17, None,     ""),
 ("CRO", "Ceftriaxone (hors méningite)",                "30 µg",      27, 24, None,     ""),
 ("CAZ", "Ceftazidime",                                 "10 µg",      22, 19, None,     ""),
 ("ATM", "Aztréonam",                                   "30 µg",      26, 21, None,     ""),
 ("ETP", "Ertapénème",                                  "10 µg",      23, 23, None,     "pas de catégorie I"),
 ("IPM", "Imipénème (sauf Morganellaceae)",             "10 µg",      22, 19, None,     ""),
 ("MEM", "Méropénème (hors méningite)",                 "10 µg",      22, 16, None,     ""),
 ("CIP", "Ciprofloxacine (hors méningite, hors Salmonella)", "5 µg",  25, 22, (22, 24), ""),
 ("LVX", "Lévofloxacine",                               "5 µg",       23, 19, None,     ""),
 ("GEN", "Gentamicine (infections d'origine urinaire)", "10 µg",      17, 17, None,     "valeurs systémiques entre parenthèses chez EUCAST : non utilisées"),
 ("AMK", "Amikacine (infections d'origine urinaire)",   "30 µg",      18, 18, None,     "idem"),
 ("TOB", "Tobramycine (infections d'origine urinaire)", "10 µg",      16, 16, None,     "idem"),
 ("SXT", "Triméthoprime-sulfaméthoxazole (sauf Serratia)", "1,25-23,75 µg", 15, 15, None, ""),
]
BREAKPOINTS = {
    "EUCAST": {("Enterobacterales", c): dict(nom=n, disk=d, S_min=s, R_lt=r, atu=atu, note=note, source=EUCAST_SOURCE)
               for c, n, d, s, r, atu, note in _ENT},
    "CLSI":   {},   # CLSI M100 payant : à renseigner par l'équipe si l'accès existe
    "TEST":   {("FICTIF-TEST", "ATB-X"): dict(nom="fictif", disk="-", S_min=20, R_lt=15, atu=None, note="tests uniquement", source="valeurs fictives")},
}
# valables pour E. coli uniquement
BREAKPOINTS["EUCAST"][("E.coli", "NIT")] = dict(nom="Nitrofurantoïne (cystite non compliquée)", disk="100 µg", S_min=11, R_lt=11, atu=None,
                                               note="E. coli uniquement", source=EUCAST_SOURCE)
BREAKPOINTS["EUCAST"][("E.coli", "FOS")] = dict(nom="Fosfomycine (E. coli)", disk="200 µg + 50 µg G6P", S_min=24, R_lt=24, atu=None,
                                               note="lecture spéciale : ignorer les colonies isolées dans la zone", source=EUCAST_SOURCE)

def classify_sir(diameter_mm, S_min, R_lt):
    # Règle EUCAST sur le diamètre arrondi au mm : S si >= S_min ; R si < R_lt ; sinon I
    if diameter_mm is None or np.isnan(diameter_mm): return None
    d = int(np.floor(float(diameter_mm) + 0.5))
    if d >= S_min: return "S"
    if d < R_lt: return "R"
    return "I"

def get_bp(norme, espece, antibiotique):
    t = BREAKPOINTS.get(norme, {})
    bp = t.get((espece, antibiotique)) or t.get((SPECIES_GROUP.get(espece, espece), antibiotique))
    if bp is None: raise KeyError(f"Seuil absent pour {norme} / {espece} / {antibiotique} : à renseigner dans BREAKPOINTS")
    return bp

def sir_for(diameter_mm, norme, espece, antibiotique):
    bp = get_bp(norme, espece, antibiotique); return classify_sir(diameter_mm, bp["S_min"], bp["R_lt"])

def in_atu(diameter_mm, norme, espece, antibiotique):
    bp = get_bp(norme, espece, antibiotique)
    if not bp["atu"] or diameter_mm is None or np.isnan(diameter_mm): return False
    d = int(np.floor(float(diameter_mm) + 0.5)); return bp["atu"][0] <= d <= bp["atu"][1]

def error_type(ref, pred):
    if ref == pred: return "OK"
    if ref == "R" and pred == "S": return "VME"      # très grave : résistant rendu sensible
    if ref == "S" and pred == "R": return "ME"       # grave : sensible rendu résistant
    return "mE"                                      # mineur : implique la catégorie I
