# Guide Power BI : construire le rapport en trois pages

| Fichier | Rôle |
|---|---|
| [energy_forecast.xlsx](energy_forecast.xlsx) | Toutes les tables : nos résultats seulement, aucun chiffre original de TEPCO ni aucun prix |
| [measures.dax](measures.dax) | Toutes les formules |
| [check_values.md](check_values.md) | Les résultats attendus, calculés sans Power BI |
| [theme.json](theme.json) | Les couleurs |

**La question du rapport :** un fournisseur d'électricité peut-il se fier à cette prévision, et quand doit-il se méfier ?

**Déjà fait dans [report/energy_forecast.pbip](report/energy_forecast.pbip) :** les trois pages. Leurs chiffres ont été vérifiés dans
Power BI les 1er et 2 janvier 2027. **Il te reste la partie 5 :** relire les titres et écrire la conclusion de la page 1.

Pour commencer : ferme les autres rapports (mémoire), ouvre le fichier, puis clique sur **Home > Refresh** (*Accueil > Actualiser*).
Le bouton du bandeau jaune ne charge que les tables vides : il ne suffit pas après une mise à jour.
Les parties 1 à 3 restent ici pour que tu puisses les expliquer. En cas d'erreur, copie le message.

## 1. Importer les données

1. Ouvre un rapport vide. Dans *File > Options and settings > Options > Current file > Data load* (*Fichier > Options et paramètres >
   Options > Fichier actif > Chargement des données*), décoche **Auto date/time** (*Date/heure automatique*).
2. *Home > Excel workbook* (*Accueil > Classeur Excel*), puis choisis `energy_forecast.xlsx`.
3. Coche les **8 tables** (en-tête bleu), pas les feuilles. Clique sur **Load** (*Charger*).

## 2. Relier les tables

Dans la vue **Model** (*Modèle*), il doit y avoir **5 liens**, tous « un à plusieurs » (1 → \*), avec un filtre dans un seul sens.
Ajoute ceux qui manquent et supprime les autres.

| Depuis | Colonne | Vers |
|---|---|---|
| `dim_date` | `date` | `fact_errors`, `fact_cost`, `fact_daily` |
| `dim_forecast` | `forecast` | `fact_errors`, `fact_cost` |

`fact_intervals`, `fact_next_day` et `key_measures` restent sans lien.

Trie trois colonnes avec *Column tools > Sort by column* (*Outils de colonne > Trier par colonne*) : `month_name` par `month_number`,
`weekday_name` par `weekday_number`, et `dim_forecast[forecast]` par `sort_order`.

## 3. Ajouter les formules et les vérifier

1. Ouvre la vue **DAX query** (*Requête DAX*), colle tout `measures.dax`, puis clique sur **Run** (*Exécuter*).
2. **Compare avec [check_values.md](check_values.md).** Un écart vient presque toujours d'un lien manquant.
3. Si tout est juste, clique sur **Update model with changes** (*Mettre à jour le modèle avec les modifications*).
4. Mets en pourcentage, avec une décimale : `Average error %`, `Model error %`, `Error avoided`, `Days won`, `Inside the interval`.
   Une décimale pour `Next peak GW` et les deux coûts. Zéro décimale pour les MW.
5. *View > Themes > Browse for themes* (*Affichage > Thèmes > Rechercher des thèmes*) : choisis `theme.json`.

## 4. Construire les pages

Chaque titre dit **ce qu'il faut retenir**. Modèle en bleu, règle simple en orange, sur toutes les pages.

### Page 1. Peut-on s'y fier ? (déjà construite, titres à relire)

Filtre de page : `dim_date[period]` = *Final test*.

| Visuel | Champs | Résultat attendu |
|---|---|---|
| 4 cartes | `Model error %`, `Model error MW`, `Rule error MW`, `Days won` | 2,9 % ; 929 ; 2 264 ; 85,8 % |
| Courbes | X : `dim_date[month_start]` ; Y : `Model error MW`, `Rule error MW` | Le modèle est plus bas tous les mois |
| Barres horizontales | Y : `dim_forecast[forecast]` ; X : `Average error MW` | La règle « même heure la semaine dernière » est la pire |

Titre proposé : *Model error is less than half the simple rule's, on a year it had never seen*.

### Page 2. Quand faut-il se méfier ? (construite)

Même filtre de page.

| Visuel | Champs | Ce qu'on doit voir |
|---|---|---|
| Matrice en couleurs | Lignes : `month_name` ; colonnes : `weekday_name` ; valeurs : `Model error MW`, fond en dégradé | Août (1 528) et septembre (1 369) ressortent. Chaque case ne contient que 4 ou 5 jours |
| Tableau des pires jours | `date`, `weekday_name`, `kind_of_day`, `Model error MW`, `Rule error MW` ; filtre du visuel : `Model error MW` > 3 000 | 5 jours. Le 27 août (5 292) explique la case la plus foncée |
| Barres horizontales | Y : `kind_of_day` ; X : `Model error MW`, `Rule error MW` | 1 292 autour d'Obon et du Nouvel An, contre 3 245 pour la règle |
| Barres horizontales | Y : `fact_intervals[group]` ; X : `Inside the interval` ; filtres du visuel : `promise` = 0,8 et `group_type` = *Day* ; ligne constante à 0,8 | 64,4 % les jours fériés en semaine |

Pas de segment par saison : il ne filtrerait pas le graphique des intervalles, qui n'a pas de dates.

### Page 3. Combien ça coûte, et demain ? (construite)

Pas de filtre de page.

| Visuel | Champs | Résultat attendu |
|---|---|---|
| 2 cartes | `Model cost`, `Rule cost` | 69,7 et 120,1 millions de yens |
| Courbes cumulées | X : `dim_date[date]` ; Y : `Model cost to date`, `Rule cost to date` ; filtre du visuel : `period` = *Development year* | La règle simple est moins chère fin août (25,2 contre 42,4). Septembre renverse le total |
| 3 cartes | `Next day`, `Next peak GW`, `Live days scored` | Le jour de la dernière prévision, sa pointe (moyenne d'une heure), et les prévisions faites à l'heure puis notées |
| Courbes | X : `fact_next_day[start]` ; Y : `Next forecast GW`, `Next low GW`, `Next high GW` | La prévision entre les deux limites de l'intervalle à 80 % |

**Texte écrit sous les coûts, à garder :** « Invented retailer with 1% of the area. The saving is not statistically proven: most of it comes from
September. » Sans cette phrase, la page dirait plus que ce que l'étude prouve.

## 5. Choix à faire toi-même

1. Relire le titre de chaque graphique et le réécrire avec tes mots si besoin.
2. La phrase de conclusion de la page 1, en une ligne, pour un responsable des achats.

## 6. Mettre à jour

Les prévisions de chaque matin arrivent sur la branche `energy-daily` : il faut d'abord les copier dans `data/daily/`.
`python src/powerbi.py` lit la dernière prévision et réécrit le classeur. Ferme Excel avant. Dans Power BI, clique sur **Refresh**
(*Actualiser*), puis compare de nouveau avec `check_values.md`.

Le rapport est au format projet (`.pbip`) dans `dashboard/report/`, comme pour le projet automobile. Enregistre avec Ctrl + S.
