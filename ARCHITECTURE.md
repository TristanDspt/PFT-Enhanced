# 🏛️ ARCHITECTURE — Personal Finance Tracker

## Vue d'ensemble

Application Streamlit de suivi financier personnel, adossée à une base PostgreSQL.
La logique est **strictement séparée** de l'affichage :

- les calculs vivent dans le package `logic/` (fonctions pures, sans accès à la base) ;
- les graphiques vivent dans `st_charts.py` ;
- la connexion à la base est construite dans `core/db_engine.py`, les requêtes de l'application vivent dans `app/components/database.py` ;
- les pages Streamlit appellent ces fonctions et affichent les résultats, sans aucun calcul ;
- les scripts de collecte (ETL) vivent dans `pipelines/`, le SQL dans `db/`.

```
.env ──► core/config.py ──► core/db_engine.py
                                   │  (engine SQLAlchemy)
                  ┌────────────────┴────────────────┐
                  ▼                                 ▼
      app/components/database.py          pipelines/etl/*.py
      (vues SQL → DataFrames)             (collecte → base)
                  │
                  ▼
      app/components/logic/       ← calculs pandas
      app/components/st_charts.py    ← figures Plotly
                  │
                  ▼
      app/main.py + app/pages/       ← interface Streamlit
```

---

## Règles d'architecture

| Règle | Détail |
| :--- | :--- |
| Calculs | Uniquement dans `app/components/logic/`, fonctions pures (pas de requête interne) |
| Graphiques | Uniquement dans `app/components/st_charts.py` |
| Connexion à la base | Construite uniquement dans `core/db_engine.py` (`create_db_engine()`) |
| Requêtes de l'application | Uniquement dans `app/components/database.py` |
| Pages | `app/pages/` : aucune logique de calcul |
| ETL | Dans `pipelines/`, lancés en module depuis la racine du projet |
| SQL | Dans `db/` |
| Configuration | Tout passe par `core/config.py` : les autres modules ne lisent jamais `os.environ` directement |
| Secrets et données personnelles | Jamais dans le dépôt (voir la section Configuration) |

---

## Fichiers

