# TicketFlow

**Système de gestion de tickets de support client multi-tenant** — API REST construite avec Django 6 et Django REST Framework, et interface web en React.

TicketFlow permet à plusieurs organisations d'utiliser une seule instance pour gérer leurs tickets de support. Chaque organisation dispose de son espace isolé avec ses propres agents, clients et tickets — le tout exposé via une API REST propre, documentée en OpenAPI, et prête à être consommée par n'importe quel frontend.

---

## Le problème

Les PME et startups ont besoin de centraliser les demandes de support de leurs utilisateurs, mais les solutions existantes (Zendesk à $19-115/agent/mois, Freshdesk à $15-79/agent/mois) sont trop coûteuses ou trop complexes. Il n'existe pas de solution open-source légère, multi-tenant, et exposant une API REST propre pour s'intégrer à n'importe quel frontend ou outil tiers.

| Critère | Zendesk | Freshdesk | TicketFlow |
|---------|---------|-----------|------------|
| Modèle | SaaS propriétaire | SaaS propriétaire | Open-source, self-hosted |
| Multi-tenant | Oui (SaaS natif) | Oui (SaaS natif) | Oui (base et tables partagées, données filtrées par organisation) |
| API REST | Oui | Oui | Oui — API-first |
| Prix | $19-115/agent/mois | $15-79/agent/mois | Gratuit |
| Personnalisation | Limitée | Limitée | Totale (code source) |

## Stack technique

| Couche | Technologie |
|--------|-------------|
| Langage | Python 3.12+ |
| Framework | Django 6.0 + DRF 3.17 |
| Auth | Simple JWT (access + refresh + rotation + blacklist) |
| Docs API | drf-spectacular (OpenAPI 3.0, Swagger UI, Redoc) |
| Filtrage | django-filter |
| Base de données | PostgreSQL 16 |
| Cache / Broker | Redis 7 |
| Tâches async | Celery 5.x |
| Containerisation | Docker + docker-compose |
| CI | GitHub Actions (ruff, migrations, pytest sur PostgreSQL, check --deploy, docker compose) |
| Frontend | React 19, TypeScript, Vite, TanStack Query |
| Tests | pytest + pytest-django, Vitest, Playwright |
| Linting | ruff, ESLint |

## Architecture

```
Client HTTP → DRF View → Serializer → Service Layer → ORM (Models) → PostgreSQL
```

Le projet suit le pattern **Service Layer** : les views sont thin (validation + routing), les models sont thin (schéma + managers), et toute la logique métier (transitions de statut, génération de numéros, notifications) vit dans la couche service.

L'isolation multi-tenant utilise la stratégie **Shared Database, Shared Schema** : toutes les organisations partagent les mêmes tables, et chaque QuerySet est filtré par `organization_id`.

### Structure du projet

```
ticketflow/
├── back/                      # API Django
│   ├── config/
│   │   ├── settings/
│   │   │   ├── base.py
│   │   │   ├── development.py # SQLite, emails dans la console, sans Redis
│   │   │   ├── docker.py      # développement avec docker compose
│   │   │   ├── test.py
│   │   │   └── production.py
│   │   ├── urls.py
│   │   ├── celery.py
│   │   └── wsgi.py
│   ├── apps/
│   │   ├── accounts/          # User (connexion par email), JWT, mot de passe oublié
│   │   ├── organizations/     # Organization, Membership, invitations
│   │   └── tickets/           # Tickets, commentaires, historique, notifications, dashboard, accès sans compte
│   ├── manage.py
│   ├── Dockerfile
│   ├── requirements.txt       # dépendances de l'application
│   ├── requirements-dev.txt   # + tests et linting
│   ├── pytest.ini
│   └── .env.example
├── front/                     # interface web React (voir front/README.md)
├── docs/                      # cahier des charges, UML, MCD, exemples cURL
├── docker-compose.yml
└── .github/workflows/ci.yml
```

### Rôles et permissions

Chaque compte est rattaché à une organisation via la table `Membership` avec l'un des 3 rôles :

| Rôle | Périmètre |
|------|-----------|
| **ADMIN** | Gère l'organisation, les membres, voit tous les tickets et stats |
| **AGENT** | Traite les tickets, change les statuts, peut être assigné |
| **CLIENT** | Soumet des tickets, ne voit que les siens, commente |

Le compte est facultatif pour un client. Chaque organisation a un formulaire public (`/aide/acme`) : la personne donne son nom et son email, puis suit sa demande et y répond avec un lien reçu par email. Si elle crée un compte plus tard avec la même adresse, elle peut y ajouter ses demandes. Un admin peut fermer le formulaire.

Un utilisateur peut appartenir à plusieurs organisations avec des rôles différents.

### Workflow des tickets

```
NEW ──→ OPEN ←──→ PENDING
          │ ↑         │
          ↓ │         ↓
         RESOLVED ←───┘
             │
             ↓
          CLOSED
```

Les transitions sont contrôlées par une machine à états (`state_machine.py`). Toute transition invalide est rejetée par l'API avec un message explicite.

