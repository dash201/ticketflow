from django.contrib import admin

from .models import Comment, Ticket, TicketHistory


class ReadOnlyInline(admin.TabularInline):
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class CommentInline(ReadOnlyInline):
    model = Comment
    fields = ('author', 'body', 'is_internal', 'created_at')


class TicketHistoryInline(ReadOnlyInline):
    model = TicketHistory
    fields = ('created_at', 'changed_by', 'by_guest', 'field', 'old_value', 'new_value')


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    """Consultation seule : un changement fait ici échapperait à l'historique et au workflow."""

    list_display = ('reference', 'organization', 'subject', 'status', 'priority', 'assigned_to')
    list_select_related = ('organization', 'assigned_to')
    list_filter = ('status', 'priority')
    search_fields = ('subject', 'organization__name', 'created_by__email', 'guest_email')
    inlines = (CommentInline, TicketHistoryInline)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
