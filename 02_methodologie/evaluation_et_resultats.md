# Évaluation et résultats

Ce document explique comment nous avons comparé la référence statistique et le modèle d'IA, de façon équitable, puis ce que montrent les résultats.

## Le protocole : aucun passage de test n'est vu à l'apprentissage

Le sujet interdit de mélanger au hasard les lignes d'un CSV, et une simple séparation par fichier serait fausse ici : les enregistreurs d'une même sortie voient le même passage. Nous découpons donc par **passage entier**. Les quatre passages de test sont les deux derniers passages complets de chaque jour : les numéros 7 et 8 pour le vendredi, 36 et 37 pour le samedi. Le passage 38, incomplet, est écarté. Les 33 autres passages servent à l'apprentissage.

Les réglages se font sur une validation par plis, en laissant de côté **un passage à la fois**. Le test n'est calculé qu'une seule fois, à la fin. Le code qui impose ces règles est `src/splits.py`, et `tests/test_splits.py` vérifie qu'aucun passage ne se retrouve des deux côtés, y compris en provoquant volontairement une fuite pour s'assurer qu'elle est bien détectée.

L'unité de comparaison est le tronçon de 20 m, comme le demande le sujet. L'ensemble évalué contient les tronçons `ok`, hors dépôt, à plus de 10 km/h. Une colonne de **couverture** indique la part de tronçons réellement prédits : un modèle qui en prédit moins ne doit pas paraître meilleur.

Les trois métriques sont celles du sujet. La MAE est l'erreur moyenne, en g. La RMSE élève les erreurs au carré, donc pèse davantage les erreurs dont l'écart est élevé. Le R² compare à la prédiction de la moyenne : 1 est parfait et 0 ne fait pas mieux que la moyenne.

## Les résultats sur le test

Quatre passages, 5 648 tronçons :

| Méthode | R² | MAE (g) | RMSE (g) | Couverture |
|---|---|---|---|---|
| Référence statistique par enregistreur (`stat_rec`) | 0,842 | 0,0320 | 0,0571 | 100 % |
| **IA (gradient boosting, 3 axes)** | **0,863** | 0,0333 | 0,0533 | 99,9 % |
| Référence statistique commune à tous (`stat_final`) | 0,100 | 0,0794 | 0,1365 | 100 % |
| Médiane par lieu seule (`stat_loc`) | 0,118 | 0,0706 | 0,1190 | 92,1 % |
| Médiane par tranche de vitesse (`stat_bin`) | 0,072 | 0,0832 | 0,1386 | 100 % |
| Régression log-log sur la vitesse (`stat_reg`) | 0,071 | 0,0850 | 0,1387 | 100 % |

Sur les fenêtres de 1 s (avant agrégation au tronçon), le Vrms prédit atteint un R² de 0,851 : 0,864 pour l'axe x, 0,876 pour y et 0,681 pour z.

## Comment lire ces chiffres

L'IA et la référence statistique **par enregistreur** ont des scores proches. L'IA a un R² de 0,863 contre 0,842 et une RMSE de 0,0533 g contre 0,0571 g. La statistique a une MAE de 0,0320 g contre 0,0333 g. Ces écarts (0,021 de R², 0,0013 g de MAE) n'ont pas été testés statistiquement, avec seulement quatre passages de test.

En regardant de plus près, les forces diffèrent. L'IA gagne sur 43 % des tronçons seulement. Sur les tronçons à surveiller (watch), son erreur est de 0,122 g contre 0,151 g. La statistique est meilleure sur les tronçons normaux (0,026 g contre 0,029 g), qui sont l'immense majorité. Les deux méthodes sous-estiment les 2 % de tronçons les plus vibrants (mesuré moyen 0,77 g, prédit 0,62 g par l'IA et 0,63 g par la statistique).

Face aux références **communes** à tous les enregistreurs, l'écart est de 0,72 à 0,77 point de R² (0,07 à 0,12 contre 0,842 et 0,863). Ce n'est pas un exploit de l'IA : cela montre que le niveau de vibration dépend de l'enregistreur et du jour (probablement deux rames), et qu'une référence qui ignore l'enregistreur ne peut pas fonctionner. Le modèle d'IA reçoit l'enregistreur comme entrée, et la référence statistique retenue est apprise enregistreur par enregistreur.

La conclusion pratique est que **la référence statistique par enregistreur est suffisante** sur les tronçons normaux (hors watch) et consomme 0,02 Wh (étapes 3 et 4) contre 0,29 Wh pour l'IA. L'IA n'apporte un gain mesurable que sur les zones déjà agitées. Nous recommandons donc une méthode mixte.

## Limites de l'évaluation

Quatre passages de test, c'est un échantillon court : le R² de la statistique par enregistreur va de 0,34 (passage 8) à 0,89 (passage 37). Il n'y a pas de vérité terrain pour les anomalies : ce tableau mesure la qualité de la **prédiction** de vibration, pas la justesse des alertes. Enfin, le test par passage est plus optimiste qu'un test sur un autre jour, car des passages voisins se ressemblent ; nous n'avons pas chiffré cet écart. Un autre jour, ou une autre rame, serait un test plus sévère.
