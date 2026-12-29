# TicketFlow — Frontend

Interface web de TicketFlow : React, TypeScript et Vite. Elle consomme l'API du dossier [`back/`](../back). Les choix sont expliqués dans [docs/frontend.md](../docs/frontend.md).

## Lancer

Node 20.19 ou plus récent (Node 24 conseillé). L'API doit tourner sur `http://localhost:8000` (voir le [README principal](../README.md)).

```bash
npm install
npm run dev
```

L'interface s'ouvre sur `http://localhost:5173`. Avec les données de `manage.py seed`, connectez-vous par exemple avec `agent1@acme.example.com` et le mot de passe affiché par la commande.

Pour une API à une autre adresse, définir `VITE_API_URL` avant `npm run dev` ou `npm run build`.

## Vérifier

```bash
npm run lint
npm test          # règles : session, transitions, filtres
npm run build     # types, puis version de production dans dist/
npm run e2e       # parcours complets dans un navigateur, avec la vraie API
```

`npm run e2e` lance lui-même l'API sur une base neuve. Il faut avoir installé les dépendances de `back/`, puis un navigateur avec `npx playwright install chromium`. Pour utiliser Edge, déjà présent sous Windows : `E2E_CHANNEL=msedge npm run e2e`.

## Organisation

| Dossier | Contenu |
|---------|---------|
| `src/api/` | Client de l'API, session, requêtes, types générés |
| `src/lib/` | Règles sans affichage : transitions, filtres, libellés |
| `src/components/` | Mise en page, ligne de statut, formulaires |
| `src/pages/` | Une page par écran |
| `e2e/` | Tests dans un navigateur |

## Quand l'API change

Les types TypeScript viennent du schéma OpenAPI. Après un changement de l'API :

```bash
cd back && python manage.py spectacular --file ../front/openapi.yml
cd ../front && npm run api:types
```

La compilation montre ensuite ce qui est à adapter. La CI refuse un schéma qui n'est plus à jour.

## Mise en ligne

`dist/` est un site statique. Le serveur doit renvoyer `index.html` pour toute adresse inconnue, sinon les liens des emails donneraient une erreur 404. Côté API, `CORS_ORIGINS` et `FRONTEND_URL` doivent contenir l'adresse du site.
