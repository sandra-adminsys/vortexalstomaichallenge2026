# Les données et leur qualité

## Ce que contiennent les fichiers

Alstom a fourni deux jours de mesures du métro de Pau, soit sept enregistreurs : trois le vendredi (noms commençant par `T2-`) et quatre le samedi (`S-`). Chaque enregistreur est un capteur posé sur un moteur de la rame. Il mesure l'accélération sur trois axes à 200 Hz et la position GPS à 10 Hz. Le nom d'un enregistreur se lit ainsi : `S-B1-TM2` veut dire samedi, bogie 1, moteur 2.

Le capteur 2 de chaque datalogger est ignoré. Alstom a confirmé qu'il est installé mais non utilisé. Toute l'étude repose donc sur le capteur 1.

Deux faits importants sont à connaître avant de lire les résultats :

- **Les trois fichiers du vendredi sont la même sortie vue par trois capteurs.** Leurs enregistrements se recouvrent dans le temps et leurs positions GPS coïncident (écart médian de 10 à 14 m). Ce ne sont pas trois sorties indépendantes. C'est pour cela que le découpage entre apprentissage et test se fait par passage (voir `evaluation_et_resultats.md`), jamais par fichier.
- **Les dates inscrites dans les noms de fichier sont fausses.** Elles indiquent 1970 ou le 25 août, alors que l'enregistrement du vendredi date du 24 août au soir. Seul le champ `time` (heure Unix, UTC) est fiable, et c'est lui seul que le code utilise.

Vendredi et samedi viennent probablement de deux rames différentes. Les niveaux de vibration ne sont donc pas directement comparables d'un jour à l'autre, ce qui motive une référence statistique par enregistreur.

## Ce que nous avons nettoyé

Chaque correction a un but précis : éviter qu'une mesure fausse fabrique une fausse alerte.

On remet d'abord les lignes dans l'ordre du temps, et on supprime les horodatages en double (de 340 à 1 680 lignes par fichier, sur 469 420 à 5 750 720 lignes brutes). Les vitesses impossibles sont annulées : le fichier du vendredi contenait des pointes jusqu'à 320 km/h, qui sont des erreurs GPS, alors que la vitesse normale de la ligne plafonne vers 86 km/h. Les sauts de position GPS sont retirés en comparant chaque point à la médiane des positions voisines (écart de plus de 15 m). La colonne de vitesse a été vérifiée contre la vitesse déduite du GPS : le rapport vaut 3,58, ce qui confirme des km/h.

Le signal d'accélération passe ensuite dans un filtre passe-haut de 0,5 Hz, qui retire la gravité et les mouvements lents de la rame. On ne comble aucun trou de plus de 0,1 s : combler un trou de plus de 0,1 s reviendrait à inventer des vibrations. Les arrêts en station sont repérés (vitesse lissée inférieure à 1 km/h) et exclus du découpage.

Les mesures sont enfin découpées en **tronçons de 20 m** d'après la distance GPS cumulée, et en fenêtres glissantes de 1 s pour le modèle d'IA. Les paramètres de ce nettoyage sont tous regroupés dans la classe `Config` de `src/cleaning/metro_cleaning.py` : aucun n'est caché ailleurs.

## Combien de mesures sont exploitables

Chaque tronçon reçoit une étiquette : `ok`, `suspect` (utilisable avec prudence, par exemple à cause d'un effet de bord du filtre) ou `bad` (moins de 40 échantillons, couverture sous 50 % ou trou de plus d'une seconde). Les tronçons de dépôt ou de manœuvre sont marqués « hors passage ». Seuls les tronçons `ok` servent à apprendre.

| Enregistreur | Exploitable | Suspect | Mauvais | Hors passage |
|---|---|---|---|---|
| S-B1-TM1 | 95,8 % | 1,2 % | 1,8 % | 1,2 % |
| S-B1-TM2 | 95,4 % | 1,5 % | 2,1 % | 0,9 % |
| S-B2-TM1 | 94,4 % | 2,1 % | 2,6 % | 0,9 % |
| S-B2-TM2 | 95,5 % | 1,4 % | 2,2 % | 0,9 % |
| T2-B1-TM2 | 78,5 % | 2,2 % | 4,8 % | 14,5 % |
| T2-B2-TM1 | 93,5 % | 1,8 % | 1,5 % | 3,2 % |
| T2-B2-TM2 | 88,9 % | 1,4 % | 2,0 % | 7,7 % |

Au total, 70 705 tronçons de 20 m. Les enregistreurs du samedi sont tous au-dessus de 94 %. Le moins bon, `T2-B1-TM2`, perd 14,5 % de ses tronçons, hors passage : mesures prises au dépôt avant ou après le service. Les tronçons `bad` viennent de moins de 40 échantillons, d'une couverture sous 50 % ou d'un trou de plus d'une seconde. Les `suspect` viennent d'un tronçon de moins de 16 m, d'un trou de 1 s ou moins, de plus de 10 % de lignes interpolées, de plus de 20 % de bord de filtre ou d'une saturation.

## Quelques particularités du premier jeu (vendredi)

- Les enregistreurs `B2` ne mesurent pas à l'arrêt : leur vitesse minimale est d'environ 16 km/h. Les arrêts en station n'y sont donc pas connus.
- Un enregistreur a une pause de 35 minutes au milieu de sa session. Elle n'est pas comblée.
- Au repos, la norme brute du capteur 1 vaut environ 1,4 g au lieu de 1 g : un décalage d'étalonnage ou d'axe. Il est sans effet ici, car le filtre retire toute composante constante, mais il est à signaler à Alstom.
- Aucune saturation du capteur n'a été observée.

## Les passages

Un **passage** est une traversée de la ligne dans un sens, d'un terminus à l'autre (environ 5,4 km). On les détecte à partir de la position le long de l'axe de la ligne : un demi-tour est confirmé quand la position recule de plus d'un kilomètre depuis son maximum. Le jeu complet compte 38 passages (8 le vendredi, 30 le samedi). Un passage reçoit le même numéro pour tous les enregistreurs de la même sortie, et les passages incomplets ou de dépôt reçoivent −1 et ne servent jamais à un test.

Une limite à garder en tête : deux passages voisins partagent la même rame, les mêmes conditions et la même soirée, donc leurs mesures sont corrélées. Un test par passage est donc plus optimiste qu'un test sur un autre jour (écart non chiffré).
