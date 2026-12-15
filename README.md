# LabVision — détection de la résistance aux antibiotiques et comptage de colonies

Application Django (backend + frontend) : comptage de colonies et lecture d'antibiogrammes (S/I/R).

- `apps/core` : base, tableau de bord, comptes (inscription / connexion)
- `apps/colonies`, `apps/antibiogram` : une app par type d'analyse
- `ml_engine/` : modèles (Aymane) — **actuellement des MOCKS**, contrat dans `docs/contrat.md`

## Lancer
    python -m venv venv && venv\Scripts\activate        # Linux/Mac : source venv/bin/activate
    pip install -r requirements.txt
    python manage.py migrate
    python manage.py runserver

Tests : `python manage.py test`
