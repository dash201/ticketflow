from rest_framework import serializers

from apps.accounts.serializers import UserSerializer

from .models import Ticket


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


class ChangeStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Ticket.Status)


class AssignSerializer(serializers.Serializer):
    agent_id = serializers.UUIDField(allow_null=True)
