# Cahier des charges — Personal Finance Tracker

Cadre le projet : contexte, acteurs, objectifs, environnements et contraintes, budget, organisation du travail et planification.
Les user stories, les wireframes, les spécifications techniques détaillées et le diagramme de flux sont traités à part.

---

## 1. Contexte

| | |
| :--- | :--- |
| **Projet** | Personal Finance Tracker (PFT) |
| **Nature** | Application de suivi du patrimoine financier personnel, avec calcul de performance (TRI) |
| **Origine** | Suivi tenu sous Excel, migré vers une architecture Python / PostgreSQL / Streamlit |
| **Patrimoine suivi** | ETF, actions, PEE et livrets, répartis en 4 types d'enveloppe : PEA, CTO, PEE, livret |
| **Usage** | Strictement personnel, sans objectif commercial |
| **Cadre** | Projet de certification Développeur IA (Simplon), épreuves E1 à E4. Soutenance individuelle unique, mi-septembre 2027 |
| **Enrichissement pour la certification** | Collecte de news financières (scraping), stockage big data, API REST, synthèse par LLM, modèle de sentiment avec chaîne MLOps, CI/CD |
| **Dépôt** | Public : `TristanDspt/PFT-Enhanced` |

---

## 2. Acteurs

| Acteur | Rôle | Interaction avec l'app |
| :--- | :--- | :--- |
| **Utilisateur admin** | Propriétaire du patrimoine suivi | Consulte les KPI et dashboards, saisit les mouvements, lance les mises à jour (cours, fonds PEE). Compte de rôle `admin`. |
| **Compte viewer** | Compte de démonstration | Consultation seule, sans saisie ni mise à jour. Compte de rôle `viewer`, créé par le seed sur la base de démo. |
| **Jury** | Évaluateur de la certification | Lit le rapport, assiste à la soutenance (1h30) et à la démo scénarisée sur données fictives. |
| **Porteur du projet** | Conception, développement, pilotage | Seul développeur : il porte tous les rôles du projet (voir section 6). C'est aussi l'utilisateur admin. |

**Systèmes externes** (sources de données, pas des acteurs) : Yahoo Finance via yfinance (cours), fichiers CSV / Excel téléchargés chez les gestionnaires de PEE, sites de news financières (scraping prévu en phase 2).

Les rôles et leurs droits sont définis dans le [MCD](../merise/mcd.md) (RG10).

---

## 3. Objectifs

Les phases citées sont celles de la section 7. « Socle » désigne les fonctionnalités existantes.

### 3.1 Objectifs fonctionnels

| # | Objectif | Détail | Phase |
| :--- | :--- | :--- | :--- |
| F1 | Suivre le patrimoine | Capital total, plus-value, poids par enveloppe (PEA, CTO, PEE, livrets) | Socle |
| F2 | Mesurer la performance | Performance marchés, TRI par enveloppe et par produit, performance sur période, capital net après impôt | Socle |
| F3 | Visualiser | KPI globaux, dashboards par enveloppe, historique et apports mensuels | Socle |
| F4 | Saisir et mettre à jour | Saisie des mouvements, mise à jour des cours (yfinance) et des fonds PEE (CSV / Excel) | Socle |
| F5 | Suivre les news financières | Collecte automatique de news, résumé et tendances produits par un LLM, page « News & tendances » | 2 et 3 |
| F6 | Qualifier les news | Sentiment de chaque news par un modèle dédié, exposé par une API et affiché dans l'app | 4 |
| F7 | Contrôler les accès | Authentification, rôles `admin` / `viewer` | 5 |

**Options, si le reste est bouclé** : projection patrimoniale, forecasting, interrogation de la base en langage naturel (MCP).

### 3.2 Objectifs techniques

