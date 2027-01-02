# User stories — Personal Finance Tracker

Spécifications fonctionnelles de l'application sous forme de user stories. Chaque story donne son contexte, ses scénarios et ses critères de validation. Les critères d'accessibilité communs sont définis une fois ci-dessous (codes A1 à A9) et cités par chaque story.

**Phases** : celles du [cahier des charges](cahier_des_charges.md). Sans mention, la fonctionnalité existe déjà.

## Critères d'accessibilité (WCAG 2.2, niveau AA)

| Code | Critère | WCAG |
| :--- | :--- | :--- |
| A1 | Contraste du texte ≥ 4,5:1 | 1.4.3 |
| A2 | Information jamais portée par la couleur seule (signe, légende, libellé écrit) | 1.4.1 |
| A3 | Alternative textuelle pour chaque graphique (tableau ou description) | 1.1.1 |
| A4 | Toutes les actions utilisables au clavier | 2.1.1 |
| A5 | Champs libellés, erreurs décrites en texte | 3.3.1, 3.3.2 |
| A6 | Messages de statut perceptibles par un lecteur d'écran | 4.1.3 |
| A7 | Authentification sans test cognitif, collage et gestionnaire de mots de passe autorisés | 3.3.8 |
| A8 | Titres hiérarchisés, liens à l'intitulé explicite | 1.3.1, 2.4.4 |
| A9 | Messages laissés assez longtemps à l'écran | 2.2.1 |

---

## US1 : Consulter le patrimoine global et les KPI

**Story** : En tant qu'*admin*, je veux voir mon patrimoine, sa performance et sa répartition (page KPIs, période réglable), afin de suivre mon épargne.

**Scénarios**
1. *Quand* j'ouvre la page, *alors* je vois patrimoine total, performance marchés, TRI global, répartition par enveloppe, tableau mensuel et graphique.
2. *Quand* je change la période, *alors* le journal de bord, le tableau et le graphique se recalculent, pas les KPI généraux.

**Critères** : valeurs conformes aux vues SQL et à `logic/` ; avertissement si le cash en attente dépasse un seuil. Accessibilité : A1, A2, A3, A4.

## US2 : Consulter le dashboard d'une enveloppe

**Story** : En tant qu'*admin*, je veux le détail d'une enveloppe (ETF, PEA, CTO, PEE), afin d'analyser sa performance séparément.

**Scénarios**
1. *Quand* je choisis une enveloppe, *alors* je vois capital, performance, TRI, capital net après impôt, journal de bord et graphique.
2. *Quand* la période est trop courte, *alors* le graphique est masqué plutôt qu'affiché vide.

**Critères** : capital net au taux de l'enveloppe (`settings/config.yaml`) ; vue détaillée par produit pour un PEE multi-fonds ; chaque dashboard s'affiche sans erreur sur la base DEMO. Accessibilité : A1, A2, A3, A4.

## US3 : Saisir un mouvement

**Story** : En tant qu'*admin*, je veux enregistrer un flux cash ou une opération sur titres, afin que mes données restent à jour.

**Scénarios**
1. *Quand* je valide un achat d'ETF, *alors* deux mouvements sont créés : l'achat et son miroir sur la poche cash.
2. *Quand* je saisis une valeur non numérique, *alors* une erreur s'affiche et rien n'est enregistré.

**Critères** : signe appliqué automatiquement (vente et retrait négatifs, achat et dépôt positifs) ; confirmation avant enregistrement ; sélecteurs libellés « Enveloppe » (vue Titres) et « Compte » (vue Flux Cash) ; page réservée à `admin` (US7). Accessibilité : A4, A5, A6.

## US4 : Mettre à jour les cours et les fonds PEE

**Story** : En tant qu'*admin*, je veux mettre à jour les cours et les fonds PEE, afin que le patrimoine reflète les valeurs du jour.

**Scénarios**
1. *Étant donné* des fichiers PEE téléchargés, *quand* je clique « MAJ PEE », *alors* seules les dates absentes de la base sont insérées.
2. *Étant donné* aucun fichier ou une erreur du script, *alors* un message explicite s'affiche et rien n'est écrit.

**Critères** : aucun doublon si la mise à jour est relancée ; script de cours journalisé dans `logs/<env>/update_quotes.log`. Accessibilité : A4, A6, A9.

## US5 : Lire la synthèse des news et des tendances *(phase 3)*

**Story** : En tant qu'*admin*, je veux lire un résumé des news financières et leurs tendances, afin de suivre l'actualité sans tout lire.

**Scénarios**
1. *Quand* j'ouvre la page « News & tendances », *alors* je vois une synthèse avec sa date de mise à jour, ses tendances et les liens vers les articles sources.
2. *Étant donné* le service LLM indisponible ou aucune news, *alors* un message clair s'affiche et le reste de l'app fonctionne.

**Critères** : chaque tendance cite une source consultable ; la synthèse porte sur les 30 derniers jours (valeur paramétrable côté service). Accessibilité : A1, A8.

## US6 : Voir le sentiment des news *(phase 4)*

**Story** : En tant qu'*admin*, je veux voir le sentiment de chaque news, afin de repérer vite les nouvelles favorables ou défavorables.

**Scénarios**
1. *Quand* j'ouvre une news, *alors* son sentiment s'affiche à côté du titre.
2. *Étant donné* un jeton expiré ou l'API du modèle indisponible, *alors* le jeton est renouvelé, ou la news s'affiche sans sentiment avec une mention explicite.

**Critères** : appels à l'API couverts par des tests ; aucun jeton dans l'interface ni dans les logs. Accessibilité : A1, A2.

## US7 : S'authentifier *(phase 5)*

**Story** : En tant qu'*admin* ou *viewer*, je veux me connecter, afin d'accéder à l'app avec les droits de mon rôle.

**Scénarios**
1. *Quand* je me connecte avec un compte valide, *alors* j'accède aux pages de mon rôle.
2. *Quand* mes identifiants sont invalides ou ma session absente, *alors* un message générique s'affiche et aucune donnée n'est accessible.

**Critères** : mot de passe haché (argon2), jamais en clair ni dans les logs ; droits vérifiés côté API. Accessibilité : A4, A5, A7.

## US8 : Consulter en lecture seule *(phase 5)*

**Story** : En tant que *viewer*, je veux consulter l'app sans rien pouvoir modifier, afin de la présenter en démonstration sans risque.

**Scénarios**
1. *Quand* je me connecte en `viewer`, *alors* je vois KPI, dashboards et news, mais ni la page Saisie ni les boutons de mise à jour.
2. *Quand* j'ouvre la page Saisie par son adresse ou tente une écriture via l'API, *alors* l'accès est refusé avec un message explicite.

**Critères** : aucune donnée de la base `PROD` atteignable avec ce compte. Accessibilité : A1, A4, A5.
