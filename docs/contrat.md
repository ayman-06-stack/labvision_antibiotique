# Contrat Django <-> ml_engine

L'application Django (Amine) appelle uniquement ces fonctions. Aymane remplace le corps des fonctions
du mock : tant que les signatures et formats ci-dessous sont respectés, rien d'autre ne change.
Coordonnées : pixels de l'image d'origine, `bbox = [x1, y1, x2, y2]`. Diamètres : millimètres.
En cas de problème (image illisible, aucun disque...), lever une exception avec un message clair :
il est affiché tel quel à l'utilisateur.

| Fichier | Fonction | Retour |
| --- | --- | --- |
| `colony_detector.py` | `detect_colonies(image_path)` | `[{"bbox", "species": str, "confidence": float}]` |
| `disc_detector.py` | `detect_discs(image_path)` | `[{"antibiotic": str, "bbox", "confidence": float}]` |
| `measurement.py` | `measure_zone(image_path, disc)` | `{"diameter_mm": float, "zone_bbox": [x1, y1, x2, y2]}` |
| `classifier.py` | `classify(antibiotic, diameter_mm, standard, species="Enterobacterales")` | `"S"`, `"I"` ou `"R"` |

- `standard` vaut `"EUCAST"` (renseigné : tableau Enterobacterales d'EUCAST v16.1) ou `"CLSI"` (table vide,
  M100 payant : toute interprétation lève `UnknownThreshold` et l'application affiche « N »).
  `EUCAST` est le référentiel par défaut du formulaire.
- `species` est facultatif (par défaut le groupe `Enterobacterales`) : il sert aux antibiotiques réservés à une
  espèce, comme la nitrofurantoïne et la fosfomycine chez *E. coli*.
- Autres fonctions utiles de `classifier.py` : `known_antibiotics(standard, species)` (codes proposés à
  l'utilisateur), `breakpoint_for(...)` (seuil complet : nom, charge du disque, `S_min`, `R_lt`, `atu`, note),
  `in_atu(...)` (résultat dans la zone d'incertitude technique EUCAST, à répéter) et `standard_source(...)`
  (phrase de provenance à citer dans un rapport).
- Règle appliquée : le diamètre est arrondi au millimètre entier, puis `S` si >= `S_min`, `R` si < `R_lt`,
  sinon `I`. Certains antibiotiques n'ont pas de catégorie I (`S_min == R_lt`).
- Les valeurs de `thresholds.json` sont recopiées du PDF officiel EUCAST : **une relecture par un référent
  reste obligatoire avant tout usage clinique** (voir la clé `_source`).
- Les noms d'espèces et d'antibiotiques sont du texte libre : l'application affiche ce qui est renvoyé.
- Le modèle doit être chargé une seule fois (variable de module), pas à chaque appel.
- `disc_reader.py` : `read_codes(image_path, discs)` -> `[{"printed": "CIP 5", "suggestion": "CIP"}]`, dans l'ordre des
  disques. Simple proposition (OCR `rapidocr`, hors ligne) que l'utilisateur confirme ; vide si la lecture est douteuse
  ou si la charge du disque n'est pas celle d'EUCAST.
