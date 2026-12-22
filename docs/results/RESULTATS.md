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
