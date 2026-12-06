# Dictionnaire des données

Unités : accélérations en **g**, vitesses en **km/h**, distances en **m**, temps en **secondes Unix (UTC)**, angles en degrés. Les accélérations sont toujours **après** le filtre passe-haut (Butterworth, 0,5 Hz, ordre 4, phase nulle). Seul le capteur 1 est utilisé, d'où le suffixe `_s1`.

## Les fichiers produits

| Fichier | Une ligne représente | Rôle |
|---|---|---|
| `data/processed/segments_20m.csv` | un tronçon de 20 m d'un enregistreur | table centrale |
| `data/processed/segment_passes.csv` | un tronçon, avec son passage | position sur la ligne et numéro de passage |
| `data/processed/passes.csv` | un passage | début, fin, sens, durée |
| `data/processed/stops.csv` | un arrêt en station | vitesse lissée < 1 km/h |
| `data/processed/windows_1s.csv` | une fenêtre glissante de 1 s | cible du modèle d'IA |
| `data/processed/cleaning_report_<enregistreur>.json` | un enregistreur | compteurs de lignes corrigées ou écartées |

## `segments_20m.csv`

La clé est `trip` (le nom de l'enregistreur, par exemple `S-B1-TM2`) avec `segment_id`.

**Position et temps.** `dist_start_m` est la distance GPS cumulée au début du tronçon (`segment_id × 20`). `t_start`, `t_end` et `duration_s` donnent sa durée. `lat`, `lon` et `altitude` sont les valeurs moyennes, `heading_deg` le cap (0 = nord, 90 = est), `span_m` la longueur réellement couverte. `block_id` identifie un bloc continu d'enregistrement : un trou de plus d'une seconde en ouvre un nouveau.

**Conditions de circulation.** `speed_mean` est la vitesse moyenne et `speed_std` son écart-type, qui signale les accélérations et les freinages.

**Vibrations.** `rms_x_s1`, `rms_y_s1` et `rms_z_s1` sont les rms par axe. `vrms_s1 = √(rms_x² + rms_y² + rms_z²)` est l'indicateur global. `peak_s1` est la norme maximale de l'accélération sur le tronçon, et `crest_s1 = peak / vrms` le facteur de crête.

**Qualité.** `coverage` est la part des échantillons attendus présents. `frac_edge` est la part dans la première ou dernière seconde d'un bloc (transitoire du filtre). `has_gap` et `has_saturation` sont des indicateurs booléens. `quality` vaut `ok`, `suspect` ou `bad`, et `quality_reasons` en donne les raisons :

- **bad** : moins de 40 échantillons, couverture sous 50 %, trou de plus d'une seconde dans le tronçon, ou aucun signal filtré. Le Vrms est alors vide quand il n'y a aucun signal filtré, volontairement.
- **suspect** : tronçon partiel (moins de 16 m), trou de 1 s ou moins, plus de 10 % de lignes interpolées, plus de 20 % de bord de filtre, ou saturation.
- **ok** : tout le reste. Seuls les tronçons `ok` servent à apprendre.

## `segment_passes.csv` et `passes.csv`

`s_km` est la position le long de l'axe de la ligne (première composante principale des positions, axe figé dans `line_axis.json`). `pass_id` numérote les passages et vaut la même chose pour tous les enregistreurs de la même sortie ; −1 désigne le dépôt ou un passage incomplet, qui n'entre jamais dans un test. `in_yard` marque les tronçons côté dépôt, `direction` le sens (`eastbound` ou `westbound`), `sortie` la rame et la période (les demi-tours sont cherchés sortie par sortie), et `partial` un passage plus court que 80 % de la médiane.

## Les noms d'enregistreur

`S-B1-TM2` se lit : samedi, bogie 1, moteur 2. Le nom vient de l'option `--trip`, ou de l'interface graphique. Si un nom est déjà pris par un autre fichier, la date réelle est ajoutée à la fin (`T2-B2-TM1_20260826`), et un nom en conflit est refusé sauf avec `--overwrite`.

## Les colonnes du CSV brut

Utilisées : `time` (la seule source de date fiable), `latitude` et `longitude` (10 Hz), `altitude`, `speed` (km/h) et `accx1`, `accy1`, `accz1` (g, 200 Hz). Ignorées : tout ce qui concerne le capteur 2, ainsi que `sync_point`, `vcell`, `temperature`, les gyroscopes `gyr*` et les thermocouples `T_thermo*`. La colonne `error` est comptée si elle est non nulle (elle ne l'est jamais ici).
