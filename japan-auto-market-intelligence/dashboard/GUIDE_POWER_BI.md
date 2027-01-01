# Guide Power BI : ouvrir et comprendre le rapport en sept pages

| Fichier | Rôle |
|---|---|
| [report/auto_market.pbip](report/auto_market.pbip) | Le rapport, au format « projet Power BI » (des fichiers texte, sans les données) |
| [auto_market.xlsx](auto_market.xlsx) | Toutes les tables du rapport (données publiques) |
| [measures.dax](measures.dax) | Toutes les formules |
| [check_values.md](check_values.md) | Les résultats attendus, calculés sans Power BI |
| [theme.json](theme.json) | Les couleurs du projet |

**Pour ouvrir le rapport sur un autre ordinateur** (pas encore testé ailleurs que sur l'ordinateur du projet) **:**

1. Installe **Power BI Desktop** (gratuit), puis ouvre `report/auto_market.pbip`. Les pages sont vides : c'est normal.
2. *Transform data > Data source settings > Change source* (*Transformer les données > Paramètres de la source de données >
   Modifier la source*) : choisis `dashboard/auto_market.xlsx` sur ton ordinateur.
3. Clique sur **Refresh** (*Actualiser*). Si la mémoire manque, voir la partie 7.

Pour seulement regarder les pages, les images du [README](../README.md#power-bi-report) suffisent.

Les parties 1 à 5 expliquent comment le modèle a été construit. La partie 6 décrit les pages.

## 1. Installer et préparer

1. Installe **Power BI Desktop** (gratuit) depuis le Microsoft Store.
2. Ouvre un rapport vide. Dans *File > Options and settings > Options > Current file > Data load* (*Fichier > Options et
   paramètres > Options > Fichier actif > Chargement des données*), décoche **Auto date/time** (*Date/heure automatique*).
   Sinon, Power BI crée ses propres dates à la place de `dim_date`.

## 2. Importer les données

1. *Home > Excel workbook* (*Accueil > Classeur Excel*), puis choisis `dashboard/auto_market.xlsx`.
2. Chaque table apparaît deux fois : la **table** (en-tête bleu) et la feuille. Coche les **21 tables**, pas les feuilles.
3. Clique sur **Load** (*Charger*).

## 3. Relier les tables

Ouvre la vue **Model** (*Modèle*). Power BI crée souvent les liens seul. Il doit y en avoir **21**, tous de type « un à
plusieurs » (1 → \*), avec un filtre dans un seul sens, de la table `dim_` vers l'autre.

| Depuis | Colonne | Vers |
|---|---|---|
| `dim_date` | `month` | `fact_volumes`, `fact_forecasts`, `fact_cpower` |
| `dim_maker` | `maker` | `fact_volumes`, `fact_forecasts`, `fact_powertrain_mix`, `fact_cpower`, `fact_tanks_last_12m`, `fact_drivers`, `account_points`, `account_notes` |
| `dim_region` | `region` | `fact_volumes`, `fact_forecasts`, `fact_cpower`, `fact_tanks_last_12m`, `fact_drivers` |
| `dim_product` | `product` | `fact_cpower`, `fact_tanks_last_12m`, `fact_drivers` |
| `dim_scenario` | `scenario` | `fact_h2power`, `fact_h2_trucks` |

Les tables `what_if_production` et `what_if_electric` n'ont **aucun lien** : elles servent seulement aux deux curseurs.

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

## 6. Comprendre les sept pages

La page mesure 1280 × 720. Chaque graphique a un titre qui dit **ce qu'il faut retenir**, pas seulement ce qu'il montre. Toyota est
en bleu, Honda en orange, Nissan en vert. Les prévisions sont en violet.

| Page | Contenu | Pourquoi ce choix |
|---|---|---|
| Market | 4 cartes, production sur 12 mois glissants, changement par région | Les 12 mois glissants effacent les saisons |
| Powertrains | Part des voitures sans réservoir, un graphique par constructeur ; hybrides Toyota ; tableau | Les marchés publiés ne sont pas les mêmes : les trois constructeurs ne partagent pas un seul axe |
| Forecasts | 4 cartes, production et prévision par mois, tableau par région, fourchette par an | La fourchette est calculée sur 12 mois : la tracer mois par mois serait faux |
| C-Power | 2 cartes, demande par région, tableau par produit, 2 segments pour choisir un scénario | Sans choix dans les segments, la page montre le scénario central |
| Why and what if | Deux causes du changement (production, électriques) ; 2 curseurs, 3 cartes, résultat par région | Dire pourquoi la demande change, puis tester un cas demandé pendant une réunion |
| H2-Power | 3 cartes, camions, réservoirs par an, comparaison avec les hybrides Toyota | Les trois scénarios restent visibles ensemble : aucun chiffre ne peut être cité seul |
| Accounts | 4 cartes, faits et questions à poser, points d'attention | Une seule page par client, à lire avant un rendez-vous |

Le segment *Carmaker* est sur les pages Market, Forecasts, C-Power, Why and what if et Accounts. Sur Accounts, un seul constructeur à la fois.

**À dire quand tu montres le rapport :**

- Market : la baisse de Nissan dans le « Rest of the world » vient en partie d'un changement de comptage.
- Forecasts : un changement plus petit que l'erreur habituelle (7,3 %) n'est pas un signal. La deuxième année est une hypothèse.
- C-Power : c'est la demande des constructeurs, pas les ventes d'un fournisseur.
- Why and what if : c'est un exercice, pas une prévision. Hypothèse : les électriques en plus remplacent des voitures à réservoir
  classique. Les clients perdus au profit d'une marque chinoise comptent dans « Production », pas dans « Electric cars ».
- H2-Power : ce sont des scénarios pour le Japon, pas des prévisions.

## 7. Mettre à jour chaque mois

1. Lance les scripts dans l'ordre du [README](../README.md#run-it), puis `python src/powerbi.py`.
2. Ferme le fichier Excel s'il est ouvert. Dans Power BI, actualise les tables **une par une** : vue *Table*, clic droit sur la
   table, **Refresh data** (*Actualiser les données*). Sur l'ordinateur du projet, le bouton **Refresh** (*Actualiser*), qui lit
   toutes les tables en même temps, a manqué de mémoire.
3. Compare de nouveau avec `check_values.md`.

## 8. Publier sans risque

- **Ce rapport peut être montré :** il ne contient que des chiffres publiés par les constructeurs et nos calculs.
- **N'y ajoute jamais les données JADA.** Elles sont dans `data/processed/local/auto_market_jada.xlsx`, pour ton usage
  personnel. Si tu veux les explorer, fais un **autre** rapport, que tu ne partages pas. Masquer une page ne suffit pas : les
  données restent dans le fichier `.pbix`.
- Le rapport est enregistré au format projet dans `report/`, sans les données ni les réglages personnels.
- La publication sur le web demande un compte Power BI et l'accord de l'administrateur du compte. Elle n'a pas été faite.