| # | Objectif | Détail | Phase |
| :--- | :--- | :--- | :--- |
| T1 | Architecture n-tiers | Streamlit, API données, API modèle, PostgreSQL et stockage big data. Calculs, graphiques et accès aux données dans des modules séparés | 1 à 5 |
| T2 | Collecte multi-sources | API (yfinance), fichiers CSV / Excel, news financières (flux RSS quand ils existent, scraping HTML des pages d'articles pour le contenu et pour les sites sans flux), avec gestion d'erreurs et logs | 2 |
| T3 | Stockage | PostgreSQL modélisé en Merise (patrimoine, comptes) ; stockage big data local pour les news, techno choisie en phase 2 | 1 et 2 |
| T4 | Agrégation et conformité | Nettoyage et homogénéisation des données, registre des traitements RGPD, procédures de purge | 2 |
| T5 | API REST données | FastAPI, authentification, validation des entrées (Pydantic), documentation OpenAPI, OWASP API Security Top 10 | 2 |
| T6 | Service LLM | Benchmark de services, paramétrage du service retenu, endpoint de synthèse | 3 |
| T7 | Modèle de sentiment et MLOps | Jeu de données public, entraînement, évaluation, API du modèle, versionnement données et modèles, tests, monitoring, livraison continue | 4 |
| T8 | Qualité et livraison | Tests pytest, CI GitHub Actions (ruff, pytest), CD par build d'images Docker, pré-production locale | 1 à 5 |
| T9 | Accessibilité, sécurité, éco-conception | Objectifs WCAG dans les critères d'acceptation, audit d'accessibilité, hash des mots de passe, services éco-responsables favorisés | 2 et 5 |

---

## 4. Environnements et contraintes techniques

### 4.1 Environnements

| Environnement | Détail |
| :--- | :--- |
| **Développement** | Windows, Python 3.14, PostgreSQL 18 installé en local, venv `.venv` dans le dossier du projet |
| **Bases de données** | `DEMO` (base fictive créée par le seed, cible par défaut) et `PROD` (données réelles, hors dépôt). Le choix se fait par la variable `ENVIRONMENT` du `.env` |
| **Intégration continue** | GitHub Actions, runner `ubuntu-latest`, Python 3.14 : lint (ruff) et tests (pytest) à chaque push et pull request sur `main` ([détail](../ci.md)) |
| **Pré-production** | Locale, dockerisée (app, APIs, PostgreSQL, stockage big data) |
| **Démonstration** | Laptop, base `DEMO` |

### 4.2 Contraintes techniques

| Contrainte | Conséquence |
| :--- | :--- |
| **Tout en local** | Aucun service cloud : les outils tournent sur le poste ou dans Docker |
| **Dépôt public** | Aucun secret ni donnée personnelle dans Git : `.env` et `settings/bank.yaml` ne sont pas versionnés, un modèle (`.env.example`, `bank.example.yaml`) l'est |
| **Données fictives** | Démo, tests et CI n'utilisent que la base de seed. Le script de seed refuse de tourner hors `ENVIRONMENT=DEMO` |
| **RGPD** | Donnée personnelle de la base : l'e-mail des comptes, mot de passe haché (argon2). Registre des traitements et procédures de purge prévus en phase 2 |
| **Windows** | Spark / Hive en natif sont ingérables sous Windows : le stockage big data passe par Docker |
| **Sources de données** | Cotations Yahoo Finance (usage pédagogique), figées dans le seed. Scraping soumis aux CGU et au `robots.txt` des sites |
| **Accessibilité de l'interface** | Limites de Streamlit à documenter (WCAG) |

---

## 5. Budget

**Budget monétaire : 0 €.** Tout tourne en local, aucun service cloud payant, aucun achat de matériel.

| Ressource | Choix |
| :--- | :--- |
| **Outils et bibliothèques** | Gratuits ou open source (Python, PostgreSQL, Streamlit, FastAPI, Docker, GitHub Actions, ruff, pytest, Mocodo), voir [`veille.md`](../veille.md) |
| **Données** | Sources gratuites : yfinance, fichiers CSV / Excel, flux RSS, pages web publiques |
| **Infrastructure** | Postes existants, Docker en local (gratuit pour l'usage personnel et l'éducation) |
| **Service LLM** | Choisi dans le benchmark de la phase 3, avec le budget 0 € comme critère éliminatoire |

---

## 6. Organisation du travail

| Élément | Mise en œuvre |
| :--- | :--- |
| **Méthode** | Agile en solo : sprints et rétrospectives (Scrum) avec un tableau Kanban |
| **Rôles** | Tous portés par le porteur du projet : priorisation, développement, animation des rituels |
| **Cycle** | Sprints de 2 semaines à partir du 2 novembre 2026 |
| **Backlog et suivi** | GitHub Projects : board Kanban, champ Sprint, issues numérotées (#N), milestones = phases de la roadmap |
| **Rituels** | Rétro en fin de sprint, notée dans une issue « Rétro sprint N » (ce qui a marché, ce qui a coincé, ce qu'on change, prévu vs fait), puis remplissage du sprint suivant |
| **Points de contrôle** | Bilan à chaque fin de phase, avec une marge avant la phase suivante |
| **Traçabilité** | Commits en français, chaque issue fermée par son commit (`closes #N`). [`roadmap.md`](../../roadmap.md) relie chaque tâche aux compétences du REAC |
| **Qualité** | CI à chaque push et pull request : lint (ruff) et tests (pytest). Détail dans [`ci.md`](../ci.md) |
| **Documentation** | Au fil de l'eau : [`ARCHITECTURE.md`](../../ARCHITECTURE.md) mis à jour en fin de session, une fiche par techno dans [`veille.md`](../veille.md) |

---

## 7. Planification

Détail des tâches par phase : [`roadmap.md`](../../roadmap.md).

| Phase | Période | Épreuve |
| :--- | :--- | :--- |
| **1. Fondations** (octobre : cadrage initial, avant la mise en place des sprints) | oct. – nov. 2026 | E1 (socle) |
| **2. Données** | mi-déc. 2026 – fév. 2027 | E1 |
| **3. Service LLM** | mi-mars – avr. 2027 | E2 |
| **4. ML et MLOps** | mai – juin 2027 | E3 |
| **5. Application et livraison** | mi-juil. – mi-août 2027 | E4 |
| **6. Rapport et soutenance** | mi-août – sept. 2027 | Soutenance mi-septembre |