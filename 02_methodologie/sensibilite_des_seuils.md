# Sensibilité des seuils

Plusieurs paramètres ont été fixés par raisonnement, faute de vérité terrain. Ce document montre ce qui change quand on les déplace, pour que le lecteur juge si le choix est fragile.

Ces tests ont été faits sur le **premier jeu** (vendredi, 8 passages, 3 enregistreurs, deux capteurs à l'époque). Les valeurs exactes ont donc bougé depuis, mais les conclusions de stabilité restent celles que nous utilisons. Le script est `python -m src.stats.sensitivity [cutoff|shock|anomaly|all]`.

## Comment juger sans vérité terrain

Aucun test ici ne prouve qu'un seuil est « juste ». Nous mesurons deux choses.

- **La stabilité** : la liste des tronçons les plus sollicités change-t-elle quand le paramètre change ?
- **La reproductibilité** : parmi les tronçons signalés par un enregistreur, quelle part l'est aussi par un autre, au même endroit et au même passage ? Les capteurs sont sur la même rame, donc cet accord est une preuve indépendante. Le « lift » compare cet accord à ce que donnerait le hasard. C'est une borne basse, car les capteurs sont sur des moteurs différents.

## Fréquence du filtre passe-haut : pas critique

Nous avons refait tout le nettoyage avec cinq fréquences de coupure. Le nombre de tronçons ne change pas et le taux de tronçons exploitables non plus (94,0 %).

| Coupure | Vrms médian (g) | Mêmes 5 % de tronçons les plus vibrants | Mêmes 5 % de pics les plus forts |
|---|---|---|---|
| 0,2 Hz | 0,1505 | 98,6 % | 98,9 % |
| **0,5 Hz (retenu)** | **0,1502** | 100 % | 100 % |
| 1 Hz | 0,1496 | 97,2 % | 97,4 % |
| 2 Hz | 0,1489 | 94,9 % | 90,6 % |
| 5 Hz | 0,1462 | 94,3 % | 86,6 % |

De 0,2 à 1 Hz, au moins 97,2 % des 5 % de tronçons les plus vibrants restent les mêmes : les zones critiques ne dépendent donc pas de ce choix. Le filtre retire la gravité, et le Vrms médian ne baisse que de 2,7 % entre 0,5 et 5 Hz (0,1502 g à 0,1462 g) : l'énergie de vibration est donc au-dessus de 5 Hz. Le pic est l'indicateur le plus sensible, parce qu'une coupure haute entame la forme des chocs. Au-delà de 2 Hz, il commence à changer. Nous gardons 0,5 Hz.

## Seuil de choc k (retenu : 5)

Un tronçon est un choc quand son pic dépasse la médiane des pics plus k fois le MAD. Plus k est grand, moins il y a de chocs signalés, et plus l'accord entre enregistreurs augmente (de 10 % à 23 % entre k = 3 et k = 10 pour le capteur 1). Au-delà de k = 6, il reste trop peu d'événements (17 à 41) pour conclure. À k = 3, on mélange des vibrations ordinaires. Nous gardons k = 5 : c'est un compromis entre la quantité d'événements et leur fiabilité.

## Règle d'anomalie (retenu : z > 4, ou z > 3 deux fois de suite)

Nous avons comparé six couples de seuils, de 3 et 2 jusqu'à 8 et 5. La règle retenue signale environ 5 % des tronçons. Seuls 7 % de ces signalements sont confirmés par un autre enregistreur, ce qui vaut le double du hasard, mais reste bas. Resserrer les seuils n'améliore pas ce taux de façon nette (il reste entre 3 % et 9 %). Le problème ne vient donc pas du seuil mais du fait qu'un signalement isolé est un bruit de mesure fréquent.

C'est la raison d'être des **deux niveaux** : *watch* garde la règle ci-dessus, et *critical* exige un z plus élevé (> 6, ou > 4 deux fois) **et** la confirmation d'un autre enregistreur. Sur le jeu complet, cela donne 2 258 tronçons watch et 58 critical sur 43 lieux.

## Distance maximale à la trace habituelle (retenu : 30 m)

Un tronçon critical doit rester à moins de 30 m de la trace habituelle de la voie, sinon son GPS est douteux et il reste watch. Sur le premier jeu, le nombre de critical vaut 31 à 10 m, 39 à 20 m et à 30 m, 40 à 40 m, et 44 sans limite. De 20 à 30 m le résultat est identique, donc le choix est stable. En dessous de 15 m, la dispersion normale du GPS retire de vrais critical. Au-dessus de 40 m, une zone douteuse revient.

## Ce qu'il faut en retenir

Le filtre à 0,5 Hz et k = 5 sont sans risque. La règle d'anomalie seule est bruitée, d'où la confirmation par un second enregistreur pour le niveau critical. Les résultats ne prouvent pas qu'un défaut existe : un accord entre capteurs est un indice qu'un événement réel s'est produit, pas une preuve. Enfin, un seul jeu et une seule soirée ont été testés : un paramètre qui ne joue qu'un autre jour passerait inaperçu.
