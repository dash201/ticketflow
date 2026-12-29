from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.serializers import UserSerializer

from . import services
from .models import Comment, Ticket, TicketHistory


class TicketSerializer(serializers.ModelSerializer):
    created_by = UserSerializer(read_only=True)
    assigned_to = UserSerializer(read_only=True, allow_null=True)
    reference = serializers.CharField(read_only=True)

    class Meta:
        model = Ticket
        fields = (
            'id', 'number', 'reference', 'subject', 'description', 'status', 'priority',
            'created_by', 'assigned_to', 'created_at', 'updated_at', 'resolved_at',
        )
        # Le statut et l'assignation ont leurs propres endpoints.
        read_only_fields = ('number', 'status', 'resolved_at')


class CommentSerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ('id', 'author', 'body', 'is_internal', 'created_at', 'updated_at')


class UpdateCommentSerializer(CommentSerializer):
    class Meta(CommentSerializer.Meta):
        read_only_fields = ('is_internal',)


class HistorySerializer(serializers.ModelSerializer):
    author = UserSerializer(source='changed_by', read_only=True, allow_null=True)

    class Meta:
        model = TicketHistory
        fields = ('id', 'author', 'old_value', 'new_value', 'created_at')


class TimelineEntrySerializer(serializers.Serializer):
    """Une entrée de l'historique : un commentaire, ou un changement avec ses valeurs."""

    type = serializers.ChoiceField(choices=('comment', *TicketHistory.Field.values))
    id = serializers.UUIDField()
    author = UserSerializer(allow_null=True)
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


class ActiveAgentSerializer(serializers.Serializer):
    user = UserSerializer()
    resolved_tickets = serializers.IntegerField()


class DashboardSerializer(serializers.Serializer):
    open_tickets = serializers.IntegerField()
    tickets_by_status = serializers.DictField(child=serializers.IntegerField())
    open_tickets_by_priority = serializers.DictField(child=serializers.IntegerField())
    average_resolution_hours = serializers.FloatField(allow_null=True)
    most_active_agents = ActiveAgentSerializer(many=True)
