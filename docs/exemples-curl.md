# Exemples cURL

Un exemple pour chaque opération de l'API. Les commandes sont écrites pour bash (sous Windows : Git Bash) et utilisent les données de démo de `python manage.py seed` (à lancer depuis `back/`). Sous Windows, évitez les accents dans `-d` : cURL ne les envoie pas toujours en UTF-8.

```bash
API=http://localhost:8000/api/v1
```

Les valeurs en majuscules (`$ACCESS`, `$COMMENT_ID`...) viennent des réponses précédentes. Par exemple, `POST /auth/login/` retourne les tokens à placer dans `ACCESS` et `REFRESH`.

## Compte et session

```bash
# Créer un compte (retourne l'utilisateur et ses tokens)
curl -X POST "$API/auth/register/" -H "Content-Type: application/json" \
  -d '{"email": "nadia@example.com", "password": "Un-mot-de-passe-42", "first_name": "Nadia"}'

# Se connecter
curl -X POST "$API/auth/login/" -H "Content-Type: application/json" \
  -d '{"email": "admin@acme.example.com", "password": "Demo-ticketflow-2026"}'

# Renouveler les tokens (l'ancien refresh token n'est plus valable ensuite)
curl -X POST "$API/auth/refresh/" -H "Content-Type: application/json" \
  -d "{\"refresh\": \"$REFRESH\"}"

# Voir son profil
curl "$API/auth/me/" -H "Authorization: Bearer $ACCESS"

# Modifier son profil (changer d'email demande aussi current_password)
curl -X PATCH "$API/auth/me/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"last_name": "Martin"}'

# Demander un lien de réinitialisation du mot de passe
curl -X POST "$API/auth/password-reset/" -H "Content-Type: application/json" \
  -d '{"email": "client2@acme.example.com"}'

# Choisir un nouveau mot de passe avec le lien reçu : .../reset-password/<uid>/<token>
curl -X POST "$API/auth/password-reset/confirm/" -H "Content-Type: application/json" \
  -d "{\"uid\": \"$RESET_UID\", \"token\": \"$RESET_TOKEN\", \"new_password\": \"Encore-un-autre-73\"}"
```

## Organisations

```bash
# Créer une organisation (le slug est généré à partir du nom)
curl -X POST "$API/organizations/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"name": "Initech", "timezone": "Europe/Paris"}'

# Lister ses organisations
curl "$API/organizations/" -H "Authorization: Bearer $ACCESS"

# Voir une organisation
curl "$API/organizations/acme/" -H "Authorization: Bearer $ACCESS"

# Modifier ses réglages (admin)
curl -X PATCH "$API/organizations/acme/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"auto_assign": true, "language": "fr"}'

# Voir les statistiques (admin)
curl "$API/organizations/acme/dashboard/" -H "Authorization: Bearer $ACCESS"
```

## Membres et invitations

```bash
# Inviter quelqu'un par email (admin)
curl -X POST "$API/organizations/acme/invite/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"email": "nadia@example.com", "role": "AGENT"}'

# Lister les invitations en attente (admin)
curl "$API/organizations/acme/invitations/" -H "Authorization: Bearer $ACCESS"

# Accepter une invitation, connecté avec le compte invité
curl -X POST "$API/invitations/accept/" -H "Authorization: Bearer $INVITED_ACCESS" -H "Content-Type: application/json" \
  -d "{\"token\": \"$INVITATION_TOKEN\"}"

# Annuler une invitation (admin)
curl -X DELETE "$API/organizations/acme/invitations/$INVITATION_ID/" -H "Authorization: Bearer $ACCESS"

# Lister les membres (agent ou admin)
curl "$API/organizations/acme/members/" -H "Authorization: Bearer $ACCESS"

# Changer le rôle d'un membre (admin)
curl -X PATCH "$API/organizations/acme/members/$MEMBER_ID/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"role": "CLIENT"}'

# Retirer un membre (admin)
curl -X DELETE "$API/organizations/acme/members/$MEMBER_ID/" -H "Authorization: Bearer $ACCESS"
```

## Tickets

