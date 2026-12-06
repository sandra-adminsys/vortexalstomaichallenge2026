# Explication du travail, de bout en bout (équipe VORTEX)

Ce document explique en langage simple ce que nous avons fait, dans quel ordre, avec quelles méthodes et pourquoi. Les diagrammes sont en UML, écrits en Mermaid : ils s'affichent dans GitHub, VS Code (extension « Markdown Preview Mermaid ») et sur mermaid.live.

## 1. Le problème en trois phrases
Un capteur posé sur un moteur de rame mesure les vibrations du métro de Pau, 200 fois par seconde, sur trois axes. Alstom veut savoir **quels endroits de la voie vibrent plus que d'habitude**, pour décider où inspecter. Nous découpons la ligne en tronçons de 20 m, nous calculons ce qu'on **attend** comme vibration à chaque endroit, puis nous signalons les tronçons où la vibration **mesurée** s'écarte beaucoup de l'attendu.

## 2. Vue d'ensemble : la chaîne de traitement

```mermaid
flowchart LR
    A[CSV bruts<br/>200 Hz, GPS 10 Hz] --> B[1. Nettoyage<br/>src/cleaning]
    B --> C[Tronçons 20 m<br/>+ fenêtres 1 s<br/>+ passages]
    C --> D[2. Variables<br/>src/features]
    D --> E[3a. Statistique<br/>src/stats]
    D --> F[3b. IA<br/>src/ml]
    E --> G[4. Comparaison<br/>app/comparison.py]
    F --> G
    E --> H[Alertes<br/>watch / critical]
    G --> I[5. Carte et graphiques<br/>app/]
    H --> I
    G --> J[Énergie par étape<br/>src/energy.py]
```

| Étape | Ce qu'elle fait | Pourquoi |
|---|---|---|
| 1. Nettoyage | Corrige les dates, enlève les doublons de temps, les sauts GPS et les vitesses impossibles, retire les fréquences inférieures à 0,5 Hz (passe-haut), puis découpe la ligne en tronçons de 20 m et en passages. | Des mesures fausses fabriqueraient de fausses alertes. |
| 2. Variables | Calcule pour chaque tronçon le Vrms, le pic de choc, un indice relatif de dommage, et associe un identifiant de lieu aux tronçons qui se superposent. | Comparer le même endroit d'un passage à l'autre. |
| 3a. Statistique | Donne la vibration habituelle d'un lieu (médiane des autres passages) et calcule un score d'écart robuste (z). | Méthode simple, expliquable, sans apprentissage. |
| 3b. IA | Prédit la vibration attendue avec un gradient boosting, à partir de la vitesse, de la position et de l'enregistreur. | Capter des effets que la médiane ne voit pas (vitesse, sens). |
| 4. Comparaison | Met statistique et IA face à face, tronçon par tronçon, sur des passages jamais vus. | C'est l'unité de comparaison demandée (20 m). |
| 5. Carte | Carte interactive et graphiques, avec légende, unités et seuils. | Montrer où inspecter. |

## 3. Les notions clés
- **Vrms** : la force moyenne de la vibration. Pour chaque axe on mesure le rms, puis on les réunit : `Vrms = √(rms_x² + rms_y² + rms_z²)`. Plus il est élevé, plus la vibration est intense.
- **Tronçon** : 20 m de voie. **Fenêtre** : 1 seconde de mesure. **Passage** : une traversée de la ligne dans un sens, d'un terminus à l'autre.
- **Lieu** : un tronçon retrouvé à la même place, d'un passage et d'un enregistreur à l'autre (`location_id`).
- **Score z** : `z = (écart − médiane) / (1,4826 × MAD)`. On compare l'écart d'un tronçon à l'écart habituel de son trajet. Médiane et MAD résistent aux valeurs extrêmes.
- **Niveaux d'alerte** : *watch* si z > 4 (ou z > 3 deux tronçons de suite) ; *critical* si z > 6 (ou z > 4 deux fois de suite) **et** confirmé par un autre enregistreur au même lieu et au même passage, à moins de 30 m de la trace habituelle.

