# 🏛️ Personal Finance Tracker

![CI](https://github.com/TristanDspt/PFT-Enhanced/actions/workflows/ci.yaml/badge.svg?branch=main)

![Python](https://img.shields.io/badge/Python-3.14-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-1.x-red)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-green)

Migration d'une gestion financière complexe (anciennement sous Excel) vers une architecture **Python / PostgreSQL / Streamlit**.  
L'outil centralise des actifs variés (ETF, Actions, PEE, Livrets) et automatise le suivi de performance avec calcul du TRI.

> **Version 2** : refonte du projet, développée en public. La v1 (dépôt privé) est disponible sur demande.

---

## 🛠 Stack Technique

| Composant | Technologie |
| :--- | :--- |
| **Langage** | Python 3.14 |
| **Base de données** | PostgreSQL 18 |
| **Interface** | Streamlit |
| **DataViz** | Plotly |
| **Performance** | pyxirr (XIRR) |
| **Data Sources** | yfinance / CSV / Excel |
| **Configuration** | python-dotenv / PyYAML |

---

## ⚙️ Installation & Setup

> Installation documentée et testée sous **Windows**.

**Prérequis**
- Python 3.14 (testé avec 3.14.2)
- **PostgreSQL 18** : installeur officiel depuis [postgresql.org](https://www.postgresql.org/download/).
  - Pendant l'installation, garder le port `5432` et noter le mot de passe de l'utilisateur `postgres` : il servira dans le `.env`.
  - L'installeur n'ajoute pas les outils en ligne de commande au `PATH`. Pour pouvoir utiliser `psql` :
    1. Menu Démarrer → « Modifier les variables d'environnement système » → **Variables d'environnement**
    2. Variables utilisateur → `Path` → **Modifier** → **Nouveau** → `C:\Program Files\PostgreSQL\18\bin`
    3. Fermer et rouvrir le terminal, puis vérifier : `psql --version` doit afficher `psql (PostgreSQL) 18.x`

**Étapes**

1. Cloner le repo
2. Créer et activer un venv :
   - `python -m venv .venv`
   - `.venv\Scripts\activate` : le terminal doit afficher `(.venv)` en début de ligne.
   - Si PowerShell refuse (« l'exécution de scripts est désactivée ») : `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, puis relancer l'activation.
3. Installer les dépendances : `pip install -r requirements.txt`
4. Copier `.env.example` en `.env`, puis renseigner `PASSWORD_DEMO` avec le mot de passe de l'utilisateur `postgres`.
   Les autres valeurs du bloc DEMO correspondent à une installation locale standard (`localhost`, `5432`, `postgres`, base `pft_demo`). Le bloc PROD peut rester vide.
5. Créer la base, puis charger le schéma et les vues en une seule commande (le mot de passe est demandé à chaque commande) :
   - `psql -U postgres -c "CREATE DATABASE pft_demo;"`
   - `psql -U postgres -d pft_demo -v ON_ERROR_STOP=1 -f db/schema/create_schema_v2.sql -f db/views/positions.sql -f db/views/portfolio_overview.sql -f db/views/history.sql -f db/views/contributions.sql -f db/views/tri_flows.sql`
   - Charger les données de démonstration : `python -m db.seed.seed`
6. Lancer l'application : `python -m streamlit run app/main.py`

L'application cible la base `DEMO` par défaut. La variable `ENVIRONMENT` du `.env` permet de basculer vers une autre base (voir `ARCHITECTURE.md`).

### Données de démonstration

Le script de seed remplit la base (schéma chargé) avec des données fictives et reproductibles : 4 portefeuilles, 8 actifs, 408 mouvements et 4 031 cotations (2023 → 2026).

    python -m db.seed.seed

Le script refuse de tourner si `ENVIRONMENT` n'est pas `DEMO`. Il crée deux comptes publics : `admin@example.com` / `demo-admin-2026` et `viewer@example.com` / `demo-viewer-2026`. Les cotations des ETF viennent de Yahoo Finance (usage pédagogique) et sont figées dans `db/seed/data/quotes.csv`. Détails dans [`ARCHITECTURE.md`](ARCHITECTURE.md).

---

## 🔄 Mise à jour des données

Ces scripts **écrivent dans la base ciblée par `ENVIRONMENT`**. Vérifier l'environnement actif avant de les lancer.

- Cours boursiers (yfinance) : `python -m pipelines.etl.update_quotes`
- Fonds PEE (fichiers CSV / Excel téléchargés) : `python -m pipelines.etl.import_bank_files`
  - En `DEMO` : rien à configurer, le script lit le jeu fictif de `db/seed/bank/`.
  - En `PROD` : copier `settings/bank.example.yaml` en `settings/bank.yaml` puis l'adapter.

---

## 🧪 Tests

Tests unitaires sur la logique de calcul et sur les contrôles du seed, sans base de données : `pip install -r requirements-dev.txt`, puis `pytest` à la racine
du projet (`-v` pour le détail). Voir `ARCHITECTURE.md` pour ce qui est couvert.

---

## 📚 Documentation

- [`ARCHITECTURE.md`](ARCHITECTURE.md) : structure des fichiers, fonctions, vues SQL, conventions.
- [`docs/conception/cahier_des_charges.md`](docs/conception/cahier_des_charges.md) : cahier des charges (contexte, acteurs, objectifs, contraintes, budget, organisation).
- [`docs/conception/specs_techniques.md`](docs/conception/specs_techniques.md) : spécifications techniques et flux de données.
- [`docs/conception/user_stories.md`](docs/conception/user_stories.md) : user stories avec critères d'accessibilité (WCAG).
- [`docs/conception/wireframes.md`](docs/conception/wireframes.md) : parcours utilisateurs et wireframes des écrans.
- [`docs/merise/mcd.md`](docs/merise/mcd.md) : modèle conceptuel de données (Merise) du schéma.
- [`docs/ci.md`](docs/ci.md) : chaîne d'intégration continue (GitHub Actions).
- [`docs/veille.md`](docs/veille.md) : veille technologique et choix d'outils.

---

*Projet personnel développé dans le cadre d'une formation Dev IA en alternance. Licence : voir le fichier `LICENSE`.*