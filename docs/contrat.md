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
| `classifier.py` | `classify(antibiotic, diameter_mm, standard)` | `"S"`, `"I"` ou `"R"` |

- `standard` vaut `"CLSI"` ou `"EUCAST"` ; `thresholds.json` contient les seuils (valeurs actuelles = démo, à remplacer).
- Les noms d'espèces et d'antibiotiques sont du texte libre : l'application affiche ce qui est renvoyé.
- Le modèle doit être chargé une seule fois (variable de module), pas à chaque appel.
