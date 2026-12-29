from itertools import product
from unittest import TestCase

from apps.organizations.models import Membership
from apps.tickets.models import Ticket
from apps.tickets.state_machine import InvalidTransition, TransitionForbidden, validate

S, Role = Ticket.Status, Membership.Role
STAFF = {Role.AGENT, Role.ADMIN}

# Copie du tableau §6.2 du cahier des charges. CLIENT désigne l'auteur du ticket.
ALLOWED = {
    (S.NEW, S.OPEN): STAFF,
    (S.OPEN, S.PENDING): STAFF,
    (S.PENDING, S.OPEN): STAFF | {Role.CLIENT},
    (S.OPEN, S.RESOLVED): STAFF,
    (S.PENDING, S.RESOLVED): STAFF,
    (S.RESOLVED, S.CLOSED): STAFF,
    (S.RESOLVED, S.OPEN): {Role.CLIENT},
    (S.CLOSED, S.OPEN): {Role.ADMIN},
}


class StateMachineTests(TestCase):
    def test_every_transition_for_every_role(self):
        for source, target, role in product(S, S, Role):
            with self.subTest(source=source, target=target, role=role):
                is_author = role == Role.CLIENT
                if (source, target) not in ALLOWED:
                    with self.assertRaises(InvalidTransition):
                        validate(source, target, role=role, is_author=is_author)
                elif role not in ALLOWED[source, target]:
                    with self.assertRaises(TransitionForbidden):
                        validate(source, target, role=role, is_author=is_author)
                else:
                    validate(source, target, role=role, is_author=is_author)

    def test_author_can_reopen_a_resolved_ticket_whatever_their_role(self):
        validate(S.RESOLVED, S.OPEN, role=Role.AGENT, is_author=True)
