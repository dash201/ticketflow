# Conception du frontend

Interface web de TicketFlow, dans `front/`. Elle consomme l'API de `back/` sans rien ajouter à la logique métier : les règles et les permissions restent vérifiées par l'API, l'interface évite seulement de proposer une action qui serait refusée.

## Objectif

Permettre à un client de suivre ses demandes, à un agent de traiter les tickets et à un admin de gérer son équipe, sans passer par Swagger.

## Écrans

| Adresse | Contenu | Accès |
|---------|---------|-------|
| `/login`, `/register`, `/forgot-password` | Compte et session | Public |
| `/reset-password/{uid}/{token}` | Nouveau mot de passe, depuis le lien reçu par email | Public |
| `/invitations/{token}` | Accepter une invitation, depuis le lien reçu par email | Connecté |
| `/organizations/new` | Créer une organisation | Connecté |
| `/organizations/{slug}/tickets` | Liste : filtres, recherche, tri, pages, export CSV (agents et admins) | Membre |
| `/organizations/{slug}/tickets/new` | Créer un ticket | Membre |
| `/organizations/{slug}/tickets/{number}` | Ligne de statut, conversation, notes internes, assignation, priorité | Membre |
| `/organizations/{slug}/dashboard` | Statistiques | Admin |
| `/organizations/{slug}/members` | Rôles et invitations | Admin |

Hors périmètre pour l'instant : mode sombre, version anglaise, temps réel, page de profil, réglages de l'organisation, modification du texte d'un ticket ou d'un commentaire, suppressions.

## Principe visuel : la ligne de statut

Le statut d'un ticket est une ligne avec des arrêts. Elle montre les étapes déjà passées, l'étape actuelle et les seuls changements permis à l'utilisateur. Le reste de l'interface est sobre, et les couleurs vives sont réservées aux statuts.

## Choix techniques

| Choix | Raison | Alternative écartée |
|-------|--------|---------------------|
| React + Vite | Tout est derrière une connexion : pas besoin de rendu côté serveur | Next.js |
| Types générés depuis OpenAPI (`openapi-typescript`, `openapi-fetch`) | Un changement de l'API devient une erreur de compilation | Types écrits à la main |
| TanStack Query | Cache, chargement et rafraîchissement des données de l'API | `useEffect` et état global |
| React Router | Les filtres vivent dans l'URL : une liste filtrée se partage | |
| CSS Modules | Style propre au projet, sans dépendance | Bibliothèque de composants |
| Vitest et Playwright | Règles testées seules, parcours complet testé dans un vrai navigateur avec la vraie API | |

## Session

Les tokens sont gardés dans `localStorage`. Le token d'accès dure 15 minutes ; quand l'API répond 401, le client le renouvelle une fois puis renvoie la requête. L'API n'accepte chaque refresh token qu'une fois : un verrou partagé entre les onglets (`navigator.locks`) empêche deux renouvellements simultanés, qui déconnecteraient l'utilisateur.

Limite connue : un script malveillant injecté dans la page pourrait lire ces tokens. React échappe tout ce qu'il affiche, ce qui réduit ce risque. Un cookie `httpOnly` l'éliminerait, au prix d'une protection CSRF et d'un changement de l'authentification de l'API.
