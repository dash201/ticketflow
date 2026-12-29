from django.db.models import Case, IntegerField, Value, When
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import filters, generics, mixins, permissions
from rest_framework.response import Response

from apps.organizations.permissions import IsOrgAdmin, IsOrgStaff
from apps.organizations.views import OrganizationScopedMixin

from . import reports, services
from .filters import TicketFilter
from .models import Comment, Ticket
from .permissions import CanEditTicket
from .serializers import (
    AssignSerializer,
    ChangeStatusSerializer,
    CommentSerializer,
    DashboardSerializer,
    TicketDetailSerializer,
    TicketSerializer,
    TimelineEntrySerializer,
    UpdateCommentSerializer,
)


class TicketScopedMixin(OrganizationScopedMixin):
    """Limite la vue aux tickets de l'organisation que l'utilisateur a le droit de voir."""

    queryset = Ticket.objects.none()  # pour la documentation OpenAPI
    lookup_field = 'number'

    def get_queryset(self):
        return (
            Ticket.objects.filter(organization=self.organization)
            .visible_to(self.request.user, self.organization.role)
            .select_related('organization', 'created_by', 'assigned_to')
        )


class TicketListView(TicketScopedMixin, generics.ListAPIView):
    """Liste les tickets visibles, avec filtres, recherche et tri."""

    serializer_class = TicketSerializer
    filter_backends = (DjangoFilterBackend, filters.SearchFilter)
    filterset_class = TicketFilter
    search_fields = ('subject', 'description')

    def get_queryset(self):
        # Triée comme du texte, la priorité donnerait HIGH, LOW, MEDIUM, URGENT.
        rank = Case(
            *(When(priority=value, then=Value(i)) for i, value in enumerate(Ticket.Priority.values)),
            output_field=IntegerField(),
        )
        return super().get_queryset().annotate(priority_rank=rank).order_by('-created_at', '-number')


class TicketListCreateView(TicketListView, generics.ListCreateAPIView):
    """Liste les tickets visibles, ou en crée un."""

    def perform_create(self, serializer):
        serializer.instance = services.create_ticket(
            organization=self.organization, created_by=self.request.user, **serializer.validated_data
        )


class TicketExportView(TicketListView):
    """Exporte au format CSV les tickets de la liste, avec les mêmes filtres."""

    permission_classes = (permissions.IsAuthenticated, IsOrgStaff)
    pagination_class = None

    @extend_schema(responses={(200, 'text/csv'): OpenApiTypes.BINARY})
    def get(self, request, *args, **kwargs):
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = f'attachment; filename="tickets-{self.organization.slug}.csv"'
        reports.write_csv(self.organization, self.filter_queryset(self.get_queryset()), response)
        return response


class DashboardView(OrganizationScopedMixin, generics.GenericAPIView):
    """Statistiques de l'organisation."""

    permission_classes = (permissions.IsAuthenticated, IsOrgAdmin)
    serializer_class = DashboardSerializer

    def get(self, request, *args, **kwargs):
        return Response(self.get_serializer(reports.get_dashboard(self.organization)).data)


class TicketDetailView(TicketScopedMixin, generics.RetrieveUpdateDestroyAPIView):
    """Affiche, modifie ou supprime un ticket."""

    http_method_names = ('get', 'patch', 'delete', 'head', 'options')

    def get_serializer_class(self):
        return TicketDetailSerializer if self.request.method == 'GET' else TicketSerializer

    def get_permissions(self):
        extra = {'PATCH': [CanEditTicket()], 'DELETE': [IsOrgAdmin()]}
        return [permissions.IsAuthenticated(), *extra.get(self.request.method, [])]

    def perform_update(self, serializer):
        serializer.instance = services.update_ticket(
            ticket=serializer.instance, changed_by=self.request.user, **serializer.validated_data
        )

    def perform_destroy(self, instance):
        services.delete_ticket(ticket=instance)


class TicketStatusView(TicketScopedMixin, generics.GenericAPIView):
    """Change le statut. Le workflow décide de qui peut faire quelle transition."""

    serializer_class = ChangeStatusSerializer

    @extend_schema(responses=TicketSerializer)
    def patch(self, request, *args, **kwargs):
        ticket = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = services.change_status(
            ticket=ticket, new_status=serializer.validated_data['status'], changed_by=request.user
        )
        return Response(TicketSerializer(ticket).data)


class TicketAssignView(TicketScopedMixin, generics.GenericAPIView):
    """Assigne le ticket à un agent ou admin, ou le désassigne avec `agent_id: null`."""

    permission_classes = (permissions.IsAuthenticated, IsOrgStaff)
    serializer_class = AssignSerializer

    @extend_schema(responses=TicketSerializer)
    def patch(self, request, *args, **kwargs):
        ticket = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = services.assign_ticket(
            ticket=ticket, agent_id=serializer.validated_data['agent_id'], changed_by=request.user
        )
        return Response(TicketSerializer(ticket).data)


class TicketTimelineView(TicketScopedMixin, generics.GenericAPIView):
    """Retourne les commentaires et les changements du ticket, du plus ancien au plus récent."""

    serializer_class = TimelineEntrySerializer

    @extend_schema(responses=TimelineEntrySerializer(many=True))
    def get(self, request, *args, **kwargs):
        entries = services.get_timeline(ticket=self.get_object(), role=self.organization.role)
        return Response(self.get_serializer(entries, many=True).data)


class CommentScopedMixin(OrganizationScopedMixin):
    """Charge dans `self.ticket` un ticket visible, et limite la vue à ses commentaires visibles."""

    queryset = Comment.objects.none()

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.ticket = get_object_or_404(
            self.organization.tickets.visible_to(request.user, self.organization.role),
            number=kwargs['number'],
        )

    def get_queryset(self):
        return (
            Comment.objects.filter(ticket=self.ticket)
            .visible_to(self.organization.role)
            .select_related('author', 'ticket__organization')
            .order_by('created_at', 'pk')
        )


class CommentListCreateView(CommentScopedMixin, generics.ListCreateAPIView):
    """Liste les commentaires du ticket, ou en ajoute un."""

    serializer_class = CommentSerializer
    filter_backends = ()

    def perform_create(self, serializer):
        serializer.instance = services.add_comment(
            ticket=self.ticket, author=self.request.user, **serializer.validated_data
        )


class CommentDetailView(CommentScopedMixin, mixins.UpdateModelMixin, generics.DestroyAPIView):
    """Modifie ou supprime un commentaire."""

    serializer_class = UpdateCommentSerializer

    def patch(self, request, *args, **kwargs):
        return self.partial_update(request, *args, **kwargs)

    def perform_update(self, serializer):
        services.update_comment(
            comment=serializer.instance,
            body=serializer.validated_data.get('body', serializer.instance.body),
            changed_by=self.request.user,
        )

    def perform_destroy(self, instance):
        services.delete_comment(comment=instance, deleted_by=self.request.user)
