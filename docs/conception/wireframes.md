# Parcours utilisateurs et wireframes — Personal Finance Tracker

Modélisation des parcours (schéma fonctionnel) et maquettes basse fidélité des écrans. Les données affichées sont des gabarits (`XXX €`), aucune donnée réelle. Chaque écran renvoie aux [user stories](user_stories.md).

## Parcours

Les rôles `admin` et `viewer` partagent la consultation. Seul `admin` accède à la saisie et aux mises à jour.

```mermaid
flowchart TD
    A([Ouverture de l'app]) --> B[Connexion]
    B -->|identifiants invalides| B
    B -->|session valide| C[KPIs]
    C <--> D[Dashboards]
    C <--> E[News et tendances]
    D <--> E
    C -->|ouvre Saisie| F{Rôle ?}
    F -->|admin| G[Saisie et mises à jour]
    F -->|viewer| H[Accès refusé]
    G --> C
    H --> C
```

## Écrans

| Écran | Stories | Statut |
| :--- | :--- | :--- |
| [Connexion](#connexion) | US7, US8 | À venir (phase 5) |
| [KPIs](#kpis) | US1 | Existant |
| [Dashboards](#dashboards) | US2 | Existant |
| [Saisie](#saisie) | US3, US4 | Existant |
| [News et tendances](#news-et-tendances) | US5, US6 | À venir (phases 3 et 4) |

### Connexion

![Wireframe de la page de connexion](../images/wireframes/wireframe_connexion.svg)

Le message d'erreur est écrit en toutes lettres et ne précise pas si l'e-mail ou le mot de passe est faux.

### KPIs

![Wireframe de la page KPIs](../images/wireframes/wireframe_kpis.svg)

Le tableau mensuel sert d'alternative textuelle au graphique. L'avertissement de cash en attente n'apparaît qu'au-delà d'un seuil.

### Dashboards

![Wireframe de la page Dashboards](../images/wireframes/wireframe_dashboards.svg)

Le graphique est masqué sur les périodes trop courtes. La vue détaillée n'est proposée que pour le PEE multi-fonds.

### Saisie

![Wireframe de la page Saisie](../images/wireframes/wireframe_saisie.svg)

Toute opération passe par une fenêtre de confirmation. Page absente du parcours `viewer`.

### News et tendances

![Wireframe de la page News et tendances](../images/wireframes/wireframe_news.svg)

Le sentiment est écrit en toutes lettres, jamais porté par la couleur seule. En cas de service indisponible, le message d'état s'affiche et le reste de la page reste utilisable.
