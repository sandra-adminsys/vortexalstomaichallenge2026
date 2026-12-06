# Les méthodes, et pourquoi nous les avons choisies

Ce document décrit chaque choix technique avec sa raison et sa limite. Quand une valeur a été fixée par raisonnement et non ajustée sur les données, nous le disons. Les accélérations sont en g, les distances en mètres et les vitesses en km/h.

## Le Vrms et les autres indicateurs

Pour chaque tronçon de 20 m, nous calculons le rms de chaque axe, puis le **Vrms** qui les réunit :

> Vrms = √(rms_x² + rms_y² + rms_z²)

C'est la formule du sujet. Il décrit le niveau de vibration soutenu. Pour repérer les chocs isolés, que la moyenne efface, nous gardons aussi le **pic** (la norme maximale de l'accélération filtrée sur le tronçon) et le **facteur de crête** (pic divisé par Vrms). Un tronçon est marqué comme choc quand son pic dépasse la médiane des pics plus cinq fois l'écart absolu médian (MAD, multiplié par 1,4826 pour être comparable à un écart-type). Les pics ont une distribution à queue lourde : une moyenne et un écart-type seraient gonflés par les chocs que l'on cherche, alors que médiane et MAD y résistent. Le coefficient 5 est raisonné, pas calé sur des défauts connus.

L'**indice de dommage** relatif vaut `R × Vrms² × durée`, où R mesure la répétabilité du lieu (nombre de passages divisé par sa médiane). C'est la formule du sujet. Il sert à comparer des lieux entre eux, pas à prévoir une durée de vie.

## Nettoyage et passages

Le détail des corrections est dans `donnees_et_qualite.md`. Trois choix méritent d'être expliqués.

Le **filtre passe-haut** est un Butterworth d'ordre 4 à 0,5 Hz, appliqué dans les deux sens (phase nulle) pour que les pics restent alignés sur le GPS. Il retire la gravité et les mouvements lents. Le test de sensibilité montre que ce choix n'est pas critique : de 0,2 à 1 Hz, le classement des tronçons est pratiquement identique (voir `sensibilite_des_seuils.md`).

La **position le long de la ligne** est donnée par la première composante principale des positions GPS. La ligne suit un axe unique de 5,4 km, donc un seul nombre suffit pour dire où l'on est, sans carte. L'axe est sauvegardé pour rester stable quand de nouvelles données arrivent.

Les **demi-tours** sont détectés avec une hystérésis : un demi-tour n'est confirmé que si la position recule de plus d'un kilomètre. Un simple test de changement de sens réagirait aux petites variations de vitesse.

## Le lieu

Les grilles de 20 m ne tombent pas au même endroit d'un enregistreur à l'autre. Pour comparer le même endroit, nous regroupons les tronçons par position : même lieu si les milieux sont à 10 m ou moins et les caps à 30° ou moins (les deux sens de circulation sont des lieux différents). Le regroupement part de centres, ce qui évite l'effet de chaîne où des voisins successifs fondraient toute la ligne en un seul lieu. Il produit un identifiant `location_id`.

## La référence statistique

Elle répond à la question : quelle vibration est habituelle à cet endroit ? Pour un tronçon, la valeur attendue est la médiane du Vrms du même lieu sur les **autres passages**, avec repli sur la médiane de la tranche de vitesse (par pas de 10 km/h) quand le lieu a moins de 2 observations. Nous l'apprenons **par enregistreur** (méthode appelée `stat_rec`), car deux capteurs ne sont pas posés au même endroit et n'ont pas le même niveau. Les passages à moins de 10 km/h sont exclus de la référence (démarrage, freinage).

Trois variantes plus simples ont servi de points de comparaison : une régression robuste de log Vrms sur log vitesse, une médiane par tranche de vitesse, et une médiane par lieu. Elles montrent que **le lieu explique plus que la vitesse seule** (R² de 0,118 pour la médiane par lieu contre 0,072 pour la tranche de vitesse), et que la référence par enregistreur est la bonne référence à battre.

## Le score d'anomalie et les niveaux d'alerte

L'écart d'un tronçon est la différence entre la valeur mesurée et la valeur attendue. Pour le comparer à une échelle commune, nous calculons un score z robuste, séparément pour chaque enregistreur :

> z = (écart − médiane des écarts) / (1,4826 × MAD des écarts)

Deux niveaux en découlent.

- **watch** : z supérieur à 4, ou supérieur à 3 sur deux tronçons consécutifs. Un défaut de voie s'étend sur plus de 20 m, donc deux valeurs modérées de suite sont plus convaincantes qu'un pic isolé.
- **critical** : z supérieur à 6, ou supérieur à 4 sur deux tronçons consécutifs, **et** confirmé par un autre enregistreur, qui doit être au moins en watch au même lieu et au même passage. Un tronçon à plus de 30 m de la trace habituelle ne peut pas être critical, car son GPS est douteux.

Les seuils 3, 4 et 6 sont raisonnés. Il n'existe aucune vérité terrain qui permettrait de les calibrer, ce qui est aussi la raison pour laquelle nous ne calculons pas de score F1.

## Ce que nous n'avons pas fait, volontairement

Nous n'avons pas utilisé d'analyse fréquentielle (FFT) : elle aurait aidé à séparer chocs et vibrations récurrentes, mais n'était pas nécessaire pour des indicateurs au tronçon. Nous n'avons comblé aucun trou du signal, pour ne pas inventer d'anomalies. Aucun seuil n'a été réglé en regardant les passages de test : si on en change un, il faut le faire avec les passages de validation seulement.