```bash
# Créer un ticket
curl -X POST "$API/organizations/acme/tickets/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"subject": "Page blanche", "description": "La page des factures est vide.", "priority": "HIGH"}'

# Lister les tickets : filtres, recherche, tri et pagination
curl "$API/organizations/acme/tickets/?status=NEW&status=OPEN&search=facture&ordering=-priority&page_size=50" \
  -H "Authorization: Bearer $ACCESS"

# Exporter les tickets en CSV, avec les mêmes filtres (agent ou admin)
curl "$API/organizations/acme/tickets/export/?priority=HIGH" -H "Authorization: Bearer $ACCESS" -o tickets.csv

# Voir un ticket et son historique
curl "$API/organizations/acme/tickets/1/" -H "Authorization: Bearer $ACCESS"

# Modifier un ticket
curl -X PATCH "$API/organizations/acme/tickets/1/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"priority": "LOW"}'

# Changer le statut (agent ou admin)
curl -X PATCH "$API/organizations/acme/tickets/1/status/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"status": "OPEN"}'

# Assigner le ticket (agent ou admin) ; null pour le désassigner
curl -X PATCH "$API/organizations/acme/tickets/1/assign/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d "{\"agent_id\": \"$AGENT_ID\"}"
```

## Commentaires et historique

```bash
# Ajouter un commentaire (is_internal : invisible pour les clients)
curl -X POST "$API/organizations/acme/tickets/1/comments/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"body": "Erreur visible dans les journaux du serveur.", "is_internal": true}'

# Lister les commentaires
curl "$API/organizations/acme/tickets/1/comments/" -H "Authorization: Bearer $ACCESS"

# Modifier son commentaire (dans les 15 minutes)
curl -X PATCH "$API/organizations/acme/tickets/1/comments/$COMMENT_ID/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"body": "Erreur visible dans les journaux du serveur de paiement."}'

# Supprimer un commentaire (son auteur ou un admin)
curl -X DELETE "$API/organizations/acme/tickets/1/comments/$COMMENT_ID/" -H "Authorization: Bearer $ACCESS"

# Voir l'historique : commentaires et changements, dans l'ordre
curl "$API/organizations/acme/tickets/1/history/" -H "Authorization: Bearer $ACCESS"

# Supprimer un ticket (admin)
curl -X DELETE "$API/organizations/acme/tickets/1/" -H "Authorization: Bearer $ACCESS"
```

## Accès sans compte

Pour les clients qui n'ont pas de compte. `TOKEN` est la fin du lien reçu par email : `.../suivi/<token>`. En développement, l'email s'affiche dans la console de l'API.

```bash
# Présenter l'organisation (404 si son formulaire public est fermé)
curl "$API/public/organizations/acme/"

# Envoyer une demande (retourne sa référence ; le lien de suivi part par email)
curl -X POST "$API/public/organizations/acme/tickets/" -H "Content-Type: application/json" \
  -d '{"name": "Nadia Martin", "email": "nadia@example.com", "subject": "Colis perdu", "description": "Le suivi ne bouge plus depuis lundi."}'

# Voir sa demande et les réponses publiques
curl "$API/public/tickets/$TOKEN/"

# Répondre
curl -X POST "$API/public/tickets/$TOKEN/comments/" -H "Content-Type: application/json" \
  -d '{"body": "Le numero du colis est 48213."}'

# Rouvrir une demande résolue ou en attente
curl -X PATCH "$API/public/tickets/$TOKEN/status/" -H "Content-Type: application/json" \
  -d '{"status": "OPEN"}'

# Ajouter ses demandes à son compte (même adresse email ; le lien ne marche plus ensuite)
curl -X POST "$API/public/tickets/$TOKEN/claim/" -H "Authorization: Bearer $ACCESS"

# Fermer le formulaire public (admin)
curl -X PATCH "$API/organizations/acme/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"public_form": false}'
```

## Fermer la session

```bash
# Changer son mot de passe (ferme les autres sessions, retourne de nouveaux tokens)
curl -X POST "$API/auth/change-password/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"old_password": "Demo-ticketflow-2026", "new_password": "Un-nouveau-mot-de-passe-42"}'

# Se déconnecter
curl -X POST "$API/auth/logout/" -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d "{\"refresh\": \"$REFRESH\"}"
```
