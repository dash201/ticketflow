# TicketFlow — Frontend

Interface web de TicketFlow, à venir. Elle consommera l'API du dossier [`back/`](../back).

- API en local : `http://localhost:8000/api/v1/` (Swagger : `http://localhost:8000/api/docs/`)
- Adresse prévue du frontend en développement : `http://localhost:5173`

Les emails envoyés par l'API contiennent des liens vers ces pages, que le frontend devra fournir :

| Page | Rôle |
|------|------|
| `/invitations/{token}` | Accepter une invitation |
| `/reset-password/{uid}/{token}` | Choisir un nouveau mot de passe |
| `/organizations/{slug}/tickets/{number}` | Voir un ticket |
