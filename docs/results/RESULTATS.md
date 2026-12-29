# Résultats LabVision (généré automatiquement)

_Mode QUICK_TEST : False_

## Détection de colonies (AGAR, YOLOv8)

- mAP50 : 0.384
- mAP50_95 : 0.265
- precision : 0.272
- rappel : 0.721

- seuil de confiance retenu (val) : 0.2

- erreur absolue moyenne de comptage (test) : 137.60 colonies/boîte

- baseline HSV : 538.60 colonies/boîte

- types d'erreurs (20 pires cas) : {'fausses détections (FP)': 2, "confusion d'espèce": 2, 'colonies manquées (FN)': 1}

## Détection disques / zones / boîte (Roboflow, fusion)

- mAP50 : 0.92
- mAP50_95 : 0.757
- precision : 0.907
- rappel : 0.888

_Jeux de test très petits : métriques à interpréter avec prudence._

## Diamètres en mm (prédit vs annotations)

- n : 215
- MAE_mm : 1.292
- biais_mm : -0.512
- RMSE_mm : 3.763

## Évaluation antibiogramme (référence manuelle)

- n : 19
- MAE_mm : 0.879
- biais_mm : -0.5
- RMSE_mm : 1.126
- dans_2mm_pct : 89.474
- dans_3mm_pct : 100.0

## Interprétation S / I / R (EUCAST v16.1)

- Seuils en service dans l'application : tableau **Enterobacterales** d'EUCAST v16.1 (16 antibiotiques),
  plus nitrofurantoïne, fosfomycine et tigécycline pour *E. coli* (`ml_engine/thresholds.json`).
  CLSI M100 est payant : la table reste vide et l'application affiche « N » pour ce référentiel.
- Accord de catégorie dû à la seule erreur de mesure (365 disques val + test, voir `accord_sir.md`) :
  accord médian **93,3 %**, de 90,1 % (ciprofloxacine) à 95,9 % (amikacine, amoxicilline-acide clavulanique) ;
  38 VME et 128 ME sur 5 840 classements.
  Les désaccords sont surtout mineurs (catégorie I) ; les antibiotiques sans catégorie I concentrent les
  erreurs majeures, l'erreur de mesure faisant alors directement basculer de S à R.
- Ces chiffres mesurent la sensibilité des seuils à l'erreur de mesure, pas la performance clinique :
  l'espèce et l'antibiotique de chaque disque restent inconnus dans les jeux Roboflow.
