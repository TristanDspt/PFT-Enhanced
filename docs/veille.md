# Veille technologique — PFT-Enhanced

> Une fiche par techno découverte au fil du projet : pourquoi ce choix, source et fiabilité, description rapide.
> Fiabilité : ★★★ doc officielle · ★★ auteur reconnu / article technique daté · ★ tuto ou forum (à recouper)

---

## FastAPI — octobre 2026
- **Choix / usage dans PFT** : framework retenu pour l'API données (#32) et l'API du modèle (phase 4).
- **Source** : [Documentation officielle FastAPI](https://fastapi.tiangolo.com/) — ★★★
- **Description** : framework web Python pour construire des API REST, avec validation des données par Pydantic et documentation OpenAPI générée automatiquement.
- **Alternatives** : Flask, Django REST Framework — écartées : FastAPI intègre nativement la validation des entrées (Pydantic) et la doc OpenAPI, deux exigences de C5 et C9 qui demanderaient des extensions avec Flask ; DRF impose Django, hors périmètre du projet. Framework déjà pratiqué en cours ([projet cinedata](https://github.com/TristanDspt/cinedata)).

## GitHub Projects — novembre 2026
- **Choix / usage dans PFT** : pilotage agile du projet : board Kanban, sprints de 2 semaines (champ Iteration), milestones par phase, issues fermées par les commits (`closes #N`).
- **Source** : [Documentation GitHub — About Projects](https://docs.github.com/en/issues/planning-and-tracking-with-projects/learning-about-projects/about-projects) — ★★★
- **Description** : outil de gestion de projet intégré à GitHub, relié directement aux issues et aux pull requests du dépôt.
- **Alternatives** : Jira, Trello — écartées : GitHub Projects est intégré au dépôt, les issues sont liées directement au code et se ferment automatiquement par les commits (`closes #N`), sans outil ni compte supplémentaire. Gratuit, ce qui respecte la contrainte de budget 0 €.

## ruff — novembre 2026
- **Choix / usage dans PFT** : linter du projet (`pyproject.toml`), lancé en local et bientôt en CI (#10).
- **Source** : [Documentation officielle ruff](https://docs.astral.sh/ruff/) — ★★★
- **Description** : linter Python écrit en Rust, configurable par familles de règles (E, F, I, UP…).
- **Alternatives** : flake8, pylint, isort — écartées : ruff regroupe leurs règles dans un seul outil, configuré dans un seul fichier, et s'exécute beaucoup plus vite, ce qui compte une fois lancé à chaque push en CI.

## Docker — novembre 2026
- **Choix / usage dans PFT** : prévu pour le stockage big data local (#25) puis la livraison de l'app et des API (phase 5).
- **Source** : [Documentation officielle Docker](https://docs.docker.com/get-started/) — ★★★ ; découverte initiale via plusieurs tutos YouTube (★), recoupés avec la doc
- **Description** : outil de conteneurisation : chaque service tourne dans un conteneur isolé et reproductible, orchestrés ensemble avec docker-compose.
- **Alternatives** : Podman, installation native des services — écartées : Docker est le standard du marché, vu en cours, et rend la stack reproductible en une commande (la stack big data en natif sous Windows serait ingérable).

## pytest — novembre 2026
- **Choix / usage dans PFT** : framework de tests du projet, prévu pour les tests des fonctions pures de `st_logic.py` (#9) puis lancé en CI (#10).
- **Source** : [Documentation officielle pytest](https://docs.pytest.org/) — ★★★
- **Description** : framework de tests Python : des fonctions préfixées `test_` contenant des `assert`, découvertes et lancées automatiquement par la commande `pytest`.
- **Alternatives** : unittest (bibliothèque standard Python) — écarté : pytest demande moins de code (un simple `assert` au lieu des méthodes `assertEqual`…), propose des fixtures pour préparer les données de test, et c'est l'outil vu en cours et le plus répandu.

## Mocodo — novembre 2026
- **Choix / usage dans PFT** : outil de modélisation Merise du schéma v2 (#1). Le MCD est écrit en texte (`docs/merise/MCD.mcd`), rendu en image (`docs/merise/MCD.svg`).
- **Source** : [Mocodo — site officiel et documentation](https://www.mocodo.net/) — ★★★
- **Description** : outil open source de modélisation Merise : on décrit les entités, les associations et les cardinalités dans un texte simple, Mocodo dessine le MCD au formalisme Merise et peut en dériver le MLD et le SQL.
- **Alternatives** : Looping, JMerise — écartées : modélisation à la souris dans un fichier binaire, illisible dans un diff Git et lent à modifier. Avec Mocodo, le MCD est du texte versionné avec le reste du projet : chaque changement de modèle se lit ligne par ligne dans l'historique Git. Limite assumée : le MPD reste écrit à la main (`db/schema/create_schema_v2.sql`), car Mocodo ne génère pas les contraintes CHECK, les index ni les commentaires.

## GitHub Actions — décembre 2026
- **Choix / usage dans PFT** : chaîne d'intégration continue (#10) : à chaque push et pull request sur `main`, lint (`ruff check`) puis tests (`pytest`). Réutilisable plus tard pour la livraison continue (phase 5).
- **Source** : [Documentation officielle GitHub Actions](https://docs.github.com/en/actions) — ★★★ ; découverte initiale en cours (survol), approfondie avec la doc
- **Description** : service d'automatisation intégré à GitHub : des workflows décrits en YAML dans `.github/workflows/` se déclenchent sur des événements (push, PR...) et s'exécutent sur des runners hébergés par GitHub.
- **Alternatives** : GitLab CI, Jenkins — non étudiées : le repo est déjà sur GitHub, donc GitHub Actions est natif (aucun serveur ni compte supplémentaire), gratuit sur repo public et adapté à la stack Python (ruff + pytest).

## argon2-cffi (hash des mots de passe) — décembre 2026
- **Choix / usage dans PFT** : hash des mots de passe de la table `app_user` (colonne `password_hash`), d'abord dans le seed de démo (#6), puis pour l'authentification de l'API données (#32).
- **Source** : [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — ★★ (référence de sécurité, pas une doc d'outil) ; [Documentation argon2-cffi](https://argon2-cffi.readthedocs.io/en/stable/) — ★★★
- **Description** : bibliothèque Python pour Argon2, algorithme de hash de mots de passe volontairement lent et gourmand en mémoire, ce qui rend coûteuses les attaques par essais répétés. `PasswordHasher().hash(mot_de_passe)` produit l'empreinte à stocker en base ; `.verify(empreinte, mot_de_passe)` la vérifie sans jamais déchiffrer quoi que ce soit.
- **Alternatives** : bcrypt — écarté : l'OWASP recommande Argon2id en premier choix (configuration minimale : 19 Mio de mémoire, 2 itérations, parallélisme 1) et ne conserve bcrypt que pour les systèmes anciens où Argon2 n'est pas disponible. Choix cohérent avec l'exigence OWASP API Security Top 10 du roadmap (#32).

## MongoDB — décembre 2026
- **Choix / usage dans PFT** : stockage big data des news collectées (#22, #25). Chaque article est un document JSON (titre, source, date, contenu, métadonnées), interrogé depuis Python avec `pymongo` et requêté avec le langage propre à MongoDB (filtres, pipeline d'agrégation, index) pour #26. Choix validé avec le formateur.
- **Source** : [Documentation officielle MongoDB](https://www.mongodb.com/docs/manual/) — ★★★
- **Description** : base de données NoSQL orientée documents : les données sont stockées en documents de type JSON (BSON), sans schéma fixe imposé, regroupés en collections. Requêtes par filtres sur les champs, pipeline d'agrégation pour les traitements (regroupements, comptages, tris), index dont un index texte pour la recherche dans les contenus.
- **Alternatives** : Hive / Spark — écartés : écosystème Hadoop lourd à faire tourner en local sous Windows, surdimensionné pour le volume du projet. Elasticsearch — écarté : moteur de recherche plus lourd à exploiter, la recherche plein texte de MongoDB suffit au besoin. PostgreSQL (colonnes JSONB) — écarté : déjà utilisé pour les données relationnelles du projet, il ne constitue pas un système big data distinct au sens du référentiel (C1, C2). Les sites de news n'ont pas tous la même structure : le modèle document évite de figer un schéma.