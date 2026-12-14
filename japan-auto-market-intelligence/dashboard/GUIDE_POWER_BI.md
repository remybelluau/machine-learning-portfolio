# Guide Power BI : construire le rapport en six pages

Temps estimé : deux à trois heures la première fois. Les noms de menus sont donnés en anglais, puis en français ; ils peuvent
changer un peu selon la version.

| Fichier | Rôle |
|---|---|
| [auto_market.xlsx](auto_market.xlsx) | Toutes les tables du rapport (données publiques) |
| [measures.dax](measures.dax) | Toutes les formules |
| [check_values.md](check_values.md) | Les résultats attendus, calculés sans Power BI |
| [theme.json](theme.json) | Les couleurs du projet |

> **Non testé dans Power BI.** Les formules ont été relues et leurs noms de colonnes vérifiés automatiquement, mais pas
> exécutées. L'étape 4 sert justement à les contrôler.

## 1. Installer et préparer

1. Installe **Power BI Desktop** (gratuit) depuis le Microsoft Store.
2. Ouvre un rapport vide. Dans *File > Options and settings > Options > Current file > Data load* (*Fichier > Options et
   paramètres > Options > Fichier actif > Chargement des données*), décoche **Auto date/time** (*Date/heure automatique*).
   Sinon, Power BI crée ses propres dates à la place de `dim_date`.

## 2. Importer les données

1. *Home > Excel workbook* (*Accueil > Classeur Excel*), puis choisis `dashboard/auto_market.xlsx`.
2. Chaque table apparaît deux fois : la **table** (en-tête bleu) et la feuille. Coche les **18 tables**, pas les feuilles.
3. Clique sur **Load** (*Charger*).

## 3. Relier les tables

Ouvre la vue **Model** (*Modèle*). Power BI crée souvent les liens seul. Il doit y en avoir **18**, tous de type « un à
plusieurs » (1 → \*), avec un filtre dans un seul sens, de la table `dim_` vers l'autre.

| Depuis | Colonne | Vers |
|---|---|---|
| `dim_date` | `month` | `fact_volumes`, `fact_forecasts`, `fact_cpower` |
| `dim_maker` | `maker` | `fact_volumes`, `fact_forecasts`, `fact_powertrain_mix`, `fact_cpower`, `fact_tanks_last_12m`, `account_points`, `account_notes` |
| `dim_region` | `region` | `fact_volumes`, `fact_forecasts`, `fact_cpower`, `fact_tanks_last_12m` |
| `dim_product` | `product` | `fact_cpower`, `fact_tanks_last_12m` |
| `dim_scenario` | `scenario` | `fact_h2power`, `fact_h2_trucks` |

Ajoute les liens manquants en glissant une colonne sur l'autre, et supprime les autres.

Pour que Toyota passe avant Honda, trie les noms : sélectionne `dim_maker[maker]`, puis *Column tools > Sort by column >
sort_order* (*Outils de colonne > Trier par colonne*). Fais de même pour `dim_region[region]` et `dim_scenario[scenario]`.

## 4. Ajouter les formules et les vérifier

1. Ouvre la vue **DAX query** (*Requête DAX*).
2. Colle tout le contenu de `measures.dax`, puis clique sur **Run** (*Exécuter*).
3. **Compare le résultat avec [check_values.md](check_values.md).** Un écart vient presque toujours d'un lien manquant à
   l'étape 3. S'il y a une erreur, copie le message.
4. Si tout est juste, clique sur **Update model with changes** (*Mettre à jour le modèle avec les modifications*).
5. Dans la vue **Report** (*Rapport*), mets au format pourcentage, avec une décimale : `Production change`, `Export share`,
   `Without fuel tank`, `Without fuel tank, one year before`, `Plug-in hybrids`, `Forecast change`, `Usual forecast error`,
   `Tanks change`. Les autres nombres : séparateur de milliers, zéro décimale.

## 5. Appliquer le thème

*View > Themes > Browse for themes* (*Affichage > Thèmes > Rechercher des thèmes*), puis choisis `theme.json`. Les trois
premières couleurs sont celles de Toyota (bleu), Honda (orange) et Nissan (vert) dans tout le projet : vérifie-les sur chaque
graphique.

## 6. Construire les six pages

La page mesure 1280 × 720. Les positions se saisissent dans *Format > General > Properties* (*Format > Général >
Propriétés*) : X, Y, largeur, hauteur.

**Sur chaque page :**

| Élément | Contenu | X, Y, L, H |
|---|---|---|
| Carte | `Page title` | 24, 16, 900, 48 |
| Segment (*Slicer*), style liste déroulante | `dim_maker[maker]` | 956, 16, 300, 48 |

Donne à chaque graphique un titre qui dit **ce qu'il faut retenir**, pas seulement ce qu'il montre.

### Page 1 : Market

| Visuel | Champs | X, Y, L, H |
|---|---|---|
| 4 cartes | `Production 12m`, `Production change`, `Sales in Japan 12m`, `Export share` | 24 / 336 / 648 / 960, 80, 296, 96 |
| Courbe | Axe X `dim_date[month]`, axe Y `Production rolling 12m`, légende `dim_maker[maker]` | 24, 192, 608, 504 |
| Barres groupées | Axe Y `dim_region[region]`, axe X `Production change`, légende `dim_maker[maker]` | 648, 192, 608, 504 |