| Fichier | Rôle |
| :--- | :--- |
| `app/main.py` | Point d'entrée Streamlit : navigation entre les pages et bandeau « Mode démo » |
| `app/components/database.py` | Requêtes de l'application : chargement des vues SQL en DataFrame (`get_view`) et des cours d'un actif (`get_asset_quotes`), avec cache Streamlit |
| `app/components/logic/` | Toute la logique métier (calculs, transformations), zéro Streamlit. `__init__.py` réexporte toutes les fonctions : les appels se font via `logic.xxx()` |
| `app/components/logic/overview.py` | Patrimoine, totaux et poids par catégorie, performance des marchés, capital net |
| `app/components/logic/performance.py` | Performances sur une période, capital injecté, TRI |
| `app/components/logic/journal.py` | Périodes du slider, tableau mensuel, données des graphiques |
| `app/components/st_charts.py` | Toutes les figures Plotly |
| `app/pages/1_📊_KPIs.py` | Page KPIs globaux |
| `app/pages/2_📈_Dashboards.py` | Dashboards par enveloppe |
| `app/pages/3_🚀_Projection.py` | Projections patrimoniales |
| `app/pages/4_✍️_Saisie.py` | Saisie des mouvements, et bouton de mise à jour des fonds |
| `core/config.py` | Configuration : environnement actif, chemins, paramètres de connexion |
| `core/db_engine.py` | Création de l'engine SQLAlchemy, sans dépendance à Streamlit |
| `core/constants.py` | Enum des valeurs partagées entre couches et présentes en base (`MovementType` : types de mouvement) |
| `core/utils.py` | Fonctions utilitaires partagées (`load_yaml`, `setup_logging`) |
| `pipelines/etl/update_quotes.py` | ETL : cours boursiers (yfinance) |
| `pipelines/etl/import_bank_files.py` | ETL : fonds d'épargne salariale (fichiers CSV / Excel téléchargés) |
| `db/schema/` | Schéma de la base |
| `db/views/` | Vues SQL (sources de données de l'application) |
| `db/migrations/migrate_v1_to_v2.py` | Migration des données de la base v1 vers la base v2 |
| `db/seed/` | Données fictives et reproductibles de la base DEMO : script de seed, cotations figées |
| `settings/` | Réglages non secrets, et modèle des réglages personnels |
| `.github/workflows/ci.yaml` | CI : lint ruff et tests pytest (voir `docs/ci.md`) |

---

## 📁 Structure du projet

```
├── app/
│   ├── components/
│   │   ├── database.py        ← Requêtes de l'application (vues → DataFrames)
│   │   ├── logic/          ← Logique métier (calculs pandas)
│   │   │   ├── __init__.py
│   │   │   ├── overview.py
│   │   │   ├── performance.py
│   │   │   └── journal.py
│   │   └── st_charts.py       ← Figures Plotly
│   ├── pages/
│   │   ├── 1_📊_KPIs.py
│   │   ├── 2_📈_Dashboards.py
│   │   ├── 3_🚀_Projection.py
│   │   └── 4_✍️_Saisie.py
│   └── main.py                ← Point d'entrée Streamlit
├── core/
│   ├── config.py              ← Configuration (lit le .env)
│   ├── constants.py           ← Enum partagés (types de mouvement)
│   ├── db_engine.py           ← Engine SQLAlchemy
│   └── utils.py               ← Utilitaires partagés
├── pipelines/
│   ├── etl/                   ← update_quotes.py, import_bank_files.py
│   ├── scraping/              ← (réservé)
│   └── aggregation/           ← (réservé)
├── db/
│   ├── schema/                ← Schéma de la base
│   ├── views/                 ← Vues SQL
│   ├── migrations/            ← migrate_v1_to_v2.py
│   └── seed/                  ← Données fictives de la base DEMO
│       ├── structure.py       ← Période, chemin du CSV, portefeuilles, actifs, détentions, comptes (en dur)
│       ├── fetch_quotes.py    ← Cotations (Yahoo + VL fictive du PEE) → data/quotes.csv
│       ├── movements.py       ← Générateurs de mouvements (fonctions pures)
│       ├── checks.py          ← Contrôles de cohérence (fonctions pures)
│       ├── seed.py            ← Point d'entrée : python -m db.seed.seed
│       ├── data/quotes.csv    ← Cotations figées (versionnées)
│       └── bank/              ← Jeu bancaire fictif : bank.yaml et fichiers d'import
├── settings/
│   ├── bank.example.yaml      ← Modèle des réglages d'import (versionné)
│   └── config.yaml            ← Réglages non secrets (taux fiscaux)
├── api/                       ← (réservé : API de données, API de modèle)
├── data/                      ← raw/ et processed/ (contenu ignoré par git)
├── models/                    ← (réservé, contenu ignoré par git)
├── logs/                      ← Journaux des scripts, un sous-dossier par environnement (ignoré par git)
├── tests/                     ← tests unitaires (pytest)
├── docker/                    ← (réservé)
├── .github/workflows/         ← CI (ci.yaml)
├── docs/
│   ├── conception/            ← Cahier des charges, specs techniques, user stories, wireframes
│   ├── merise/                ← Modèle de données
│   ├── images/                ← Assets visuels
│   ├── ci.md                  ← Intégration continue
│   └── veille.md              ← Veille technologique
├── .env.example               ← Modèle des variables d'environnement
├── .gitignore
├── ARCHITECTURE.md
├── LICENSE
├── pyproject.toml             ← Configuration de ruff (linter)
├── README.md
├── requirements.txt
└── roadmap.md
```

Les dossiers marqués « réservé » ne contiennent qu'un fichier `.gitkeep` : ils accueilleront les briques à venir. `settings/bank.yaml` (réglages personnels), `.env`, `notebooks/` et les scripts de lancement locaux ne sont pas versionnés.

---

## ⚙️ Configuration

Toute la configuration passe par `core/config.py`.

### Où va quoi

| Nature | Emplacement | Exemples |
| :--- | :--- | :--- |
| Secrets et paramètres de connexion | `.env` (non versionné) | identifiants PostgreSQL, environnement actif |
| Paramètres techniques et réglementaires | `settings/config.yaml`, lu et validé par `core/config.py` | taux d'imposition par type d'enveloppe (`tax_rates` → `TAX_RATES`) |
| Réglages d'import | `settings/bank.yaml` en PROD (non versionné), `db/seed/bank/bank.yaml` en DEMO (versionné) | formats des fichiers bancaires |
| Valeurs fermées partagées entre couches | `core/constants.py` (Enum) | types de mouvement |
| Règles de calcul | modules de logique (`logic/`) | types de mouvement retenus pour le TRI |
| Données métier | base de données | portefeuilles, actifs, mouvements, cotations |

### Variables d'environnement (`.env`)

Le fichier `.env` n'est jamais versionné. Copier `.env.example` en `.env`, puis renseigner les valeurs.

| Variable | Obligatoire | Rôle |
| :--- | :--- | :--- |
| `ENVIRONMENT` | non (défaut `DEMO`) | Base ciblée : `DEMO` ou `PROD`. Toute autre valeur arrête l'application au démarrage. |
| `HOST_<ENV>`, `DB_NAME_<ENV>`, `USER_<ENV>`, `PASSWORD_<ENV>`, `PORT_<ENV>` | oui, pour l'environnement actif | Paramètres de connexion PostgreSQL. |
| `DOWNLOADS_DIR` | non | PROD uniquement : dossier des fichiers téléchargés (défaut : dossier Téléchargements de l'utilisateur). |

### Ce que `core/config.py` expose

| Constante | Contenu |
| :--- | :--- |
| `ENVIRONMENT` | Environnement actif (`DEMO` ou `PROD`) |
| `DB_PARAMS` | Dictionnaire `host`, `db_name`, `username`, `password`, `port` (entier) |
| `PROJECT_ROOT` | Racine du projet, détectée en remontant jusqu'au dossier contenant `requirements.txt` |
| `DATA_RAW_DIR` | Dossier du dépôt, dérivé de `PROJECT_ROOT` |
| `LOGS_DIR` | `logs/demo/` ou `logs/prod/`, selon l'environnement actif |
| `DOWNLOADS_DIR` | Dossier des fichiers bancaires (`db/seed/bank/` en DEMO) |
| `BANK_CONFIG_PATH` | Fichier `bank.yaml` de l'environnement actif |
| `CONFIG_PATH` | Fichier `settings/config.yaml` |
| `CONFIG`, `TAX_RATES` | Contenu de `config.yaml`, et taux d'imposition validés |

Une variable obligatoire absente ou vide arrête l'application au démarrage avec un message explicite, plutôt qu'à la première requête.

### Réglages personnels (`settings/`)

Les réglages d'import des fonds sont lus dans `BANK_CONFIG_PATH`. En PROD, c'est `settings/bank.yaml`, ignoré par git : copier le modèle `settings/bank.example.yaml`, puis l'adapter. En DEMO, c'est `db/seed/bank/bank.yaml`, versionné avec ses fichiers fictifs.

Le fichier contient deux blocs :

- `formats` : réglages pandas de lecture, un par mise en page de fichier téléchargé (séparateur, lignes à ignorer, format de date...) ;
- `assets` : une entrée par actif, indexée par son `asset_name` en base, avec `keyword` (texte présent dans le nom du fichier) et `format` (nom d'une entrée de `formats`). L'extension du fichier trouvé détermine la lecture : `.csv` en CSV, sinon Excel.

`settings/config.yaml` contient les réglages non secrets (taux fiscaux). La fonction `load_yaml(filepath, required=False)` de `core/utils.py` lit ces fichiers. Avec `required=True`, un fichier absent ou vide arrête le script avec un message explicite.

---

## 🔄 Pipelines (ETL)

Les scripts de `pipelines/etl/` **écrivent dans la base ciblée par `ENVIRONMENT`**. Ils se lancent en module, depuis la racine du projet :

```
python -m pipelines.etl.update_quotes
python -m pipelines.etl.import_bank_files
```

Le lancement en module place la racine du projet dans les imports : c'est ce qui permet à un script de faire `from core import config`.

| Script | Rôle |
| :--- | :--- |
| `update_quotes.py` | Récupère les cours des actifs ayant un ticker (yfinance), à partir de la dernière date connue de chacun, et n'insère que les dates plus récentes. Journal : `logs/<env>/update_quotes.log`. |
| `import_bank_files.py` | Cherche dans `DOWNLOADS_DIR` les fichiers dont le nom contient le `keyword` de chaque actif de `bank.yaml` (`BANK_CONFIG_PATH`), ne conserve que les dates absentes de la base, puis les insère. Journal : `logs/<env>/import_bank_files.log`. |

La page de saisie lance `import_bank_files.py` en sous-processus (`sys.executable -m pipelines.etl.import_bank_files`, depuis `PROJECT_ROOT`), donc sur la même base que celle affichée à l'écran. Le code de sortie signale un échec.

Les deux scripts ont la même structure : des fonctions, un point d'entrée `main()` qui renvoie le code de sortie (0, ou 1 en cas d'erreur) et un logger par module. `setup_logging` (`core/utils.py`) écrit le journal complet dans `logs/<env>/` (`demo` ou `prod`) et le message seul à l'écran ; un appel marqué `extra={"file_only": True}` reste dans le fichier.

---

## Base de données

Le schéma est dans `db/schema/create_schema_v2.sql` (6 tables : `portfolio`, `asset`, `holding`, `quote`, `movement`, `app_user`). Le modèle est décrit dans `docs/merise/mcd.md`.

### Vues SQL (sources de données)

| Vue | Fichier | Contenu |
| :--- | :--- | :--- |
| `view_current_positions` | `positions.sql` | Quantités détenues par ligne de détention |
| `view_average_cost` | `positions.sql` | Prix de revient unitaire par ligne de détention |
| `view_portfolio_overview` | `portfolio_overview.sql` | Instantané par ligne : investi, valeur actuelle, profit €/%, PRU |
| `view_holding_history` | `history.sql` | Reconstitution quotidienne par ligne de détention (base des graphiques) |
| `view_monthly_contributions` | `contributions.sql` | Apports nets par mois et par ligne, avec et sans les `TRANSFERT` |
| `view_tri_flows` | `tri_flows.sql` | Flux utiles au calcul des TRI |

### Ordre de chargement

`view_portfolio_overview` s'appuie sur les vues de `positions.sql`, à charger en premier. Les autres fichiers ne dépendent que des tables. L'ordre complet est dans le README.

---

## Migration v1 → v2

`db/migrations/migrate_v1_to_v2.py` copie les données d'une base v1 (schéma FR) vers la base v2 ciblée par le bloc `PROD` du `.env`.

```
python -m db.migrations.migrate_v1_to_v2 --source <base v1> [--reset]
```

La base v2 doit exister, même vide : le script crée les tables si elles manquent et crée ou remplace les vues.

- **Source en lecture seule**, sur le même serveur et avec les mêmes identifiants que la base v2.
- **Tout ou rien** : une seule transaction, annulée à la première erreur ou au premier écart de comptage.
- **Relance** : une base déjà remplie est refusée sans `--reset`, qui vide les tables (sauf `app_user`) et écrase les saisies faites depuis.
- **Correspondance** : un produit v1 donne un actif (unique par ticker, sinon par nom) et une ligne de détention.
- **Noms** : `ASSET_RENAMES` raccourcit certains noms d'actifs, qui servent de libellés dans l'app. Les clés de `settings/bank.yaml` reprennent ces noms.

---

## logic/ — Fonctions

Les trois modules sont indépendants les uns des autres.

### 1. overview.py — Vue d'ensemble
> Indépendantes de la période. Basées sur `df` (`view_portfolio_overview` ou sous-ensemble filtré).

| Fonction | Entrée | Sortie |
| :--- | :--- | :--- |
| `get_total_wealth(df)` | df | `float` |
| `get_market_perf(df)` | df | `dict {euro, pct}` |
| `get_account_totals(df)` | df | `dict {etf, pee, savings}` (montants) |
| `get_account_weights(df)` | df | `dict {etf, pee, savings}` |
| `get_net_capital(df, holding_ids, tax_rates)` | df, list[int], dict | `dict {holding_id: net}` |
| `get_donut_data(df, wrappers, names_col, exclude_cash=False)` | df, list, str, bool | `DataFrame` (`names_col`, `current_value`) |

> ⚠️ `get_net_capital` prend `holding_ids` (`list[int]`) et `tax_rates` (`dict {type_enveloppe: taux}`, taux en fraction : `0.186` = 18,6 %), et retourne un `dict {holding_id: net}`. Les taux viennent de `TAX_RATES` (`core/config.py`, lu dans `settings/config.yaml`) et sont passés par la page. Le type d'enveloppe de chaque ligne est lu dans la colonne `wrapper_type` de `df` : `ValueError` si ce type n'a pas de taux. Pas d'impôt s'il n'y a pas de plus-value.

### 2. performance.py — Performances et TRI
> Performances liées au slider de période, TRI calculé depuis l'origine.

| Fonction | Entrée | Sortie |
| :--- | :--- | :--- |
| `get_group_period_perf(history_df, period_df, start_date, period, ids, id_col="portfolio_id", capital_col="invested_capital")` | history_df, period_df, date, str, list, str, str | `dict {euro, pct}` |
| `get_portfolio_period_perf(history_df, period_df, period, start_date, mapping)` | history_df, period_df, str, date, dict | `dict {nom: {euro, pct}, ...}` |
| `get_holding_period_perf(history_df, period_df, period, start_date, holding_ids)` | history_df, period_df, str, date, list | `dict {holding_id: {euro, pct}}` |
| `get_period_invested(history_df, period_df, period, start_date, holding_ids)` | history_df, period_df, str, date, list | `float` |
| `get_portfolio_tri(df, flows_df, portfolio_ids, today=None)` | df, flows_df, list, Timestamp (optionnel) | `float` |
| `get_holding_tri(df, flows_df, holding_ids, today=None)` | df, flows_df, list, Timestamp (optionnel) | `dict {holding_id: float}` |

> `get_portfolio_period_perf` et `get_holding_period_perf` appellent `get_group_period_perf` avec un seul id à la fois : le calcul n'existe qu'à cet endroit. Côté ligne de détention, la base est `invested_capital_with_transfers`.

> ⚠️ `get_group_period_perf`, `get_portfolio_period_perf`, `get_holding_period_perf`, `get_period_invested` :
> si `snap_start['snapshot_date'] > start_date`, la période remonte avant le premier mouvement : elle est traitée comme « Max » (valeur totale).

> ⚠️ `get_portfolio_tri` calcule le TRI pour une ou plusieurs **enveloppes** (`portfolio_id`) → `float`.
> `get_holding_tri` calcule le TRI pour une ou plusieurs **lignes de détention** (`holding_id`) → `dict {holding_id: float}`.
> ⚠️ Les fonctions de TRI sont pures : elles reçoivent `flows_df` (vue `view_tri_flows`, chargée une seule fois en haut de page) et filtrent elles-mêmes types de mouvement et ids.
> Types retenus : `APPORT` + `ABONDEMENT` côté enveloppe, `APPORT` + `ABONDEMENT` + `TRANSFERT` côté ligne de détention. La différence est voulue.
> `today` (défaut : date du jour) est la date du flux final ; le fixer rend le calcul déterministe pour les tests.

### 3. journal.py — Journal de bord
> Liées au slider de période. Basées sur `history_df` et `contributions_df`.

| Fonction | Entrée | Sortie |
| :--- | :--- | :--- |
| `get_months_count(period)` | `str` | `int` |
| `get_start_date(period, today=None)` | `str`, Timestamp (optionnel) | `pd.Timestamp` (normalisé à minuit) |
| `get_period_df(history_df, start_date)` | history_df, date | `DataFrame` |
| `get_monthly_contributions(contributions_df, ids=None, id_col="portfolio_id", value_col="net_contribution")` | contributions_df, list, str, str | `DataFrame` (`month_end`, `net_contribution`) |
| `get_monthly_table(history_df, contributions_df, period, group_map, group_col="portfolio_id")` | history_df, contributions_df, str, dict, str | `tuple (table_df, table_buffer_df)` |
| `get_chart_data(table_buffer_df, contributions_df, period)` | table_buffer_df, contributions_df, str | `tuple (contributions_chart_df, capital_chart_df)` |

> ⚠️ `get_monthly_table` retourne un tuple :
> - `table_df` : version nettoyée pour l'affichage (tri décroissant, 1er mois retiré)
> - `table_buffer_df` : version avec le mois de buffer, pour `get_chart_data` (tri croissant, 1er mois conservé pour le calcul du `shift(1)`)

> ⚠️ Les graphiques mensuels comptent en **mois civils**, alors que les KPI du journal de bord couvrent une période glissante : les deux ne portent pas exactement sur la même fenêtre. Le mois en cours est partiel.

---

## st_charts.py — Fonctions

| Fonction | Entrée | Sortie |
| :--- | :--- | :--- |
| `apply_style(fig)` | `go.Figure` | `None` (modifie en place) |
| `make_donuts(df, names, values, color_discrete_map, center_label, rotation=None, weight=None, height=200)` | DataFrame + paramètres visuels | `go.Figure` |
| `make_global_chart(contributions_chart_df, capital_chart_df, title=None)` | 2 DataFrames, str | `go.Figure` |
| `compute_rotation(values, target_angle=0)` | valeurs, angle | angle de rotation d'un donut |

> ⚠️ `make_donuts` : `weight` est optionnel (défaut `None`). S'il est absent, le libellé central s'affiche sans valeur en %. Le paramètre `height` (défaut `200`) contrôle la hauteur en pixels.

---

## Structure type d'une page

```python
# 1. Chargement des vues et des flux TRI (database.py)
engine = db.get_engine()
df = db.get_view("view_portfolio_overview", engine)
history_df = db.get_view("view_holding_history", engine)
contributions_df = db.get_view("view_monthly_contributions", engine)
flows_df = db.get_view("view_tri_flows", engine)

# 2. Sidebar : choix de l'enveloppe + slider de période
period = st.select_slider(...)

# 3. Logique temporelle
start_date = logic.get_start_date(period)
period_df = logic.get_period_df(history_df, start_date)

# 4. Calculs généraux (indépendants de la période)
capital = logic.get_total_wealth(filtre_df)
perf = logic.get_market_perf(filtre_df)

# 5. Calculs sur la période (réactifs au slider)
perf_periode = logic.get_portfolio_period_perf(...)
invested = logic.get_period_invested(...)

# 6. Tableau, puis données du graphique (le tableau doit précéder le graphique)
table_df, table_buffer_df = logic.get_monthly_table(...)
contributions_chart_df, capital_chart_df = logic.get_chart_data(table_buffer_df, ...)

# 7. Affichage : st.metric, donuts (charts.make_donuts), graphique (charts.make_global_chart)
#    Le graphique est masqué si la période est trop courte ("1 Mois", "Début Mois")
```

---

## Données de démonstration (seed)

Le dossier `db/seed/` remplit une base **DEMO** avec des données fictives et reproductibles : `python -m db.seed.seed`. La procédure et les comptes de démo sont dans le `README.md`.

### Fonctionnement

`main()` (dans `seed.py`) travaille en deux temps :

1. **En mémoire, sans toucher à la base** : lecture du CSV de cotations, génération des mouvements (fonctions pures de `movements.py`), contrôles (`checks.py`). Si une règle est violée, le script s'arrête ici, avant tout `TRUNCATE`.
2. **Écriture, dans une seule transaction** : `TRUNCATE ... RESTART IDENTITY`, puis insertion dans l'ordre des clés étrangères (portefeuilles et actifs, lignes de détention, comptes, cotations, mouvements). Les IDs générés par la base (`RETURNING`) sont gardés dans des dicts `{nom: id}` pour les insertions suivantes.

### Fichiers

| Fichier | Rôle |
| :--- | :--- |
| `db/seed/structure.py` | Période de la démo, chemin du CSV, portefeuilles, actifs, lignes de détention et comptes, écrits en dur (rien d'aléatoire) |
| `db/seed/fetch_quotes.py` | Outil lancé à la main et rarement : télécharge les cotations des ETF (Yahoo Finance), génère la VL fictive des fonds du PEE, écrit `data/quotes.csv` |
| `db/seed/data/quotes.csv` | Cotations figées et versionnées : le seed ne fait aucun appel réseau |
| `db/seed/movements.py` | Générateurs de mouvements (PEA et CTO, PEE, livrets) : fonctions pures, le `random.Random` est passé en argument |
| `db/seed/checks.py` | Contrôles de cohérence (soldes jamais négatifs à aucune date, miroirs appariés) : chaque contrôle renvoie la liste de ses erreurs, `run_checks` lève une `ValueError` s'il y en a |
| `db/seed/seed.py` | Point d'entrée : garde-fou, assemblage, insertions |

### Principes

- **Reproductibilité** : un seul `random.Random(42)` partagé par les générateurs (l'ordre des appels est donc figé), période fixe (1er janvier 2023 → 30 novembre 2026) et cotations figées dans le CSV.
- **Réservé à la démo** : `check_demo_only()` refuse de tourner si `ENVIRONMENT` n'est pas `DEMO`, ou si le bloc `DEMO` pointe sur la même base et le même hôte que `PROD`.
- **Requêtes sûres** : les valeurs sont des paramètres SQL. Seul le nom de table est inséré dans la requête d'`insert_returning_id`, après validation par une liste blanche (`ID_COLUMNS`).
- **Mots de passe** : jamais stockés en clair, hachés avec argon2 (`argon2-cffi`, voir `docs/veille.md`).
- **Règles de gestion respectées** : RG7 (chaque `ACHAT` d'ETF a son `RETRAIT_MIROIR`, en euros sur la poche cash), RG8 (PEE en `APPORT` et `ABONDEMENT`, jamais en `ACHAT`), RG9 (quantité jamais nulle, le signe donne le sens).

### Limites connues

- Chaque actif a son propre calendrier de cotation : un achat a lieu au premier jour coté de l'actif à partir de la date tirée.
- `check_mirrors` associe un miroir à un achat par (portefeuille, date) : valable tant qu'il y a un seul achat par portefeuille et par jour. Un second ETF dans un même portefeuille obligerait à ajouter l'actif à la clé.
- Les intérêts des livrets sont simulés (taux annuel fictif au 31 décembre). En réel, ils sont saisis à la main (voir `docs/merise/mcd.md`).
- Les données s'arrêtent au 30 novembre 2026 : la démo ne se met pas à jour toute seule.

---

## Tests

Tests unitaires avec **pytest**, sur la logique de calcul et sur les contrôles du seed : fonctions pures, données construites à la main,
**sans base de données ni donnée réelle**.

**Lancer** : `pip install pytest`, puis `pytest` à la racine (`-v` pour le détail). Configuration dans `pyproject.toml`
(`pythonpath`, `testpaths`).

### Fichiers

| Fichier | Rôle |
| :--- | :--- |
| `tests/test_logic.py` | Fonctions de `logic/` : capital net, TRI (portefeuille et ligne de détention), performance des marchés, patrimoine total, poids par enveloppe, dates de période, tableau mensuel, apports mensuels, performance par ligne sur une période, données des donuts |
| `tests/test_constants.py` | Synchronisation entre `MovementType` (`core/constants.py`) et la contrainte `ck_movement_type` du schéma SQL |
| `tests/test_seed_checks.py` | Contrôles du seed (`db/seed/checks.py`) : mouvements cohérents sans erreur, miroir manquant détecté, solde négatif détecté |
| `tests/conftest.py` | Fixtures partagées entre fichiers (`flows_df`) |

### Principes

- **Un test par règle de gestion ou cas limite**, pas par fonction : filtres (cash, inactifs, types de mouvement), garde-fous (division par zéro, patrimoine vide), cas spéciaux du slider.
- **Déterminisme** : les fonctions qui dépendent de la date du jour acceptent un paramètre optionnel `today` (défaut : maintenant), que les tests fixent.
- **Données fictives** : chiffres simples, calculables de tête, aucune donnée personnelle.
- **Données locales au test** quand elles portent le scénario (chiffres visibles à côté de l'attendu) ; fixture partagée seulement pour les jeux de données réutilisés (`global_df`, `flows_df`).
- **Nommage** : `test_<fonction>_<comportement attendu>`, avec une docstring qui donne le scénario et le résultat.
- Un test qui doit protéger un bug se vérifie en le cassant volontairement (il doit passer au rouge).

### Limites connues (non couvertes)

- `RETRAIT` n'entre dans aucun calcul de TRI : valide tant qu'aucun retrait n'est fait sur l'enveloppe.
- Mode « Début Mois » des fonctions de performance sur historique vide : voir `roadmap.md`, bugs mineurs.

---

## Conventions

### Nommage

| Préfixe / suffixe | Usage |
| :--- | :--- |
| `get_` | Fonction qui calcule et retourne une valeur |
| `make_` | Fonction qui crée et retourne une figure Plotly |
| `_df` (suffixe) | DataFrame pandas (ex. `history_df`) |
| `fig_` | Figure Plotly |
| `MAJUSCULES` | Constante de module exposée aux autres fichiers (ex. `DB_PARAMS`) |

### Langue

Code en anglais (variables, fonctions, classes, fichiers). Documentation, docstrings, commentaires et messages de commit en français.

### Qualité de code

Lint avec ruff (`ruff check .`), configuré dans `pyproject.toml`. Le formateur `ruff format` n'est pas utilisé.

---

## Choix de conception

- **Environnement `DEMO` par défaut** : sans configuration explicite, l'application ne touche jamais aux données réelles. Une valeur invalide arrête l'application, elle ne retombe pas silencieusement sur une autre base.
- **Échec au démarrage** : une variable obligatoire manquante arrête l'application avec un message clair, plutôt qu'à la première requête.
- **Connexion hors Streamlit** : `core/db_engine.py` ne dépend pas de Streamlit, pour que les scripts ETL obtiennent un engine sans embarquer l'interface. Le cache Streamlit est ajouté par `get_engine()` dans `app/components/database.py`.
- **URL de connexion construite avec `URL.create`** (SQLAlchemy) et non avec une chaîne : les caractères spéciaux d'un mot de passe ne cassent pas la connexion.
- **Point d'entrée `app/main.py`** : un fichier `app.py` à côté d'un dossier `app/` crée un conflit de noms à l'import.
- **Scripts lancés en module** (`python -m ...`) depuis la racine : les imports `core.*` fonctionnent sans manipuler `sys.path`.
- **Réglages personnels hors dépôt** : le modèle `bank.example.yaml` est versionné, le fichier réel ne l'est pas.