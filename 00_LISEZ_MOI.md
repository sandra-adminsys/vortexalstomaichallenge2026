# Livrable, Data Challenge IA PAU 2026 (Alstom), équipe VORTEX

Ce dossier contient ce que demande le sujet : le code, les notebooks, les modèles, une carte interactive, l'étude statistique, une note de synthèse et l'estimation des impacts. Pour comprendre le travail, lisez d'abord `02_methodologie/EXPLICATION.md`, puis la note de synthèse. Pour exécuter le projet, suivez `02_methodologie/COMMENT_LANCER.md`.

## Équipe VORTEX

**Réalisation**
1. Sandra HANBO
2. Manke Henoch Prince Dylan KOKORA

**Relecture et vérification**
3. Rhina Monika LACMOU DZUFO
4. Carele DIFFO

## Où trouver chaque livrable

| Livrable demandé | Où le trouver |
|---|---|
| Notebook exécutable avec instructions | `03_code_notebooks_modeles/notebooks/02_test_projet_complet.ipynb` ; instructions dans `02_methodologie/COMMENT_LANCER.md` |
| Code source et dépendances | `03_code_notebooks_modeles/` |
| Modèles entraînés | `03_code_notebooks_modeles/models/` |
| Visualisation interactive | `05_carte_interactive/vibration_map.html` (carte) et `charts.html` (graphiques) : à ouvrir dans un navigateur |
| Note de synthèse | `01_note_de_synthese/summary_note.md` (et `.pdf`) |
| Méthodologie, étude statistique et IA | `02_methodologie/` et `04_statistique/` |
| Estimation des impacts | `02_methodologie/impacts.md` |

## Contenu

```
LIVRABLE_VORTEX/
├── 00_LISEZ_MOI.md
├── 01_note_de_synthese/        note de synthèse (md et pdf)
├── 02_methodologie/
│   ├── EXPLICATION.md          explication claire avec diagrammes UML
│   ├── COMMENT_LANCER.md       installer et lancer le projet
│   ├── donnees_et_qualite.md   les données et leur nettoyage
│   ├── methodes.md             indicateurs, références, niveaux d'alerte
│   ├── evaluation_et_resultats.md   protocole de test et scores
│   ├── modele_ia.md            le modèle d'IA
│   ├── sensibilite_des_seuils.md    effet des seuils choisis
│   ├── dictionnaire_des_donnees.md  colonnes des fichiers produits
│   ├── energie.md, impacts.md  consommation et impacts
│   └── tests.md                tests et relance sur de nouvelles données
├── 03_code_notebooks_modeles/  projet exécutable (gui.py, run_all.py, src/, app/, tests/, notebooks/, models/)
├── 04_statistique/             constats, guide des graphiques, figures et tables de résultats
└── 05_carte_interactive/       carte et graphiques
```

## Lancer en bref

Depuis `03_code_notebooks_modeles/`, après avoir créé un environnement Python 3.12 ou plus et installé `requirements.txt` :

```bash
python gui.py
```

Une fenêtre demande le dossier des données puis l'enregistreur de chaque fichier. Sans interface, `python run_all.py` fait la même chose en ligne de commande. Le détail est dans `02_methodologie/COMMENT_LANCER.md`.

## Ce qui n'est volontairement pas inclus

Les données brutes du datalogger et les gros fichiers dérivés sont exclus, car ils appartiennent à Alstom. Les chiffres clés sont dans `04_statistique/resultats/`. Sans données, les notebooks et `run_all.py` s'arrêtent avec un message clair.

Les chiffres viennent de la dernière exécution complète (test sur les passages 7, 8, 36 et 37).
