# Guide de lecture des graphiques

Page : `app/charts.html` (générée par `python -m app.charts`). Capteur 1, tronçons de 20 m, arrêts et dépôt exclus. Vendredi en verts, samedi en bleus et roses.

Couleurs relevées sur le site d'Idelis (réseau de Pau), pas sur une charte officielle : vert `#02a65a`, vert-gris `#3e5959`, bleu `#0078a8`, rose `#e92c76`.

## 1. Vrms le long de la ligne
**Question** : où la ligne vibre-t-elle plus que d'habitude ?
**Lecture** : la courbe verte est la médiane du Vrms (en g) de tous les passages, regroupée par pas de 100 m. La bande claire contient 80 % des passages (du 10e au 90e centile). Les croix roses sont les 58 tronçons classés critical.
**À retenir** : une croix hors de la bande est une vibration que cet endroit ne produit pas d'habitude. Là où la bande est large, le secteur est irrégulier d'un passage à l'autre.

## 2. Carte de chaleur par passage
**Question** : la vibration tient-elle à l'endroit ou au passage ?
**Lecture** : une ligne par passage (ordre chronologique, → vers l'est, ← vers l'ouest), une colonne par 100 m. Plus le vert est foncé, plus le Vrms est élevé. L'échelle s'arrête au 98e centile pour qu'une valeur extrême n'écrase pas le reste. Case vide = pas de mesure.
**À retenir** : une bande verticale foncée est un lieu qui vibre à chaque passage. Une ligne foncée est un passage inhabituel. Les 8 premiers passages (vendredi) s'arrêtent vers 3 km : le parcours est plus court ce jour-là.

## 3. Vrms médian selon la vitesse
**Question** : la vibration dépend-elle de la vitesse ?
**Lecture** : le Vrms médian par tranche de 10 km/h, un trait par trajet (= un enregistreur).
**À retenir** : le Vrms monte avec la vitesse. Un trajet qui s'écarte des autres aux mêmes vitesses (S-B2-TM1 autour de 70 km/h) indique un enregistreur ou une zone différente. Une tranche de vitesse qui contient moins de 50 tronçons donne un point peu fiable.

## 4. Score d'anomalie z
**Question** : comment décide-t-on qu'un tronçon est anormal ?
**Lecture** : on mesure l'écart entre le Vrms d'un tronçon et sa référence statistique, puis on le divise par la dispersion habituelle du trajet : z = (anomalie − médiane) / (1,4826 × MAD). Médiane et MAD sont robustes : les chocs ne gonflent pas leur propre seuil. Seuils : watch à 4, critical à 6. L'axe vertical est logarithmique (chaque graduation = 10 fois plus de tronçons). Valeurs plafonnées à −8 et 14 pour l'affichage.
**À retenir** : la grande majorité des tronçons est près de 0 ; les queues au-delà des seuils sont les tronçons signalés.

