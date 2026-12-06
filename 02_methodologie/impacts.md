# Estimation des impacts (environnementaux et sociaux)

*Équipe VORTEX. Réponse au critère « Environnementale et sociale » de la grille. Les mesures viennent de `src/energy.py` (journal `data/results/energy_log.csv`) ; ce qui est une hypothèse est marqué comme tel.*

## 1. Approche

Nous regardons le projet sur tout son cycle de vie et pas seulement sur le calcul :

```mermaid
flowchart LR
    A[Mesure<br/>capteur, datalogger] --> B[Données<br/>transfert, stockage]
    B --> C[Calcul<br/>nettoyage, modèles]
    C --> D[Diffusion<br/>carte, graphiques]
    D --> E[Usage<br/>décisions de maintenance]
    E --> F[Fin de vie<br/>arrêt, archivage]
```
Pour chaque maillon : ce que nous avons mesuré, ce que nous avons estimé, ce que nous n'avons pas compté.

## 2. Ce que consomme notre code (mesuré)

Dernière exécution complète de `run_all.py`, mesurée par codecarbon (mode hors ligne, pays France), sur le jeu complet (70 705 tronçons) :

| Étape | Durée (s) | Énergie (Wh) | Part |
|---|---|---|---|
| 2 Qualité | 4,6 | 0,0076 | 2 % |
| 3 Variables et références statistiques | 8,4 | 0,0127 | 4 % |
| 4 Tableau de scores | 5,3 | 0,0071 | 2 % |
| 5 Constats (critical, top 20) | 2,6 | 0,0021 | 1 % |
| 6 Figure de scores | 5,0 | 0,0080 | 2 % |
| **6b Modèle d'IA** | **58,3** | **0,2936** | **83 %** |
| 7 Comparaison statistique / IA | 2,4 | 0,0020 | 1 % |
| 8 Carte interactive | 10,2 | 0,0163 | 5 % |
| 9 Graphiques | 4,7 | 0,0059 | 2 % |
| **Total** | **101,6** | **≈ 0,36** | 100 % |

Le total correspond à environ 0,015 g de CO₂e (intensité du réseau français utilisée par codecarbon). Ordre de grandeur : recharger un téléphone consomme environ 10 à 15 Wh, soit une trentaine de fois plus que toute la chaîne.

**Ce que ces chiffres sont :** une estimation à partir de la charge du processeur, pas une mesure à la prise. Ils ne comptent ni la fabrication de l'ordinateur, ni le stockage, ni le réseau, ni l'énergie des outils utilisés pour écrire le code. Le nettoyage des CSV bruts (4 à 6 s par fichier) n'est pas dans ce tableau car il n'a pas été relancé lors de la dernière mesure.

## 3. Bonnes pratiques de programmation sobre (green coding)

