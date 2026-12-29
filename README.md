# LabVision — détection de la résistance aux antibiotiques et comptage de colonies

Application Django (backend + frontend) : comptage de colonies et lecture d'antibiogrammes (S/I/R).

- `apps/core` : base, tableau de bord, comptes (inscription / connexion)
- `apps/colonies`, `apps/antibiogram` : une app par type d'analyse
- `ml_engine/` : modèles (Ayman). Les poids réels (`weights/disc_best.pt`, `weights/colony_best.pt`) sont
  dans le dépôt ; sans eux (ou sans `ultralytics`) les détecteurs retombent sur un MOCK. Contrat : `docs/contrat.md`
- `ml_engine/thresholds.json` : seuils S/I/R **EUCAST v16.1** (Enterobacterales) ; CLSI non renseigné (norme payante)
- `tools/evaluation_sir.py` : accord de catégorie S/I/R et erreurs VME / ME / mE (LAB-24)

## Lancer
    python -m venv venv && venv\Scripts\activate        # Linux/Mac : source venv/bin/activate
    pip install -r requirements.txt
    python manage.py migrate
    python manage.py runserver

Tests : `python manage.py test`
