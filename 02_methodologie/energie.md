# Consommation énergétique du code

## Ce qui est mesuré

Chaque étape de la chaîne (nettoyage, variables, scores, modèle d'IA, comparaison, carte, graphiques) est entourée d'une mesure : durée, énergie et émissions de CO₂e. Les résultats sont écrits dans `data/results/energy_log.csv`, à raison d'une ligne par étape et par exécution. Le notebook mesure de la même façon les cellules qu'il recalcule. Le code est dans `src/energy.py` et son test dans `tests/test_energy.py`.

La mesure utilise **codecarbon en mode hors ligne**, avec le mode d'électricité de la France. Aucun appel réseau n'est fait et aucune donnée n'est envoyée. Si codecarbon est absent ou échoue, la durée est multipliée par 30 W (intensité de 55 gCO₂e/kWh) et la ligne est marquée « estimation ». La mesure ne fait jamais échouer une étape.

Pour afficher la dernière mesure de chaque étape et le total : `python -m src.energy`.

## Ce que la chaîne consomme

Sur le jeu complet (70 705 tronçons), la chaîne entière consomme environ **0,36 Wh** en 102 secondes, soit 0,015 g de CO₂e. Le modèle d'IA représente 83 % de cette énergie (0,29 Wh). Le détail par étape est dans `impacts.md`.

## Alléger l'étape d'IA

Comme l'IA est de loin l'étape la plus coûteuse, nous avons comparé huit variantes. Le tableau est dans `../04_statistique/resultats/energy_levers.csv`.

| Variante | Durée (s) | Énergie (Wh) | R² test |
|---|---|---|---|
| Départ | 322 | 1,853 | 0,8587 |
| Doublons supprimés, plis en parallèle | 130 | 0,635 | 0,8587 |
| Encodage unique du lieu | 81 | 0,332 | 0,8587 |
| 150 itérations, taux 0,1 | 78 | 0,282 | 0,8626 |
| Une fenêtre d'apprentissage sur deux | 94 | 0,337 | 0,8557 |
| Arrêt précoce | 127 | 0,546 | 0,8587 |
| **Retenu : encodage unique + 150 itérations** | **53** | **0,196** | **0,8626** |
| Retenu + une fenêtre sur deux | 42 | 0,136 | 0,8562 |

Le choix retenu divise l'énergie de l'étape par près de dix (−89 %) sans perdre en précision. Nous n'avons pas gardé la dernière variante : elle économise encore 31 %, mais la précision baisse.

## Limites

Ces chiffres sont des **ordres de grandeur**. Codecarbon estime la puissance du processeur à partir de sa charge : ce n'est pas une mesure à la prise. Sur certaines machines il utilise une puissance par défaut, ce qui peut décaler la valeur absolue. Les comparaisons entre étapes et entre variantes, faites sur la même machine, restent valables.

La mesure couvre la machine entière : une autre application gourmande pendant l'étape fausse le chiffre, il vaut mieux fermer le reste. Seul le calcul est compté, ni la fabrication du matériel ni le stockage. Les étapes non relancées n'ont pas de ligne dans le journal.
