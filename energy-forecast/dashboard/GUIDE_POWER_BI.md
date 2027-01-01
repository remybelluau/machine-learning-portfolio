# Guide Power BI : construire le rapport en trois pages

| Fichier | Rôle |
|---|---|
| [energy_forecast.xlsx](energy_forecast.xlsx) | Toutes les tables : nos résultats seulement, aucun chiffre original de TEPCO ni aucun prix |
| [measures.dax](measures.dax) | Toutes les formules |
| [check_values.md](check_values.md) | Les résultats attendus, calculés sans Power BI |
| [theme.json](theme.json) | Les couleurs |

**La question du rapport :** un fournisseur d'électricité peut-il se fier à cette prévision, et quand doit-il se méfier ?

**Déjà fait dans [report/energy_forecast.pbip](report/energy_forecast.pbip) :** les parties 1 à 3 et la page 1. Les formules ont été vérifiées dans
Power BI le 1er janvier 2027 : elles donnent les valeurs de `check_values.md`. **Il te reste les pages 2 et 3 (partie 4) et les choix de la partie 5.**

Pour commencer : ferme les autres rapports (mémoire), ouvre le fichier, puis clique sur **Refresh now** (*Actualiser maintenant*).
Les parties 1 à 3 restent ici pour que tu puisses les expliquer. En cas d'erreur, copie le message.

## 1. Importer les données

1. Ouvre un rapport vide. Dans *File > Options and settings > Options > Current file > Data load* (*Fichier > Options et paramètres >
   Options > Fichier actif > Chargement des données*), décoche **Auto date/time** (*Date/heure automatique*).
2. *Home > Excel workbook* (*Accueil > Classeur Excel*), puis choisis `energy_forecast.xlsx`.
3. Coche les **7 tables** (en-tête bleu), pas les feuilles. Clique sur **Load** (*Charger*).

## 2. Relier les tables

Dans la vue **Model** (*Modèle*), il doit y avoir **5 liens**, tous « un à plusieurs » (1 → \*), avec un filtre dans un seul sens.
Ajoute ceux qui manquent et supprime les autres.

| Depuis | Colonne | Vers |
|---|---|---|
| `dim_date` | `date` | `fact_errors`, `fact_cost`, `fact_daily` |
| `dim_forecast` | `forecast` | `fact_errors`, `fact_cost` |

`fact_intervals` et `key_measures` restent sans lien.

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

### Page 2. Quand faut-il se méfier ?

Même filtre de page.

| Visuel | Champs | Ce qu'on doit voir |
|---|---|---|
| Matrice en couleurs | Lignes : `month_name` ; colonnes : `weekday_name` ; valeurs : `Model error MW`, avec mise en forme conditionnelle | Août et septembre ressortent |
| Barres | X : `kind_of_day` ; Y : `Model error MW` | Les dates autour d'Obon et du Nouvel An sont plus difficiles |
| Barres horizontales | Y : `fact_intervals[group]` ; X : `Inside the interval` ; filtres du visuel : `promise` = 0,8 et `group_type` = *Day* ; ligne constante à 0,8 | 64 % les jours fériés en semaine |

### Page 3. Combien ça coûte, et demain ?

Pas de filtre de page.

| Visuel | Champs | Résultat attendu |
|---|---|---|
| 2 cartes | `Model cost`, `Rule cost` | 69,7 et 120,1 millions de yens |
| Courbes | X : `month_start` ; Y : `Model cost`, `Rule cost` ; filtre du visuel : `period` = *Development year* | Septembre 2025 pèse très lourd |
| 3 cartes | `Next day`, `Next peak GW`, `Live days scored` | Le jour de la dernière prévision |

**Texte à écrire à côté des coûts :** « Invented retailer with 1% of the area. The saving is not statistically proven: most of it comes from
September. » Sans cette phrase, la page dirait plus que ce que l'étude prouve.

## 5. Choix à faire toi-même

1. Le titre de chaque graphique, avec tes mots.
2. Un segment (*slicer*) par saison, utile ou non sur la page 2 ?
3. La phrase de conclusion de la page 1, en une ligne, pour un responsable des achats.

## 6. Mettre à jour

`python src/powerbi.py` lit la dernière prévision et réécrit le classeur. Ferme Excel avant. Dans Power BI, clique sur **Refresh**
(*Actualiser*), puis compare de nouveau avec `check_values.md`.

Le rapport est au format projet (`.pbip`) dans `dashboard/report/`, comme pour le projet automobile. Enregistre avec Ctrl + S.