## 4. Les données
- 7 enregistreurs : 3 le vendredi (`T2-*`), 4 le samedi (`S-*`). 38 passages (8 + 30). 70 705 tronçons de 20 m.
- **Capteur 1 uniquement** : Alstom indique que le capteur 2 est instrumenté mais non utilisé.
- Les dates dans les noms de fichier sont fausses ; seule l'heure du champ `time` est fiable.
- Vendredi et samedi sont probablement deux rames différentes : le niveau de vibration change d'un jour à l'autre.
- Qualité par tronçon : `ok`, `suspect`, `bad`, ou hors passage (dépôt). Seuls les tronçons `ok` servent à apprendre.

## 5. Comment on prouve que le modèle généralise (pas de fuite)
Le sujet interdit de mélanger au hasard les lignes d'un CSV. Nous découpons **par passage entier** : un passage est soit entièrement dans l'apprentissage, soit entièrement dans le test, pour tous les enregistreurs.

```mermaid
flowchart TB
    P[38 passages] --> V[Validation et réglage<br/>plis de passages entiers<br/>un passage à la fois]
    P --> T[Test final : passages 7, 8, 36, 37<br/>jamais vus à l'entraînement]
    P --> X[Passage 38 incomplet<br/>écarté]
    V --> R[Choix des réglages]
    R --> M[Modèle final entraîné<br/>sur tous les passages hors test]
    M --> T
```
Le code qui impose cette règle est `src/splits.py` (test : `tests/test_splits.py`, qui vérifie l'absence de fuite).

## 6. Modèle statistique et modèle IA

```mermaid
flowchart LR
    subgraph Statistique
      S1[Médiane du lieu<br/>sur les autres passages] --> S2[Vrms attendu]
      S3[Repli : médiane par<br/>classe de vitesse] --> S2
    end
    subgraph IA
      I1[Fenêtres de 1 s :<br/>vitesse, position,<br/>sens, enregistreur,<br/>historique du lieu] --> I2[Gradient boosting<br/>un modèle par axe x, y, z]
      I2 --> I3[Vrms de la fenêtre] --> I4[Agrégation<br/>par tronçon 20 m]
    end
    S2 --> C[Écart mesuré − attendu]
    I4 --> C
    C --> Z[Score z → watch / critical]
```
- **Statistique** (`stat_rec`) : une référence **par enregistreur**, car deux capteurs ne sont pas posés au même endroit.
- **IA** : `HistGradientBoosting` pour chaque axe, puis recomposition du Vrms. L'encodage du lieu est calculé hors échantillon pour ne pas fuir la cible.
- **Résultats sur le test** (4 passages, 5 648 tronçons) : IA R² 0,863 et MAE 0,0333 g ; statistique par enregistreur R² 0,842 et MAE 0,0320 g ; référence commune R² 0,100.
- **Lecture honnête** : l'IA et la statistique par enregistreur ont des scores proches (R² de 0,863 contre 0,842, MAE de 0,0333 g contre 0,0320 g) ; ces écarts n'ont pas été testés statistiquement. L'IA gagne sur les tronçons à surveiller (erreur 0,122 contre 0,151), la statistique sur les tronçons normaux.

## 7. Diagramme de classes : les objets du projet

```mermaid
classDiagram
    class Enregistreur {
      +nom : str
      +jour : str
      +capteur : int
    }
    class Fenetre1s {
      +rms_x, rms_y, rms_z
      +vrms
      +vitesse
      +lat, lon
    }
    class Troncon20m {
      +segment_id
      +vrms_s1
      +peak_s1
      +qualite : ok|suspect|bad
      +damage_index
    }
    class Passage {
      +pass_id
      +sens
      +role : validation|test|ecarte
    }
    class Lieu {
      +location_id
      +n_passages
    }
    class Prediction {
      +modele : stat_rec|ia
      +vrms_attendu
    }
    class Alerte {
      +z
      +niveau : watch|critical
      +confirme_par_autre_enregistreur
    }
    Enregistreur "1" --> "*" Fenetre1s : mesure
    Fenetre1s "*" --> "1" Troncon20m : agrégée dans
    Passage "1" --> "*" Troncon20m : contient
    Lieu "1" --> "*" Troncon20m : regroupe
    Troncon20m "1" --> "*" Prediction : reçoit
    Troncon20m "1" --> "0..1" Alerte : peut déclencher
```

## 8. Diagramme de composants : où est quoi dans le code

```mermaid
flowchart TB
    run_all[run_all.py<br/>point d'entrée unique]
    subgraph src
      cleaning[cleaning/<br/>nettoyage, passages, qualité, schéma]
      features[features/<br/>chocs, dommage, lieux]
      stats[stats/<br/>baseline, anomalie, scoring, sensibilité]
      ml[ml/<br/>features, model]
      splits[splits.py<br/>découpage par passage]
      energy[energy.py<br/>mesure énergie]
      config[config.py<br/>chemins et paramètres]
    end
    subgraph app
      comparison[comparison.py]
      build[build.py<br/>carte folium]
      charts[charts.py, charts_extra.py<br/>graphiques plotly]
    end
    run_all --> cleaning --> features --> stats --> ml --> comparison --> build
    comparison --> charts
    stats --> splits
    ml --> splits
    run_all -.-> energy
    cleaning -.-> config
    features -.-> config
```

## 9. Diagramme de séquence : ce que fait `python run_all.py`

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant R as run_all.py
    participant C as cleaning
    participant F as features et stats
    participant M as ml
    participant A as app
    U->>R: python run_all.py [--input CSV --trip noms]
    R->>R: vérifie la présence des données
    opt CSV bruts fournis
      R->>C: nettoyage, tronçons, passages
    end
    R->>F: variables, références, scores z, alertes
    R->>M: entraîne par axe, prédit, agrège par tronçon
    R->>A: comparaison statistique / IA
    R->>A: carte interactive et graphiques
    R-->>U: app/vibration_map.html, app/charts.html, data/results/*.csv
```
La chaîne s'arrête à la première erreur et chaque étape mesure sa consommation d'énergie.

## 10. Énergie
Le modèle d'IA était l'étape la plus coûteuse. Nous l'avons optimisé sans changer la précision : 1,853 Wh à 0,196 Wh (−89 %), de 322 s à 58 s de calcul pour cette étape (mesure par codecarbon). Ce sont des estimations à partir de la charge du processeur, pas des mesures à la prise. Détail : `energie.md`, `../04_statistique/resultats/energy_levers.csv`.

## 11. Limites à connaître
1. **Pas de vérité terrain** : un *critical* est un candidat reproduit par au moins deux enregistreurs, pas un défaut prouvé. Nous ne calculons donc ni F1 ni précision d'alerte.
2. **Reproductibilité des alertes limitée** : 85 % des lieux signalés et traversés au moins 6 fois ne sont signalés que dans moins de 20 % des passages.
3. Deux capteurs d'une même rame ont une corrélation de seulement 0,19 pour `S-B1-TM1` et `S-B1-TM2` (0,5 à 0,9 pour les autres paires) : à vérifier.
4. Deux rames probables : les niveaux ne se comparent pas d'un jour à l'autre sans référence par enregistreur.
5. Les seuils z (4 et 6) ne sont calibrés sur aucune étiquette ; leur sensibilité est étudiée dans `sensibilite_des_seuils.md`.
6. L'indice de dommage est **relatif** : ce n'est pas une durée de vie.

## 12. Recommandations de maintenance
- Faire vérifier sur le terrain les lieux *critical* confirmés par au moins deux enregistreurs, en commençant par ceux qui reviennent à au moins trois passages (`top20_flagged_locations.csv`).
- Obtenir un jour de mesure supplémentaire ou des étiquettes d'Alstom pour calibrer les seuils.
- Utiliser une méthode mixte : statistique par enregistreur comme référence, IA pour les zones à vibration élevée (tronçons watch).