## 5. Mesuré contre prédit
**Question** : à quel point la prédiction colle-t-elle à la mesure ?
**Lecture** : sur les passages de test (jamais vus à l'entraînement), chaque case compte les tronçons dont le Vrms mesuré (horizontal) et prédit (vertical) tombent dedans. Le trait pointillé est la prédiction parfaite. Le R² est au-dessus de chaque panneau (référence statistique `stat_rec` à gauche, IA à droite).
**À retenir** : les deux méthodes suivent la diagonale pour les vibrations basses. Pour les vibrations élevées, elles sous-estiment : sur les 2 % de tronçons les plus vibrants du test (113), le Vrms mesuré moyen est de 0,77 g, contre 0,61 g prédit par l'IA et 0,63 g par la référence statistique (dernier calcul).

## 6. Les 20 lieux les plus signalés
**Question** : quels lieux inspecter en premier ?
**Lecture** : une barre par lieu (identifiant et coordonnées GPS), longueur = tronçons signalés, dont la part rose critical et la part vert clair watch. Le survol donne le nombre de passages, de trajets et le Vrms maximal. Le tableau en dessous donne les valeurs exactes (`z1_max` : z le plus élevé ; `peak1_max` : pic le plus fort).
**À retenir** : un lieu signalé par au moins trois passages et au moins deux trajets est plus fiable qu'un lieu vu une seule fois.

## 7. R² par modèle
**Question** : quelle méthode prédit le mieux ?
**Lecture** : R² sur la validation (clair) et sur le test final (foncé). 1 = parfait, 0 = pas mieux que la moyenne. `stat_final`, `stat_bin`, `stat_loc` sont des références statistiques simples, `stat_rec` la référence par enregistreur, `ai_gbm` le modèle d'IA. La couverture (part de tronçons prédits) est dans l'info-bulle.
**À retenir** : l'IA et `stat_rec` ont des R² de 0,86 et 0,84 au test ; les autres références ont des R² de 0,07 à 0,12.

## Où l'IA et la référence statistique diffèrent (test, tronçon par tronçon)
L'IA a la plus petite erreur sur 43 % des tronçons seulement. La référence statistique est meilleure sur les trajets S-B1-TM1 et S-B1-TM2, entre 50 et 70 km/h et sur les tronçons normaux. L'IA est meilleure sur les tronçons watch (erreur 0,127 contre 0,150) et sous 30 km/h. Ces écarts n'ont pas été testés statistiquement (4 passages de test).

## Graphiques complémentaires (numérotés comme dans app/viz_options.html)

Les n° 1, 2 et 5 sont les graphiques 1, 2 et 6 ci-dessus. Les autres figurent en bas de `app/charts.html`.

### #3 Petits multiples : un panneau par trajet
Une courbe médiane par enregistreur, mêmes axes : compare les 7 trajets sans les superposer.

### #4 Carte géographique (sans fond)
Les tronçons placés par latitude/longitude, colorés par Vrms médian : on voit la ligne comme un tracé.

### #6 Boîtes à moustaches par passage
Distribution du Vrms de chaque passage : repère les passages globalement plus agités.

### #7 Violons par trajet
Forme complète de la distribution du Vrms pour chacun des 7 enregistreurs.

### #8 Carte de chaleur vitesse × position
Où et à quelle vitesse ça vibre : sépare l'effet de la vitesse de l'effet du lieu.

### #9 Densité vitesse × Vrms
Nuage de tronçons en densité : la relation générale entre vitesse et vibration, sans la position.

### #10 Courbe cumulée vendredi / samedi
Part des tronçons sous chaque niveau de Vrms : compare les deux jours d'un seul coup d'œil.

### #11 Passages dans le temps
Vrms médian de chaque passage selon l'heure : repère une dérive ou un passage à part.

### #12 Répartition des signalements (soleil)
Qui signale quoi : trajet → niveau (watch / critical), sans lire de coordonnées.

### #13 IA contre référence : erreur par trajet
Haltères : l'erreur moyenne de la référence statistique (rond) et de l'IA (carré) pour chaque trajet.

### #14 Score z le long de la ligne
Chaque tronçon anormal (z ≥ 4) est un point, hauteur = score z : lieux et gravité d'un seul regard.

### #15 Protocole de découpage : quels passages servent à quoi
Preuve visuelle qu'aucun passage de test n'a servi à entraîner : test = 2 derniers passages complets de chaque jour.

### #16 Qualité des données par trajet
Part de tronçons exploitables, suspects, mauvais ou hors passage (dépôt) : la confiance qu'on peut avoir dans chaque enregistreur.

### #17 Fiabilité : les lieux signalés le sont-ils à chaque passage ?
Pour chaque lieu traversé au moins 6 fois : part des passages où il est signalé. Un vrai défaut est signalé presque à chaque fois.
**Constat** : La plupart des lieux signalés le sont dans moins de 20 % des passages : la majorité des signalements ne se reproduisent pas.

### #18 Sensibilité du seuil d'alerte
Nombre de tronçons signalés selon le seuil z : montre si le choix de 4 (watch) et 6 (critical) est stable ou arbitraire.

### #19 Cohérence entre enregistreurs d'une même rame
Corrélation du Vrms (par passage et par 250 m) entre les 7 trajets : les capteurs d'une même sortie doivent se ressembler.
**Constat** : Les enregistreurs d'un même jour ont une corrélation de 0,5 à 0,9, sauf S-B1-TM1 contre S-B1-TM2 (0,19), à contrôler. Les cases vendredi contre samedi sont vides : aucun passage commun.

### #20 Où l'IA et la référence se trompent le long de la ligne
Erreur absolue moyenne par 500 m sur les passages de test : repère les zones difficiles à prédire.

### #21 Erreur selon la vitesse
Où chaque méthode perd en précision quand la vitesse change (test).

### #22 Biais des prédictions (erreur signée)
Mesuré − prédit : centré sur 0 = pas de biais ; décalé à droite = le modèle sous-estime les vibrations.
**Constat** : Les deux méthodes sous-estiment légèrement : biais moyen de +0,004 g (référence) et +0,011 g (IA).

### #23 Usure potentielle le long de la ligne
Indice d'endommagement (calculé dans les features) : où la voie est le plus sollicitée, avec la dispersion entre passages.

### #24 Chocs : pic contre vibration moyenne
Un tronçon peut vibrer peu en moyenne mais avoir un pic : points au-dessus du nuage = chocs isolés.

### #25 Énergie et durée par étape du pipeline
Où le calcul consomme : le modèle d'IA domine largement (journal codecarbon).

### #26 Explicabilité : variables qui comptent pour le modèle
Perte de R² quand on mélange une variable (importance par permutation, passages de test), pour chaque axe.
**Constat** : speed_mean domine pour les trois axes ; viennent ensuite la position (lat, lon), l'enregistreur et l'encodage du lieu.

### #27 Énergie contre précision : les pistes d'économie
Chaque point est un essai : énergie de l'étape IA (codecarbon) et R² de test. Plus à gauche et plus haut = mieux.
**Constat** : Le départ (1,853 Wh) et l'essai retenu B+C (0,196 Wh, R² 0,863). Données dans resultats/energy_levers.csv ; l'écart de R² entre essais (0,8557 à 0,8626) est inférieur à la variation d'un passage à l'autre, donc trop court pour conclure sur 4 passages de test.