Les cartes montrent toujours les 12 derniers mois connus. La baisse de Nissan dans le « Rest of the world » vient en partie d'un
changement de comptage : ajoute une note sous le graphique.

### Page 2 : Powertrains

| Visuel | Champs | X, Y, L, H |
|---|---|---|
| Barres groupées | Axe Y `fact_powertrain_mix[market]`, axe X `Without fuel tank, one year before` et `Without fuel tank`, petits multiples (*Small multiples*) `dim_maker[maker]` | 24, 80, 760, 616 |
| Courbe | Axe X `fact_toyota_history[year]`, axe Y somme de `units`, légende `powertrain`, filtre du visuel `market` = Japan, échelle logarithmique | 800, 80, 456, 300 |
| Matrice | Lignes `dim_maker[maker]` et `market`, valeurs `Without fuel tank` et `Plug-in hybrids` | 800, 396, 456, 300 |

La courbe ne concerne que Toyota : écris-le dans son titre.

### Page 3 : Forecasts

| Visuel | Champs | X, Y, L, H |
|---|---|---|
| 3 cartes | `Forecast next 12m`, `Forecast change`, `Usual forecast error` | 24 / 440 / 856, 80, 400, 96 |
| Courbe | Axe X `dim_date[month]`, axe Y `Production`, `Forecast central`, `Forecast low`, `Forecast high` ; filtre du visuel : `dim_date[year]` ≥ 2024 | 24, 192, 760, 504 |
| Matrice | Lignes `dim_region[region]`, valeurs `Production 12m`, `Forecast next 12m`, `Forecast change` | 800, 192, 456, 504 |

Écris sur la page : « An expected change smaller than the usual error is not a signal. The second year is a scenario. »

### Page 4 : C-Power

| Visuel | Champs | X, Y, L, H |
|---|---|---|
| 2 segments, sélection unique | `fact_cpower[volume_scenario]`, `fact_cpower[electrification_scenario]` | 24 / 440, 80, 400, 64 |
| 2 cartes | `Fuel tanks next 12m`, `Pressurised tanks next 12m` | 856 / 1064, 80, 192, 96 |
| Barres groupées | Axe Y `dim_region[region]`, axe X `Fuel tanks next 12m`, légende `dim_maker[maker]` | 24, 192, 608, 504 |
| Matrice | Lignes `dim_maker[maker]`, colonnes `dim_product[product]`, valeurs `Tanks last 12m`, `Tanks next 12m`, `Tanks change` | 648, 192, 608, 504 |

Sans choix dans les segments, la page montre le scénario central. Elle donne la demande des constructeurs, pas les ventes d'un
fournisseur : écris-le.

### Page 5 : H2-Power

| Visuel | Champs | X, Y, L, H |
|---|---|---|
| Segment, sélection unique | `dim_scenario[scenario]` | 24, 80, 608, 64 |
| Carte | `Hydrogen tanks 2030` | 648, 80, 608, 96 |
| Courbe | Axe X `fact_h2_trucks[year]`, axe Y `Hydrogen trucks on the road`, légende `dim_scenario[scenario]`, filtre du visuel : année ≤ 2030 | 24, 192, 608, 504 |
| Colonnes empilées | Axe X `fact_h2power[year]`, axe Y `Hydrogen tanks`, légende `vehicle_type` | 648, 192, 608, 504 |

1. Le filtre des constructeurs n'agit pas ici : retire-le de cette page.
2. Pour que la courbe garde toujours ses trois lignes : sélectionne le segment, puis *Format > Edit interactions* (*Modifier
   les interactions*) et choisis **None** (*Aucun*) sur la courbe.
3. Écris : « Japan only. Scenarios, not forecasts. »

### Page 6 : Accounts

| Visuel | Champs | X, Y, L, H |
|---|---|---|
| 4 cartes | `Production 12m`, `Forecast next 12m`, `Fuel tanks next 12m`, `Pressurised tanks next 12m` | 24 / 336 / 648 / 960, 80, 296, 96 |
| Tableau | `account_points[number]`, `fact`, `question` | 24, 192, 1232, 290 |
| Tableau | `account_notes[number]`, `note` | 24, 498, 1232, 198 |

Passe le segment des constructeurs en **sélection unique** sur cette page. Dans les tableaux, choisis « Don't summarize » (*Ne
pas résumer*) pour `number`.

## 7. Mettre à jour chaque mois

1. Lance les scripts dans l'ordre du [README](../README.md#monthly-update), puis `python src/powerbi.py`.
2. Ferme le fichier Excel s'il est ouvert, puis clique sur **Refresh** (*Actualiser*) dans Power BI.
3. Compare de nouveau avec `check_values.md`.

## 8. Publier sans risque

- **Ce rapport peut être montré :** il ne contient que des chiffres publiés par les constructeurs et nos calculs.
- **N'y ajoute jamais les données JADA.** Elles sont dans `data/processed/local/auto_market_jada.xlsx`, pour ton usage
  personnel. Si tu veux les explorer, fais un **autre** rapport, que tu ne partages pas. Masquer une page ne suffit pas : les
  données restent dans le fichier `.pbix`.
- Pour le portfolio, le plus simple est d'enregistrer le rapport dans `dashboard/`, avec une capture de chaque page pour le
  README. La publication sur le web demande un compte Power BI et l'accord de l'administrateur du compte.
