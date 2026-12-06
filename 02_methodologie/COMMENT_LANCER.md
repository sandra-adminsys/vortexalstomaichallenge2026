# Comment lancer le projet

Ce guide explique, étape par étape, comment installer et exécuter le projet sur n'importe quelle machine (Windows, macOS ou Linux). Il n'y a aucun réglage propre à un ordinateur : tout se pilote par des chemins relatifs et trois variables d'environnement facultatives.

## 1. Ce qu'il faut avoir

Python 3.12 ou plus récent, et **8 Go de mémoire vive** pour le jeu complet : le nettoyage des 4 CSV du samedi (1,1 à 1,2 Go chacun) a atteint un pic mesuré de 5,5 Go, et celui des 3 CSV du vendredi (0,1 à 0,2 Go chacun) un pic de 1,1 Go. Aucune carte graphique n'est nécessaire. Sur le jeu complet, la chaîne dure 102 s à partir des tronçons déjà calculés, et 204 s depuis les 7 CSV bruts (5,0 Go), mesurés sur un seul ordinateur. Les données brutes ne sont pas fournies dans ce dossier : elles appartiennent à Alstom. Il faut donc soit disposer des CSV du datalogger, soit des fichiers intermédiaires décrits plus bas.

## 2. Installer

Toutes les commandes se tapent depuis le dossier `03_code_notebooks_modeles/`.

```bash
python -m venv .venv
```

Activer l'environnement :

```bash
# Linux et macOS
source .venv/bin/activate

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
```

Puis installer les dépendances :

```bash
pip install -r requirements.txt
```

## 3. Placer les données

Le code lit un dossier `data/` à la racine de `03_code_notebooks_modeles/`. Deux situations sont possibles.

**Vous avez les CSV bruts du datalogger.** Mettez-les dans `data/raw/`. Chaque fichier contient un enregistreur (un capteur sur un moteur, pour une sortie). Les colonnes attendues sont `time` (secondes Unix), `latitude`, `longitude`, `altitude`, `speed` (km/h) et les accélérations `accx1`, `accy1`, `accz1` en g, échantillonnées à 200 Hz. Si vos colonnes portent d'autres noms, ajoutez-les dans `COLUMN_ALIASES` du fichier `src/config.py` : c'est le seul endroit à modifier.

**Vous avez déjà les tronçons calculés.** Placez `segments_20m.csv` dans `data/processed/` : le nettoyage est alors sauté et le reste de la chaîne se relance directement.

Pour utiliser un autre dossier de données sans déplacer de fichiers, définissez la variable `VORTEX_DATA` avant de lancer quoi que ce soit :

```bash
# Linux et macOS
export VORTEX_DATA=/chemin/vers/mes/donnees

# Windows (PowerShell)
$env:VORTEX_DATA = "C:\chemin\vers\mes\donnees"
```

## 4. Le plus simple : l'interface graphique

Une fenêtre permet de tout lancer sans ligne de commande. Depuis `03_code_notebooks_modeles/`, environnement activé :

```bash
python gui.py
```

1. Cliquez sur **Choisir le dossier** et sélectionnez le dossier qui contient vos CSV (ou un dossier de données déjà traitées).
2. Chaque fichier trouvé apparaît avec une **liste déroulante** pour choisir l'enregistreur (par exemple `S-B1-TM1`). Le nom est proposé automatiquement ; vous pouvez le changer ou décocher un fichier à ignorer.
3. Cliquez sur **Lancer l'analyse**. Le journal s'affiche en direct, et s'arrête à la première erreur.
4. À la fin, **Ouvrir la carte** affiche la carte interactive.

Chaque fichier doit avoir un nom d'enregistreur différent, qui se termine par `-B<n>-TM<n>`. L'interface n'utilise que `tkinter`, déjà inclus avec Python (sous Linux, installez le paquet `python3-tk` si besoin).

## 5. Lancer la chaîne complète en ligne de commande

L'interface appelle la commande `run_all.py`, qui s'utilise aussi directement. Elle enchaîne le nettoyage, les variables, la référence statistique, les scores, le modèle d'IA, la comparaison, la carte et les graphiques. Elle s'arrête à la première erreur avec un message explicite.

À partir des CSV bruts, donnez un nom à chaque enregistreur avec `--trip` (un nom par fichier, dans le même ordre, de la forme `S-B1-TM1` : voir la dernière remarque de ce guide) :

```bash
python run_all.py --input data/raw/fichier_1.csv data/raw/fichier_2.csv --trip S-B1-TM1 S-B1-TM2
```

À partir de tronçons déjà présents dans `data/processed/` :

```bash
python run_all.py
```

