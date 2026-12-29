"""Vues ouvertes sans compte : formulaire public et suivi d'un ticket par lien secret."""

from django.http import Http404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.organizations.models import Organization

from . import guests, services
from .models import Ticket
from .serializers import (
    ChangeStatusSerializer,
    ClaimedTicketSerializer,
    GuestCommentSerializer,
    GuestRequestSerializer,
    GuestTicketSerializer,
    PublicOrganizationSerializer,
    TicketReferenceSerializer,
)


class PublicView(generics.GenericAPIView):
    # Une session expirée ne doit pas bloquer une page qui n'en a pas besoin.
    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = 'public'


class PublicOrganizationMixin:
    """Une organisation dont le formulaire est fermé répond comme si elle n'existait pas."""

    queryset = Organization.objects.filter(public_form=True)
    lookup_field = 'slug'


class PublicOrganizationView(PublicOrganizationMixin, PublicView):
    """Présente l'organisation à qui le formulaire public écrit."""

    serializer_class = PublicOrganizationSerializer

    def get(self, request, *args, **kwargs):
        return Response(self.get_serializer(self.get_object()).data)


class PublicTicketCreateView(PublicOrganizationMixin, PublicView):
    """Crée un ticket sans compte. Le lien de suivi est envoyé par email, jamais dans la réponse."""

    throttle_scope = 'public_ticket'
    serializer_class = GuestRequestSerializer

    @extend_schema(responses={201: TicketReferenceSerializer})
    def post(self, request, *args, **kwargs):
        organization = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = services.create_guest_ticket(organization=organization, **serializer.validated_data)
        return Response(TicketReferenceSerializer(ticket).data, status=status.HTTP_201_CREATED)


class GuestTicketMixin:
    """Trouve le ticket désigné par le lien secret."""

    queryset = Ticket.objects.none()  # pour la documentation OpenAPI

    def get_ticket(self) -> Ticket:
        ticket = guests.get_ticket(self.kwargs['token'])
        if ticket is None:
            raise Http404
        return ticket


class GuestTicketView(GuestTicketMixin, PublicView):
    """Affiche le ticket à la personne qui l'a envoyé."""

    throttle_scope = 'public_follow'
    serializer_class = GuestTicketSerializer

    def get(self, request, *args, **kwargs):
        return Response(self.get_serializer(self.get_ticket()).data)


class GuestCommentView(GuestTicketMixin, PublicView):
    """Ajoute une réponse au ticket."""

    serializer_class = GuestCommentSerializer

    @extend_schema(responses={201: GuestTicketSerializer})
    def post(self, request, *args, **kwargs):
        ticket = self.get_ticket()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.add_comment(ticket=ticket, author=None, body=serializer.validated_data['body'])
        return Response(GuestTicketSerializer(self.get_ticket()).data, status=status.HTTP_201_CREATED)


class GuestStatusView(GuestTicketMixin, PublicView):
    """Rouvre le ticket. Le workflow refuse les autres changements."""

    serializer_class = ChangeStatusSerializer

    @extend_schema(responses=GuestTicketSerializer)
    def patch(self, request, *args, **kwargs):
        ticket = self.get_ticket()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.change_status(
            ticket=ticket,
            new_status=serializer.validated_data['status'],
            changed_by=None,
            by_guest=True,
        )
        return Response(GuestTicketSerializer(self.get_ticket()).data)


class ClaimTicketView(GuestTicketMixin, generics.GenericAPIView):
    """Rattache au compte connecté toutes les demandes envoyées avec son email."""

    @extend_schema(request=None, responses=ClaimedTicketSerializer)
    def post(self, request, *args, **kwargs):
        ticket = self.get_ticket()
        guests.claim_tickets(ticket=ticket, user=request.user)
        return Response(ClaimedTicketSerializer(ticket).data)
