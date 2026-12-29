from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.serializers import UserSerializer
from apps.organizations.models import Membership, Organization

from . import services
from .models import Comment, Ticket, TicketHistory

GUEST_TEXT_MAX_LENGTH = 10_000


class TicketSerializer(serializers.ModelSerializer):
    # Vide pour un ticket ouvert sans compte : guest_name et guest_email le remplacent.
    created_by = UserSerializer(read_only=True, allow_null=True)
    assigned_to = UserSerializer(read_only=True, allow_null=True)
    reference = serializers.CharField(read_only=True)

    class Meta:
        model = Ticket
        fields = (
            'id', 'number', 'reference', 'subject', 'description', 'status', 'priority',
            'created_by', 'guest_name', 'guest_email', 'assigned_to', 'created_at', 'updated_at',
            'resolved_at',
        )
        # Le statut et l'assignation ont leurs propres endpoints.
        read_only_fields = ('number', 'status', 'guest_name', 'guest_email', 'resolved_at')


class CommentSerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True, allow_null=True)
    by_guest = serializers.BooleanField(read_only=True)

    class Meta:
        model = Comment
        fields = ('id', 'author', 'by_guest', 'body', 'is_internal', 'created_at', 'updated_at')


class UpdateCommentSerializer(CommentSerializer):
    class Meta(CommentSerializer.Meta):
        read_only_fields = ('is_internal',)


class HistorySerializer(serializers.ModelSerializer):
    author = UserSerializer(source='changed_by', read_only=True, allow_null=True)

    class Meta:
        model = TicketHistory
        fields = ('id', 'author', 'by_guest', 'old_value', 'new_value', 'created_at')


class TimelineEntrySerializer(serializers.Serializer):
    """Une entrée de l'historique : un commentaire, ou un changement avec ses valeurs."""

    type = serializers.ChoiceField(choices=('comment', *TicketHistory.Field.values))
    id = serializers.UUIDField()
    author = UserSerializer(allow_null=True)
    by_guest = serializers.BooleanField()
    created_at = serializers.DateTimeField()
    body = serializers.CharField(required=False)
    is_internal = serializers.BooleanField(required=False)
    updated_at = serializers.DateTimeField(required=False)
    old_value = serializers.CharField(required=False, allow_null=True)
    new_value = serializers.CharField(required=False, allow_null=True)

    def to_representation(self, instance):
        if isinstance(instance, Comment):
            return {'type': 'comment', **CommentSerializer(instance).data}
        return {'type': instance.field, **HistorySerializer(instance).data}


class TicketDetailSerializer(TicketSerializer):
    timeline = serializers.SerializerMethodField()

    class Meta(TicketSerializer.Meta):
        fields = (*TicketSerializer.Meta.fields, 'timeline')

    @extend_schema_field(TimelineEntrySerializer(many=True))
    def get_timeline(self, ticket):
        role = self.context['view'].organization.role
        entries = services.get_timeline(ticket=ticket, role=role)
        return TimelineEntrySerializer(entries, many=True).data


class ChangeStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Ticket.Status)


class AssignSerializer(serializers.Serializer):
    agent_id = serializers.UUIDField(allow_null=True)


class PublicOrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ('name', 'logo_url')


class GuestRequestSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    subject = serializers.CharField(max_length=255)
    description = serializers.CharField(max_length=GUEST_TEXT_MAX_LENGTH)

    def validate_email(self, value):
        return User.objects.normalize_email(value)


class TicketReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ('reference',)
        read_only_fields = fields


class GuestCommentSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=GUEST_TEXT_MAX_LENGTH)


class GuestTimelineEntrySerializer(serializers.Serializer):
    """Une entrée vue par un client sans compte : des noms, jamais les adresses de l'équipe."""

    type = serializers.ChoiceField(choices=('comment', TicketHistory.Field.STATUS.value))
    id = serializers.UUIDField()
    author = serializers.CharField(allow_null=True)
    by_guest = serializers.BooleanField()
    created_at = serializers.DateTimeField()
    body = serializers.CharField(required=False)
    old_value = serializers.CharField(required=False, allow_null=True)
    new_value = serializers.CharField(required=False, allow_null=True)

    def to_representation(self, instance):
        entry = {'id': instance.pk, 'by_guest': instance.by_guest, 'created_at': instance.created_at}
        if isinstance(instance, Comment):
            entry |= {'type': 'comment', 'author': instance.author, 'body': instance.body}
        else:
            entry |= {
                'type': instance.field,
                'author': instance.changed_by,
                'old_value': instance.old_value,
                'new_value': instance.new_value,
            }
        if instance.by_guest:
            entry['author'] = instance.ticket.guest_name
        elif entry['author']:
            entry['author'] = entry['author'].get_full_name() or 'Le support'
        return entry


class GuestTicketSerializer(serializers.ModelSerializer):
    organization = serializers.CharField(source='organization.name')
    timeline = serializers.SerializerMethodField()

    class Meta:
        model = Ticket
        fields = (
            'organization', 'reference', 'subject', 'description', 'status', 'guest_name',
            'created_at', 'timeline',
        )
        read_only_fields = fields

    @extend_schema_field(GuestTimelineEntrySerializer(many=True))
    def get_timeline(self, ticket):
        visible = ('comment', TicketHistory.Field.STATUS)
        entries = services.get_timeline(ticket=ticket, role=Membership.Role.CLIENT)
        return GuestTimelineEntrySerializer(
            [entry for entry in entries if getattr(entry, 'field', 'comment') in visible], many=True
        ).data


class ClaimedTicketSerializer(serializers.ModelSerializer):
    organization = serializers.CharField(source='organization.slug')

    class Meta:
        model = Ticket
        fields = ('organization', 'number')
        read_only_fields = fields


class ActiveAgentSerializer(serializers.Serializer):
    user = UserSerializer()
    resolved_tickets = serializers.IntegerField()


class DashboardSerializer(serializers.Serializer):
    open_tickets = serializers.IntegerField()
    tickets_by_status = serializers.DictField(child=serializers.IntegerField())
    open_tickets_by_priority = serializers.DictField(child=serializers.IntegerField())
    average_resolution_hours = serializers.FloatField(allow_null=True)
    most_active_agents = ActiveAgentSerializer(many=True)
