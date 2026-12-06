# Note de synthèse : vibrations et chocs du métro de Pau (équipe VORTEX)

*Version du 6 décembre 2026. Les chiffres viennent des exécutions sur le jeu complet (vendredi + samedi) et sont à reconfirmer dans le notebook `notebooks/02_test_projet_complet.ipynb`.*

*Réalisation : Sandra HANBO, Manke Henoch Prince Dylan KOKORA. Relecture et vérification : Rhina Monika LACMOU DZUFO, Carele DIFFO.*

## 1. Problème
Repérer les tronçons de voie qui méritent une inspection, à partir des vibrations et chocs mesurés sur un moteur de rame. Livrables : une carte interactive des zones les plus sollicitées et une comparaison entre une référence statistique et un modèle d'IA.

## 2. Données
- Deux jours de mesure, 7 enregistreurs : 3 le vendredi (`T2-*`), 4 le samedi (`S-*`). 200 Hz, GPS 10 Hz.
- **Capteur 2 exclu** (réponse d'Alstom : instrumenté mais non utilisé). Seul le capteur 1 est exploité.
- Les dates des noms de fichier sont fausses ; la date réelle vient du champ `time`.
- Vendredi et samedi sont probablement **deux rames différentes** (noms « 2 M1 » et « 1 DM2 ») : le niveau de vibration change d'un jour à l'autre.
- Nettoyage : doublons de temps, sauts GPS, vitesses aberrantes, trous, filtre passe-haut 0,5 Hz. Qualité des tronçons : `ok`, `suspect`, `bad`.
- Tronçons de 20 m (comparaison finale) et fenêtres glissantes de 1 s (entrée du modèle d'IA).
- **38 passages** (8 le vendredi, 30 le samedi). Un passage est entièrement en test ou entièrement en apprentissage, pour tous les enregistreurs de sa sortie.

## 3. Méthode
| Besoin | Ce qui est fait | Où |
|---|---|---|
| Vrms | `sqrt(RMSx²+RMSy²+RMSz²)` par tronçon et par fenêtre de 1 s | `src/cleaning`, `02_methodologie/methodes.md` |
| Pic de choc | max de la norme de l'accélération filtrée, seuil médiane + 5·MAD | `src/features/shock.py` |
| Indice de dommage | `R · Vrms² · durée` (relatif, pas une durée de vie) | `src/features/damage.py` |
| Référence statistique | `stat_rec` : médiane du lieu sur les autres passages, repli sur la vitesse, **apprise par enregistreur** | `src/stats/baseline.py` |
| Modèle d'IA | gradient boosting par axe (x, y, z) sur fenêtres de 1 s, Vrms = √(x²+y²+z²), agrégé par tronçon | `src/ml/` |
| Découpage | test = 2 derniers passages de chaque jour ; validation = autres passages, par plis de passages entiers | `src/splits.py` |
| Anomalies | score z robuste ; **watch** (z > 4, ou z > 3 deux fois) ; **critical** (z > 6, ou z > 4 deux fois) confirmé par un autre enregistreur au même lieu et passage | `src/stats/anomaly.py` |
| Carte et graphiques | une couche par indicateur, niveau d'alerte et passage | `app/build.py`, `app/charts.py` |

## 4. Résultats (test : passages 7, 8, 36, 37 ; 5 648 tronçons)
| Modèle | R² | MAE (g) | Couverture |
|---|---|---|---|
| `stat_final` (commun à tous les enregistreurs) | 0,100 | — | 100 % |
| `stat_rec` (par enregistreur) | 0,842 | 0,0320 | 100 % |
| IA (gradient boosting, 3 axes) | 0,863 | 0,0333 | 99,9 % |

- Sur les fenêtres de 1 s, le Vrms prédit atteint R² 0,848 (axes : x 0,86, y 0,87, z 0,69).
- **Lecture honnête :** face à une référence statistique par enregistreur, l'IA est au même niveau : R² de 0,863 contre 0,842, mais MAE de 0,0333 g contre 0,0320 g pour la statistique. Elle ne gagne de façon marquée que contre la référence commune et sur le vendredi seul.
- **Anomalies :** 58 tronçons *critical* dans 43 lieux (liste : `data/features/critical_segments.csv`, classement : `top20_flagged_locations.csv`).
- La consommation énergétique par étape est mesurée par `src/energy.py` (voir `02_methodologie/energie.md`).

## 5. Limites
1. **Pas de vérité terrain** : un tronçon *critical* est un candidat reproduit par au moins deux enregistreurs, pas un défaut prouvé.
2. **Deux rames probables** : les niveaux ne sont pas comparables d'un jour à l'autre sans référence par enregistreur ; un autre jour ou une autre rame sera un test plus sévère.
3. « Vibration sur 3 axes » est interprétée comme le niveau rms par axe et par fenêtre de 1 s, pas la forme d'onde.
4. Les seuils z (4 et 6) ne sont calibrés sur aucune étiquette.
5. Les capteurs `T_thermo` de la rame B2-TM2 sont déconnectés ; non utilisés.

## 6. Prochaines étapes
- Faire vérifier par Alstom les zones *critical*, ou obtenir un jour de mesure supplémentaire.
- Relancer la chaîne sur un nouveau jeu : `python run_all.py --input <csv> --trip <nom>` (voir `02_methodologie/COMMENT_LANCER.md`, ou lancer `python gui.py`).