Le temps de calcul sur le jeu complet (7 enregistreurs, 38 passages) est d'environ 100 secondes sans nettoyage. Le nettoyage des CSV bruts ajoute de 2 à 21 s par fichier (96,6 s pour les 7 fichiers).

Si vous ajoutez plus tard un second jeu de données, relancez la même commande avec les nouveaux fichiers et de nouveaux noms : rien n'est écrasé, et les passages déjà numérotés gardent leur numéro.

## 6. Ou passer par le notebook

Le notebook `notebooks/02_test_projet_complet.ipynb` fait la même chose étape par étape, avec les résultats affichés. Lancez Jupyter depuis `03_code_notebooks_modeles/` :

```bash
jupyter notebook notebooks/02_test_projet_complet.ipynb
```

La première cellule contient trois réglages :

| Réglage | Rôle |
|---|---|
| `DAY` | `"complet"` (par défaut), `"vendredi"` ou `"samedi"` : quel jeu analyser |
| `RERUN` | `False` relit les résultats déjà calculés ; `True` recalcule tout (environ 6 minutes) |
| `RERUN_CLEANING` | `True` refait le nettoyage depuis les CSV bruts ; renseigner alors `RAW_ROOT` |

Les mêmes réglages existent en variables d'environnement : `NB_DAY`, `NB_RERUN` (`1` pour vrai), `NB_CLEAN`. Choisissez ensuite « Restart and Run All ». La dernière section du notebook exécute des contrôles automatiques, qui doivent tous réussir.

## 7. Lancer une étape seule

Chaque étape se relance indépendamment, dans cet ordre :

```bash
python -m src.cleaning.run --input data/raw/f1.csv data/raw/f2.csv --trip S-B1-TM1 S-B1-TM2   # nettoyage et passages
python -m src.cleaning.quality_review                                                    # tableaux de qualité
python -m src.features.run                                                               # variables, références, niveaux d'alerte
python -m src.stats.scoring                                                              # tableau de scores statistiques
python -m src.stats.findings                                                             # tronçons critical et classement des lieux
python -m src.ml.model                                                                   # modèle d'IA
python -m app.comparison                                                                 # comparaison statistique / IA
python -m app.build                                                                      # carte interactive
python -m app.charts                                                                     # graphiques
```

## 8. Vérifier que tout fonctionne

Les tests s'exécutent sans les CSV bruts :

```bash
python tests/test_splits.py
python tests/test_levels.py
python tests/test_ml.py
python tests/test_energy.py
python tests/test_second_dataset.py
```

Le sixième, `python tests/test_rerun.py <un_csv_brut>`, demande un fichier brut et vérifie que le code se relance sur un nouveau fichier sans modification.

## 9. Où trouver les résultats

| Fichier | Contenu |
|---|---|
| `app/vibration_map.html` | Carte interactive : s'ouvre par double-clic dans un navigateur |
| `app/charts.html` | Graphiques |
| `data/features/critical_segments.csv` | Tronçons classés critical |
| `data/features/top20_flagged_locations.csv` | Les 20 lieux les plus signalés |
| `data/results/cv_metrics.csv` | Scores de la référence statistique et de l'IA |
| `data/results/comparison_per_segment.csv` | Comparaison tronçon par tronçon |
| `data/results/energy_log.csv` | Durée, énergie et CO₂e de chaque étape |
| `models/` | Modèles d'IA entraînés |

## 10. Réglages facultatifs

| Variable | Effet | Quand l'utiliser |
|---|---|---|
| `VORTEX_DATA` | Dossier de données autre que `data/` | Données hors du projet |
| `VORTEX_JOBS` | Nombre de calculs en parallèle pour le modèle d'IA | Limiter l'usage du processeur. La valeur n'affecte pas les résultats, seulement la durée. |

## 11. Problèmes fréquents

- **Message « dossier de données présent » en échec :** `data/processed/segments_20m.csv` est introuvable. Placez ce fichier, ou lancez le nettoyage depuis les CSV bruts.
- **Colonnes manquantes :** le message indique laquelle. Ajoutez son nom dans `COLUMN_ALIASES` (`src/config.py`).
- **La carte s'affiche sans fond de plan :** les fonds de carte se téléchargent sur internet. Sans connexion, seul le tracé apparaît.
- **L'énergie est marquée « estimation » :** codecarbon n'a pas fourni de mesure. Vérifiez qu'il est installé (`pip show codecarbon`). La valeur reste un ordre de grandeur, calculé à partir de la charge du processeur.
- **Passages d'un même jour séparés par enregistreur :** les noms d'enregistreur doivent se terminer par `-B<n>-TM<n>` (par exemple `S-B1-TM1`), car le code s'en sert pour regrouper les capteurs d'une même sortie.
