# Chaîne d'intégration continue (CI)

## Déclencheurs

Le workflow démarre dans trois cas :

| Événement | Quand | Ce qu'il vérifie |
|---|---|---|
| `pull_request` vers `main` | À l'ouverture et à chaque nouveau commit d'une PR | Le résultat fusionné (branche + `main`), **avant** le merge |
| `push` sur `main` | Après un merge ou un push direct sur `main` | Que `main` reste sain, **après** le merge |
| `workflow_dispatch` | Bouton « Run workflow » de l'onglet Actions | Relance manuelle sans commit factice |

Un push sur une autre branche ne déclenche rien tant qu'aucune PR n'est ouverte : le filtre `branches: [ main ]` évite d'exécuter deux fois le même workflow pour un même changement.

## Jobs

Deux jobs indépendants, exécutés en parallèle, chacun sur une machine virtuelle neuve (`ubuntu-latest`) :

| Job | Rôle | Commande |
|---|---|---|
| `lint` | Analyse statique du code (style, imports, erreurs logiques) | `ruff check .` |
| `test` | Exécution des tests unitaires | `pytest` |

Séparer les jobs permet de voir les deux verdicts dans le même run : un échec du lint n'empêche pas d'apprendre que des tests sont aussi en échec.

### Étapes de chaque job

Les deux jobs partagent la même préparation, car chaque job démarre sur une machine vierge :

1. **Récupérer le code** : `actions/checkout@v7`.
2. **Installer Python** : `actions/setup-python@v7`, version `3.14` (identique à l'environnement de développement), avec cache pip.
3. **Installer les dépendances** : `pip install -r requirements-dev.txt`.
4. **Lancer la vérification** : `ruff check .` (job `lint`) ou `pytest` (job `test`).

Si une étape échoue, les suivantes du même job ne sont pas exécutées et le job passe en échec.

## Dépendances

- `requirements.txt` : dépendances de l'application.
- `requirements-dev.txt` : outils de développement (`ruff`, `pytest`). Il inclut `requirements.txt` via `-r requirements.txt`, donc rien n'est dupliqué, et les outils de dev ne finissent pas dans l'image de production (livraison prévue en phase 5).

## Cache pip

Le cache de `setup-python` conserve les paquets téléchargés d'un run à l'autre. Sa clé est le hash de `requirements.txt` et de `requirements-dev.txt` (option `cache-dependency-path`) : le cache est réutilisé tant que les dépendances ne changent pas, et reconstruit dès qu'elles changent. Le gain de temps constaté est faible (un run dure environ 40 secondes), il deviendra plus net avec des dépendances plus lourdes.

## Configuration des outils

- **ruff** : règles définies dans `pyproject.toml` (`[tool.ruff]`).
- **pytest** : `testpaths` et `pythonpath` définis dans `pyproject.toml` (`[tool.pytest.ini_options]`).
- Les tests utilisent des données fictives et n'ont besoin ni de la base PostgreSQL, ni du fichier `.env` : ils tournent à l'identique en local et en CI.

## Exécution et lecture des résultats

1. Onglet **Actions** du dépôt GitHub : liste des runs.
2. Clic sur un run : liste des jobs (`lint`, `test`).
3. Clic sur un job : étapes dépliables avec leurs logs.

Statut : 🟡 en cours, ✅ réussi, ❌ échoué. Dans une PR, les checks apparaissent en bas de la page ; le badge du README reflète le dernier run de `main`.

**Notification** : en cas d'échec d'un run, GitHub envoie un mail à la personne qui l'a déclenché. L'échec est donc signalé sans avoir à ouvrir l'onglet Actions.

### Reproduire la CI en local

```bash
pip install -r requirements-dev.txt
ruff check .
pytest
```

## Preuve de fonctionnement

Sur la PR #38, un test a été volontairement cassé (`test_net_capital_taxes_gain`, taux du CTO 31,4 % à la place du taux PEA 18,6 %) :

- job `lint` : ✅ ; job `test` : ❌, avec le nom du test et l'assertion en échec dans les logs ;
- après restauration du test, les deux jobs repassent au ✅.

<!-- À ajouter : captures docs/images/ci-echec.png et docs/images/ci-succes.png -->

## Limites assumées

- **Pas de protection de branche** sur `main` : en phase de développement solo, aucun code n'est en production, le merge d'une PR en échec reste donc techniquement possible. Une règle exigeant les checks `lint` et `test` verts est prévue à la mise en production.
- **Pas de mesure de couverture de code** : prévu ultérieurement.
- **Tests de l'API** (#33) et **livraison continue / Docker** (C19, phase 5) : hors périmètre de cette CI.