# Tests et relance sur de nouvelles données

Le projet doit fonctionner sur un nouveau jeu de données sans modifier le code. Ce document dit ce qui a été vérifié et ce qui ne l'a pas été.

## Les tests automatiques

Cinq tests se lancent sans les CSV bruts (voir `COMMENT_LANCER.md`) : `test_splits.py` (aucun passage de test n'est vu à l'apprentissage, y compris avec une fuite provoquée exprès), `test_levels.py` (niveaux watch et critical), `test_ml.py` (le modèle), `test_energy.py` (la mesure d'énergie) et `test_second_dataset.py` (voir plus bas). Un sixième, `test_rerun.py <csv>`, demande un fichier brut.

## Relance sur un nouveau fichier

`test_rerun.py` a été exécuté sur un fichier brut du jeu, sans écrire dans `data/processed/`.

| Cas | Résultat |
|---|---|
| Copie du CSV sous un autre nom, avec un autre nom d'enregistreur | Réussi : mêmes 2 329 tronçons, mêmes valeurs, seul le nom change |
| Colonne `accz1` supprimée | Réussi : arrêt avec un message qui dit quelle colonne manque et où ajouter l'alias |
| `latitude` et `longitude` renommées `lat` et `lon` | Réussi : acceptées via `COLUMN_ALIASES`, sans changer le code |
| Tronçon en double | Réussi : erreur de schéma explicite |

Le test a révélé un défaut, corrigé : le code plantait quand aucun enregistreur du lot n'avait d'arrêt, ce qui est le cas des enregistreurs B2 qui ne mesurent pas à l'arrêt. Les arrêts sont désormais facultatifs. Le code ne dépend jamais du nom de fichier : le nom de l'enregistreur vient de l'option `--trip` (ou de l'interface), et la date de la colonne `time`.

## Préparation d'un second jeu

`test_second_dataset.py` simule un second jeu à partir des tronçons existants.

| Cas | Résultat |
|---|---|
| Même rame, un autre jour | Réussi : les passages déjà numérotés gardent leur numéro |
| Une autre rame qui roule en même temps | Réussi, après correction : le découpage en passages plantait car les deux rames étaient mélangées dans la même série |
| Même capteur, autre fichier, même nom | Réussi : la date réelle est ajoutée au nom, un nom en conflit est refusé, `--overwrite` force |

## Ce qui n'est pas testé

Un fichier de schéma vraiment différent (autres noms d'accéléromètres, autre séparateur). Le séparateur est un paramètre (`Config.sep`) et les noms de colonnes sont des alias, mais aucun fichier réel de ce type n'a été essayé.
