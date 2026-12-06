# Code, notebooks et modèles

Ce dossier contient le projet exécutable : le code, les notebooks, les tests et les modèles entraînés. Il repère les zones de la voie qui vibrent de façon inhabituelle à partir des mesures d'un métro, compare une référence statistique à un modèle d'IA, et produit une carte interactive.

Les données brutes d'Alstom ne sont pas fournies. Elles sont à placer dans `data/raw/` (voir `../02_methodologie/COMMENT_LANCER.md`).

## Lancer

Python 3.12 ou plus récent. Depuis ce dossier :

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python gui.py                    # interface graphique : choix du dossier et des enregistreurs
```

Sans interface : `python run_all.py --input <csv> [<csv> ...] --trip <nom> [<nom> ...]`, ou `python run_all.py` si `data/processed/segments_20m.csv` existe déjà. Le guide complet est `../02_methodologie/COMMENT_LANCER.md`.

Le résultat est la carte `app/vibration_map.html` (à ouvrir dans un navigateur ; seuls les fonds de carte demandent internet), les graphiques `app/charts.html` et les tables de `data/`.

## Organisation

| Dossier ou fichier | Contenu |
|---|---|
| `gui.py` | interface graphique de lancement |
| `run_all.py` | point d'entrée en ligne de commande, enchaîne toutes les étapes |
| `src/cleaning/` | nettoyage, tronçons de 20 m, fenêtres, passages |
| `src/features/` | indicateurs, lieux, références statistiques |
| `src/stats/` | scores, niveaux d'alerte, constats, sensibilité |
| `src/ml/` | modèle d'IA par axe (gradient boosting) |
| `src/energy.py` | mesure de la consommation par étape |
| `app/` | comparaison statistique et IA, carte, graphiques |
| `tests/` | tests automatiques |
| `notebooks/` | notebooks (voir ci-dessous) |
| `models/` | modèles entraînés |

## Notebooks

`02_test_projet_complet.ipynb` est le notebook principal : il déroule toute la chaîne sur le jeu complet, avec les résultats affichés et des contrôles automatiques à la fin. `01_cleaning.ipynb` détaille le nettoyage. Les notebooks s'exécutent depuis ce dossier ou depuis `notebooks/`.

## Un nouveau jeu de données

Déposez les nouveaux CSV dans le dossier de données et lancez `python gui.py`, ou `python run_all.py --input <csv> --trip <nom>`. Si les colonnes portent d'autres noms, modifiez uniquement `COLUMN_ALIASES` dans `src/config.py`. Les passages déjà numérotés gardent leur numéro.
