# Le modèle d'IA

## Ce qu'il fait

Le modèle prédit la vibration **attendue** en fonctionnement normal. L'anomalie est l'écart entre ce qui est mesuré et ce qui est attendu. Il n'utilise donc aucune étiquette de défaut : il n'y en a pas, et Alstom a confirmé que l'approche est non supervisée.

Il travaille sur des fenêtres glissantes de 1 s. Pour chaque fenêtre, trois modèles prédisent le niveau de vibration sur chacun des axes x, y et z. Le Vrms de la fenêtre est ensuite recomposé : √(x² + y² + z²). Les prédictions sont enfin regroupées par tronçon de 20 m (moyenne quadratique), qui est l'unité de comparaison avec la statistique.

## Pourquoi un gradient boosting

Nous avons retenu un `HistGradientBoosting` de scikit-learn plutôt qu'un réseau de neurones. Il gère bien les 11 variables d'entrée, il s'entraîne en 53 s sur un seul processeur, sans carte graphique, et l'importance des variables se lit directement. Pour un sujet où l'explicabilité compte et où la référence statistique atteint déjà un R² de 0,842, un réseau de neurones n'aurait pas été justifié.

## Ce qu'il reçoit en entrée

La vitesse, l'accélération, la courbure, la position le long de la ligne, la latitude et la longitude, le sens et le cap, la distance à l'arrêt le plus proche, l'enregistreur, et l'historique du lieu : la médiane du Vrms de ce lieu sur les **autres** passages. Cette dernière variable est calculée hors de l'échantillon d'apprentissage, pour ne pas laisser fuiter la cible. Aucun gyroscope, aucune température et aucun capteur 2 n'est utilisé.

## Comment il est réglé

Le test final contient les passages 7, 8, 36 et 37. Les réglages (profondeur des arbres, taille minimale des feuilles) sont choisis par validation sur des passages entiers. La configuration retenue utilise 150 itérations avec un taux d'apprentissage de 0,1. Le test n'est calculé qu'une fois.

Cette configuration a été choisie aussi pour sa sobriété. En comparant sept variantes, nous avons gardé celle qui réduit l'énergie de l'étape de 89 % (de 1,85 Wh à 0,20 Wh) sans perdre en précision (voir `energie.md`).

## Ce qu'il apprend

L'importance par permutation, calculée sur les passages de test, montre que la **vitesse** domine : mélanger cette variable fait perdre 0,93 de R², contre 0,30 au plus pour les autres variables. Viennent ensuite la position (latitude 0,30, longitude 0,23), l'historique du lieu (0,21) et le sens de marche (0,06). C'est cohérent avec ce qu'on attend : une rame vibre plus vite, et la voie n'est pas la même partout.

## Résultats et limites

Les scores sont dans `evaluation_et_resultats.md` : R² de 0,863 au tronçon, à égalité avec la référence statistique par enregistreur. Trois réserves sont à garder en tête.

- Nous interprétons « vibration sur 3 axes » comme le niveau rms par axe et par fenêtre de 1 s, et non comme la forme d'onde brute.
- Vendredi et samedi viennent probablement de deux rames différentes : un écart de niveau entre jours n'est pas forcément un défaut d'étalonnage.
- Sans vérité terrain, un écart n'est pas un défaut.

## Fichiers produits

Les modèles entraînés sont `models/gbm_rms_x.joblib`, `_y` et `_z`. Les prédictions et les scores sont écrits dans `data/results/` (`predictions.csv`, `cv_metrics.csv`, `ml_feature_importance.csv`). Pour relancer : `python -m src.ml.model`, ou la section « modèle d'IA » du notebook principal.