Le client peut rouvrir son ticket résolu, qui est sinon fermé automatiquement après 7 jours. Un admin peut rouvrir un ticket fermé. Une réponse publique du client sur un ticket en attente le repasse en `OPEN`.

## Installation

### Avec Docker

Lance l'API, PostgreSQL, Redis, le worker Celery et le planificateur Celery beat.

```bash
# Cloner le repo
git clone https://github.com/dash201/ticketflow.git
cd ticketflow

# Lancer les services (les migrations sont appliquées au démarrage)
docker compose up --build --detach --wait

# Charger les données de démo
docker compose exec web python manage.py seed

# L'API est accessible sur http://localhost:8000/api/v1/
```

### Sans Docker

Python 3.12+ suffit : la base est un fichier SQLite et les emails s'affichent dans la console.

```bash
cd back
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env             # puis choisir une SECRET_KEY
python manage.py migrate
python manage.py seed
python manage.py runserver
```

### Interface web

Avec l'API lancée, dans un autre terminal :

```bash
cd front
npm install
npm run dev      # http://localhost:5173
```

### Données de démo

La commande `manage.py seed` crée 2 organisations (`acme` et `globex`) avec un admin, 2 agents, 2 clients et des tickets dans chaque statut. Elle affiche les emails et le mot de passe des comptes, et refuse de s'exécuter en production.

### Tests

Depuis le dossier `back/` :

```bash
pytest          # SQLite
pytest --cov    # avec la couverture
ruff check .
```

Pour lancer les tests sur PostgreSQL avec Docker, depuis la racine :

```bash
docker compose run --rm --user root -e TEST_DATABASE=postgresql -e DJANGO_SETTINGS_MODULE=config.settings.test web sh -c "pip install -r requirements-dev.txt && pytest"
```

## Endpoints API

Tous les endpoints sont préfixés par `/api/v1/`. La documentation interactive est accessible sur :

- **Swagger UI** : `http://localhost:8000/api/docs/`
- **Redoc** : `http://localhost:8000/api/redoc/`

| Endpoint | Rôle |
|----------|------|
| `auth/register/`, `auth/login/`, `auth/refresh/`, `auth/logout/` | Compte et session |
| `auth/me/`, `auth/change-password/` | Profil et mot de passe |
| `auth/password-reset/`, `auth/password-reset/confirm/` | Mot de passe oublié |
| `organizations/`, `organizations/{slug}/` | Organisations de l'utilisateur |
| `organizations/{slug}/members/`, `.../invite/`, `.../invitations/` | Membres et invitations |
| `invitations/accept/` | Accepter une invitation |
| `organizations/{slug}/tickets/`, `.../tickets/{number}/` | Tickets : filtres, recherche, tri, pagination |
| `.../tickets/{number}/status/`, `.../tickets/{number}/assign/` | Workflow et assignation |
| `.../tickets/{number}/comments/`, `.../tickets/{number}/history/` | Commentaires et historique |
| `organizations/{slug}/tickets/export/` | Export CSV (agents et admins) |
| `organizations/{slug}/dashboard/` | Statistiques (admins) |
| `public/organizations/{slug}/`, `.../tickets/` | Formulaire public, sans compte |
| `public/tickets/{token}/`, `.../comments/`, `.../status/`, `.../claim/` | Suivi par lien secret, rattachement à un compte |

Une organisation dont on n'est pas membre répond 404, pour ne pas révéler qu'elle existe. Un rôle insuffisant répond 403.


### Exemple

```bash
API=http://localhost:8000/api/v1

# Se connecter avec un compte de démo : la réponse contient access et refresh
curl -X POST "$API/auth/login/" -H "Content-Type: application/json" \
  -d '{"email": "agent1@acme.example.com", "password": "Demo-ticketflow-2026"}'

# Lister les tickets urgents (ACCESS : le token access reçu)
curl "$API/organizations/acme/tickets/?priority=URGENT" -H "Authorization: Bearer $ACCESS"
```

Toutes les opérations ont leur exemple dans [docs/exemples-curl.md](./docs/exemples-curl.md).

## Contribuer

1. Créer une branche à partir de `main`.
2. Écrire un test qui échoue, puis le code qui le fait passer. La logique métier va dans `services.py`, pas dans les vues.
3. Vérifier avant de committer, depuis `back/` :

```bash
ruff check .
python manage.py makemigrations --check --dry-run
pytest
```

La CI relance ces contrôles avec PostgreSQL, puis démarre tout l'environnement Docker.

## Documentation technique

La conception complète du projet est documentée dans 4 fichiers :

| Document | Contenu |
|----------|---------|
| [Cahier des Charges](./docs/ticketflow-cdc.html) | Contexte, objectifs, user stories, MoSCoW, workflow, stack, chronogramme (Gantt) |
| [Analyse UML](./docs/ticketflow-uml.html) | Cas d'utilisation, classes, séquences (13 diagrammes), activités (9 diagrammes) |
| [MCD / MLD](./docs/ticketflow-mcd.html) | Modèle conceptuel, modèle logique, dictionnaire de données, contraintes d'intégrité |
| [Conception du frontend](./docs/frontend.md) | Écrans, choix techniques, gestion de la session |


## Licence

[MIT](./LICENSE)
