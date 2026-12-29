import django_filters as filters

from .models import Ticket


class TicketFilter(filters.FilterSet):
    status = filters.MultipleChoiceFilter(choices=Ticket.Status)
    priority = filters.MultipleChoiceFilter(choices=Ticket.Priority)
    assigned_to = filters.UUIDFilter(field_name='assigned_to_id')
    unassigned = filters.BooleanFilter(field_name='assigned_to', lookup_expr='isnull')
    created_after = filters.DateFilter(field_name='created_at', lookup_expr='date__gte')
    created_before = filters.DateFilter(field_name='created_at', lookup_expr='date__lte')
    ordering = filters.OrderingFilter(
        fields=(
            ('created_at', 'created_at'),
            ('updated_at', 'updated_at'),
            ('priority_rank', 'priority'),
        )
    )

    class Meta:
        model = Ticket
        fields = ()
