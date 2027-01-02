# Spécifications techniques — Personal Finance Tracker

Cadre technique du projet : architecture, dépendances, environnements d'exécution, services externes, exigences et flux de données. Le contexte, les acteurs et les objectifs sont dans le [cahier des charges](cahier_des_charges.md) ; le détail du code existant est dans [`ARCHITECTURE.md`](../../ARCHITECTURE.md).

**Statuts** : « Existant » = en place dans le dépôt. « À venir » = prévu dans la roadmap. « Choix en attente » = technologie non décidée, à trancher à la phase indiquée.

---

## 1. Architecture

Architecture n-tiers : chaque couche ne parle qu'à la couche voisine. Les règles de séparation du code (calculs, graphiques, accès aux données) sont détaillées dans [`ARCHITECTURE.md`](../../ARCHITECTURE.md).

| Couche | Rôle | Technologie | Statut |
| :--- | :--- | :--- | :--- |
| **Présentation** | Pages, graphiques, saisie. Aucun calcul | Streamlit, Plotly | Existant |
| **Logique applicative** | Calculs de performance (TRI, apports), fonctions pures | Python, pandas | Existant |
| **API données** | Seul point d'accès à la base pour l'application : authentification, validation des entrées | FastAPI | À venir (phase 2, #32 et #34) |
| **Service LLM** | Synthèse des news et des tendances, appelée par un endpoint FastAPI | Choix en attente (benchmark, phase 3) | À venir (phase 3) |
| **API modèle** | Expose le modèle de sentiment | FastAPI | À venir (phase 4) |
| **Données relationnelles** | Patrimoine, mouvements, cotations, comptes | PostgreSQL | Existant |
| **Stockage big data** | News collectées, stockées en documents JSON | MongoDB | À venir (phase 2, #25) |
| **Collecte** | Cotations, imports PEE, collecte de news | Scripts Python (`pipelines/`) | ETL existant, collecte de news à venir (phase 2) |

**Communication entre couches**

| | Aujourd'hui | Cible |
| :--- | :--- | :--- |
| Application → base | `database.py` lit les vues SQL via SQLAlchemy | `api_client.py` appelle l'API données (REST, JSON) ; l'application n'accède plus à la base (#34) |
| Scripts de collecte → base | Écriture directe via le moteur SQLAlchemy | Inchangé pour PostgreSQL ; les news vont dans le stockage big data |

---

## 2. Stack et dépendances

**Langage** : Python 3.14. Les versions sont épinglées dans `requirements.txt` (exécution) et `requirements-dev.txt` (qualité).

### 2.1 Bibliothèques d'exécution

| Bibliothèque | Version | Rôle |
| :--- | :--- | :--- |
| Streamlit | 1.54.0 | Interface web |
| pandas | 2.3.3 | Manipulation des données et calculs |
| Plotly | 6.5.2 | Graphiques |
| SQLAlchemy + psycopg2-binary | 2.0.46 / 2.9.11 | Accès à PostgreSQL |
| pyxirr | 0.10.8 | Calcul du TRI |
| yfinance | 1.1.0 | Cotations Yahoo Finance |
| openpyxl | 3.1.5 | Import des fichiers Excel du PEE |
| requests | 2.34.2 | Requêtes HTTP pour la collecte des news (scraper à venir) |
| beautifulsoup4 | 4.15.0 | Parsing des pages HTML collectées (scraper à venir) |
| argon2-cffi | 25.1.0 | Hachage des mots de passe |
| python-dotenv, PyYAML | 1.2.4 / 6.0.3 | Lecture du `.env` et des réglages YAML |

### 2.2 Outils de développement

| Outil | Rôle | Statut |
| :--- | :--- | :--- |
| VS Code, DBeaver | Éditeur, client SQL | Existant |
| Git, GitHub | Versionnement, dépôt public, issues et board (GitHub Projects) | Existant |
| ruff 0.17.3 | Lint (règles dans `pyproject.toml`) | Existant |
| pytest 9.2.0 | Tests unitaires | Existant |
| GitHub Actions | CI : ruff et pytest à chaque push et pull request | Existant |
| Mocodo | Modèle conceptuel de données (Merise) | Existant |
| Mermaid | Schémas dans la documentation | Existant |
| Docker | Pré-production locale (app, APIs, PostgreSQL, stockage big data) | À venir |

### 2.3 Briques à venir

| Brique | Rôle | Statut |
| :--- | :--- | :--- |
| FastAPI, Pydantic | API données (phase 2) et API modèle (phase 4) | À venir |
| MongoDB, pymongo | Stockage big data des news (documents JSON), accès depuis Python | À venir |
| Service LLM | Synthèse des news | Choix en attente (benchmark, phase 3) |
| Bibliothèques ML | Entraînement et évaluation du modèle de sentiment | Choix en attente (phase 4) |

---

## 3. Environnements d'exécution

Les environnements (développement, bases `DEMO` et `PROD`, CI, pré-production, démonstration) sont décrits au [§4.1 du cahier des charges](cahier_des_charges.md#41-environnements). Cette section précise l'exécution des composants.

**Prérequis** : Python 3.14 dans un venv, PostgreSQL 18 installé en local.

| Composant | Aujourd'hui | Cible (pré-production) |
| :--- | :--- | :--- |
| Application Streamlit | `python -m streamlit run app/main.py` | Conteneur Docker |
| API données et API modèle | Inexistantes | Conteneurs Docker |
| Stockage big data | Inexistant | Conteneur Docker MongoDB (image officielle) |
| PostgreSQL | Installation locale | Conteneur Docker avec volume persistant |

**Configuration** : tout passe par `core/config.py`. Les secrets et paramètres de connexion sont dans `.env` (non versionné, modèle `.env.example`), les paramètres techniques dans `settings/config.yaml`. La variable `ENVIRONMENT` choisit la base (`DEMO` par défaut, ou `PROD`). Une variable obligatoire absente arrête l'application au démarrage avec un message explicite.

---

## 4. Services externes et éco-responsabilité

### 4.1 Services externes

| Service | Usage | Contraintes | Statut |
| :--- | :--- | :--- | :--- |
| Yahoo Finance (yfinance) | Cotations des ETF | Usage pédagogique ; cotations figées dans le seed pour la démo, les tests et la CI | Existant |
| Sites de news | Collecte des news financières | Flux RSS quand le site en propose un, scraping HTML des pages pour le contenu et pour les sites sans flux ; respect des CGU et du `robots.txt` ; choix des sites en attente | À venir (phase 2) |
| Service LLM | Synthèse des news | Choix en attente (benchmark, phase 3) | À venir |

Aucun service payant (budget 0 €).

### 4.2 Critères éco-responsables

| Critère | Application |
| :--- | :--- |
| Local d'abord | Aucun service cloud : tout tourne sur le poste ou dans Docker |
| Prestataire transparent | Pour le service LLM, le benchmark documente l'hébergement, l'énergie et la localisation quand l'information existe. Un modèle local figure parmi les candidats |
| Sobriété d'usage | La synthèse est calculée à la collecte et stockée, pas recalculée à chaque affichage |

---

## 5. Exigences de programmation, d'accessibilité et d'accès

### 5.1 Programmation et qualité

| Exigence | Détail |
| :--- | :--- |
| **Langage** | Python 3.14 |
| **Langue** | Code en anglais (variables, fonctions, classes, fichiers). Documentation, docstrings, commentaires et commits en français |
| **Séparation des responsabilités** | Calculs dans des fonctions pures, graphiques dans un module dédié, pages sans logique de calcul. Règles détaillées dans [`ARCHITECTURE.md`](../../ARCHITECTURE.md) |
| **Qualité** | Lint ruff (règles dans `pyproject.toml`), tests pytest sur données fictives sans base de données, CI à chaque push et pull request |
| **Configuration et secrets** | Tout passe par `core/config.py` ; secrets dans `.env`, jamais dans le dépôt |
| **Sécurité** | Mots de passe hachés (argon2). À venir : validation des entrées (Pydantic) et OWASP API Security Top 10 sur les API (phases 2 et 4) |

### 5.2 Accessibilité, disponibilité et accès

| Exigence | Détail |
| :--- | :--- |
| **Accessibilité** | WCAG 2.2 niveau AA. Critères A1 à A9 définis dans les [user stories](user_stories.md) et cités par chaque story. Audit d'accessibilité en phase 5 ; limites de Streamlit à documenter |
| **Disponibilité** | Application personnelle lancée à la demande en local, sans exigence de disponibilité continue |
| **Accès** | Authentification par compte (e-mail et mot de passe), deux rôles : `admin` (consultation, saisie, mises à jour) et `viewer` (consultation seule). À venir (phase 5, US7 et US8) |

---

## 6. Diagramme de flux de données

Trait plein : existant. Pointillé : à venir (phases 2 à 4). Bleu : zone de stockage.

```mermaid
flowchart LR
    YF["Yahoo Finance"] --> ETL["Scripts ETL<br/>update_quotes, import_bank_files"]
    FIC["Fichiers CSV / Excel du PEE"] --> ETL
    ETL --> PG[("PostgreSQL")]
    ETL --> LOG[/"Journaux logs/"/]
    PG <-->|"accès direct,<br/>remplacé par l'API (#34)"| APP["Application Streamlit<br/>logique et graphiques"]
    USER(["Utilisateur"]) <--> APP

    NEWS["Sites de news<br/>(RSS et pages HTML)"] -.-> SCR["Collecte des news<br/>RSS et scraping HTML"]
    SCR -.-> BD[("MongoDB<br/>news en JSON")]
    BD -.-> LLM["Service LLM<br/>choix en attente"]
    BD -.-> MOD["API modèle<br/>sentiment"]
    LLM -.-> RES[("Synthèses et sentiments<br/>lieu en attente")]
    MOD -.-> RES
    RES -.-> API["API données<br/>FastAPI"]
    PG -.-> API
    API -.-> APP

    classDef futur stroke-dasharray: 5 5
    classDef stockage fill:#e8f0fe,stroke:#4a6fa5
    class SCR,LLM,MOD,BD,RES,API futur
    class PG,BD,RES,LOG stockage
```

| Zone de stockage | Contenu | Statut |
| :--- | :--- | :--- |
| PostgreSQL | Patrimoine, mouvements, cotations, comptes | Existant |
| Journaux (`logs/`) | Traces des scripts de collecte, non versionnées | Existant |
| Fichiers de données (`data/`) | Fichiers bruts et transformés, non versionnés | Existant |
| MongoDB | News collectées (documents JSON) | À venir |
| Synthèses et sentiments | Résultats du LLM et du modèle de sentiment | À venir (lieu en attente) |
