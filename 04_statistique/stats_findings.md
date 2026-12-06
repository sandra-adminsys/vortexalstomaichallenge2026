# Constats statistiques

Ce document résume ce que montre l'étude statistique sur le jeu complet : 70 705 tronçons de 20 m, 7 enregistreurs, 38 passages. La méthode est décrite dans `../02_methodologie/methodes.md`, les scores dans `../02_methodologie/evaluation_et_resultats.md`.

Pour relancer : `python -m src.features.run`, puis `python -m src.stats.findings`. Les tables sont dans `resultats/`.

## La référence statistique

Pour chaque tronçon, nous comparons la vibration mesurée à celle qu'on attend en cet endroit, d'après les autres passages. Le lieu explique beaucoup plus que la vitesse seule : une médiane par lieu et par enregistreur atteint un R² de 0,84 sur les passages de test, contre 0,07 à 0,12 pour les références qui ignorent l'enregistreur ou ne regardent que la vitesse. La référence statistique par enregistreur est donc une base solide, que l'IA ne dépasse que de peu.

## Ce que signalent les alertes

Le jeu complet compte **2 258 tronçons en niveau watch** et **58 en niveau critical**, répartis sur **43 lieux**. Les critical se concentrent sur quelques enregistreurs : 19 pour `S-B2-TM1`, 14 pour `S-B1-TM1`, 9 pour `T2-B2-TM1` et 7 chacun pour `S-B1-TM2` et `S-B2-TM2`. Le passage 9 à lui seul en porte 22, ce qui suggère un passage inhabituel (vitesse ou conditions) à examiner avant de conclure. Les critical se situent surtout à vitesse élevée (médiane de 78 km/h).

## Les lieux les plus signalés

Les dix premiers lieux du classement (`resultats/top20_flagged_locations.csv`) sont classés d'abord par nombre de critical, puis par nombre de passages et d'enregistreurs concernés.

| Lieu | Longitude | Signalés | Critical | Enregistreurs | Passages | Pic max (g) | Vitesse (km/h) |
|---|---|---|---|---|---|---|---|
| 1182 | −0,3134 | 8 | 2 | 5 | 7 | 2,89 | 23 |
| 308 | −0,3494 | 6 | 2 | 2 | 5 | 1,32 | 48 |
| 1337 | −0,3132 | 5 | 2 | 4 | 4 | 1,99 | 19 |
| 165 | −0,3132 | 5 | 2 | 4 | 4 | 2,04 | 31 |
| 318 | −0,3519 | 6 | 2 | 2 | 4 | 0,98 | 66 |
| 1179 | −0,3141 | 4 | 2 | 2 | 3 | 2,52 | 16 |
| 321 | −0,3526 | 4 | 2 | 2 | 3 | 0,71 | 70 |
| 322 | −0,3529 | 4 | 2 | 2 | 3 | 0,65 | 70 |
| 449 | −0,3843 | 3 | 2 | 3 | 2 | 0,94 | 48 |
| 397 | −0,3714 | 3 | 2 | 2 | 2 | 1,32 | 86 |

Deux zones ressortent. La première, autour de la longitude −0,313, est lente (de 15 à 30 km/h) et sort les pics les plus forts (jusqu'à 2,9 g), vus par cinq enregistreurs sur sept passages : c'est le signal le plus convaincant. La seconde, entre −0,353 et −0,349, est rapide (de 48 à 70 km/h).

## Un signal qui ne se répète pas toujours

Parmi les lieux traversés au moins six fois, **85 % ne sont signalés que dans moins de 20 % des passages**. Un lieu signalé une fois n'est donc pas un défaut établi : la plupart des alertes sont ponctuelles. C'est la raison pour laquelle nous présentons les alertes comme des pistes à vérifier, et la répétition d'un signalement comme le meilleur indice.

## Réserves

1. Les enregistreurs ne sont pas posés au même endroit (bogie 1 ou 2, moteur 1 ou 2) et leurs niveaux diffèrent. Le z est calculé par enregistreur pour limiter l'effet, mais l'hypothèse d'une pose comparable n'est pas validée. Les deux enregistreurs d'un même bogie du samedi ne sont corrélés qu'à 0,19.
2. Les seuils 3, 4 et 6 sont des seuils de statistique robuste, pas de maintenance : ils ne sont calibrés sur aucun défaut connu.
3. L'indice de dommage est relatif et n'a pas d'interprétation mécanique.
4. Deux passages voisins se ressemblent beaucoup, donc un test par passage est un peu plus optimiste qu'un test sur un autre jour.
5. Un tronçon à plus de 30 m de la trace habituelle ne peut pas être critical : son GPS est douteux. Il reste en watch.

## Figures

Dans `figures/` : `vrms_vs_speed.png`, `anomaly_z_hist.png`, `score_stats_s1.png`, ainsi que les figures de qualité des données et les tableaux de sensibilité (`sensitivity_*.csv`). Le guide de lecture est `charts_guide.md`.