| Pratique | Ce qui est fait |
|---|---|
| Code modulaire | Un module par étape (`cleaning`, `features`, `stats`, `ml`, `app`), chacun relançable seul avec `python -m <module>`. |
| Ne recalculer que si besoin | Le notebook relit les résultats par défaut (`RERUN=False`) ; le recalcul complet est un choix explicite. |
| Portabilité (autre machine) | Chemins centralisés dans `src/config.py`, une variable d'environnement pour pointer ailleurs, pas de GPU. |
| Maintenabilité | 6 tests (découpage sans fuite, niveaux d'alerte, modèle, énergie, second jeu, relance). Erreurs de schéma explicites. |
| Mesure continue | Chaque étape de la chaîne et chaque cellule recalculée du notebook mesure sa consommation. |
| Pas d'appel réseau | codecarbon fonctionne hors ligne ; aucune donnée n'est envoyée. |
| Modèle léger | Gradient boosting sur CPU, 3 modèles de 0,5 Mo chacun, au lieu d'un réseau de neurones. |

## 4. Impacts multi-critères

| Critère | Effet du projet | Nature | Niveau de preuve |
|---|---|---|---|
| Énergie du calcul | 0,36 Wh par exécution complète | négatif, 0,36 Wh par exécution | mesuré (estimation CPU) |
| Matériel | Un ordinateur ordinaire suffit, aucun serveur dédié ni GPU | neutre | constaté |
| Stockage | Carte de 28 Mo, graphiques de 13 Mo, modèles de 1,5 Mo (42 Mo au total) ; données brutes à conserver : 5,0 Go de CSV | négatif, 42 Mo produits et 5,0 Go d'entrée | mesuré (tailles) |
| Maintenance du réseau | Cibler les inspections peut réduire les contrôles inutiles et les déplacements | positif possible | hypothèse, non validée |
| Sécurité et fiabilité | Repérer plus tôt une zone qui vibre anormalement | positif possible | hypothèse : pas de vérité terrain |
| Usure et déchets | Détecter tôt peut allonger la durée de vie de la voie et des rames | positif possible | hypothèse, l'indice de dommage est relatif |
| Confiance et décision | Une alerte trop crue peut déclencher des contrôles inutiles ou masquer un vrai défaut non signalé | négatif possible | constaté : 85 % des lieux signalés ne se reproduisent pas |
| Emploi et métier | L'outil aide les équipes de maintenance, il ne les remplace pas ; leur jugement valide chaque alerte | neutre à positif | choix de conception |
| Données | Données d'exploitation confidentielles ; aucune donnée personnelle ; exclues du livrable | neutre | règle d'Alstom |

## 5. Arbre de conséquences

```mermaid
flowchart TB
    P[Projet : repérer les zones qui vibrent anormalement]
    P --> D1[Effets directs]
    P --> D2[Effets indirects]
    P --> D3[Effets rebonds]

    D1 --> A1[Calcul : 0,36 Wh par exécution]
    D1 --> A2[Stockage : cartes, modèles, données]
    D1 --> A3[Liste de lieux à inspecter]

    D2 --> B1[Inspections mieux ciblées]
    B1 --> B2[Moins de contrôles inutiles et de déplacements]
    B1 --> B3[Défauts détectés plus tôt]
    B3 --> B4[Moins de dégradation, durée de vie des équipements allongée]
    D2 --> B5[Meilleure connaissance de la ligne<br/>vitesse, lieux sensibles]

    D3 --> C1[Fausse confiance dans l'outil]
    C1 --> C2[Moins de contrôles humains<br/>défaut non signalé]
    D3 --> C3[Ajout de capteurs et de modèles partout]
    C3 --> C4[Plus de calcul, de stockage et de matériel]
    D3 --> C5[Alertes trop sensibles]
    C5 --> C6[Fatigue d'alerte, contrôles inutiles]
    D3 --> C7[Réentraînement trop fréquent]
    C7 --> C8[Énergie qui augmente avec l'usage]
```

## 6. Effets rebonds et parades

| Effet rebond | Pourquoi il est possible | Parade |
|---|---|---|
| Fausse confiance dans l'outil | Une carte rassurante peut remplacer l'inspection visuelle | Les alertes sont présentées comme des pistes, pas des preuves ; validation humaine ; limites écrites dans la note |
| Multiplication des capteurs et modèles | Un outil qui marche donne envie de l'étendre | Garder la méthode statistique par enregistreur comme référence légère ; n'utiliser l'IA que si elle apporte un gain |
| Fatigue d'alerte | Trop d'alertes watch (2 258 tronçons) | Deux niveaux ; critical seulement s'il est confirmé par un autre enregistreur ; sensibilité des seuils étudiée |
| Réentraînement fréquent | Plus de données donne envie de tout recalculer | Relancer l'étape IA seulement si de nouveaux jours de mesure sont ajoutés ; énergie mesurée à chaque exécution |
| Données qui s'accumulent | Chaque jour de mesure ajoute des centaines de Mo | Conserver les tronçons de 20 m et les résultats, archiver ou purger les CSV bruts selon la règle d'Alstom |

## 7. Actions et choix pour réduire l'impact

Nous avons cherché à diminuer le coût de l'étape la plus gourmande (le modèle d'IA, 83 % de l'énergie) sans perdre en précision. Sept variantes ont été comparées (`../04_statistique/resultats/energy_levers.csv`) :

| Variante | Durée (s) | Énergie (Wh) | R² test |
|---|---|---|---|
| Départ | 322 | 1,853 | 0,8587 |
| Doublons supprimés, plis en parallèle | 130 | 0,635 | 0,8587 |
| Un seul encodage du lieu (`gbm_loc`) | 81 | 0,332 | 0,8587 |
| 150 itérations à taux 0,1 | 78 | 0,282 | 0,8626 |
| Une fenêtre d'apprentissage sur deux | 94 | 0,337 | 0,8557 |
| Arrêt précoce | 127 | 0,546 | 0,8587 |
| **Retenu : encodage unique + 150 itérations** | **53** | **0,196** | **0,8626** |
| Retenu + une fenêtre sur deux | 42 | 0,136 | 0,8562 |

- **Choix retenu :** −89 % d'énergie et la même précision (R² de 0,8626 contre 0,8587). Nous n'avons pas retenu la dernière variante : −31 % d'énergie en plus, mais une précision en baisse.
- **Alternative la plus sobre :** la référence statistique par enregistreur (R² 0,842) consomme 0,02 Wh contre 0,29 Wh pour l'IA, avec un R² de 0,842 contre 0,863. Si le gain de l'IA ne justifie pas son coût, la référence statistique suffit : c'est notre recommandation de méthode mixte.
- **Réduction des usages :** résultats relus plutôt que recalculés ; étape IA relancée seulement à la demande.
- **Limitation des effets rebonds :** voir §6.

## 8. Limites de cette estimation

1. Estimation du processeur par codecarbon, avec une puissance par défaut possible selon la machine : ordre de grandeur uniquement.
2. Cycle de vie incomplet : fabrication du matériel, réseau, stockage et outils de développement ne sont pas comptés.
3. Les bénéfices pour la maintenance sont des hypothèses : sans étiquettes d'Alstom, nous ne pouvons pas chiffrer les inspections évitées ni les défauts détectés.
4. Le calcul d'impact de l'exploitation réelle (une exécution par jour, par semaine, sur toute une flotte) reste à faire avec Alstom ; à 0,36 Wh par exécution, l'énergie du transport lui-même n'est pas chiffrée ici, donc la comparaison reste à faire.
