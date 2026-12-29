from django.contrib import admin

from .models import Membership, Organization


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0
    autocomplete_fields = ('user',)
    readonly_fields = ('joined_at',)


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'plan', 'owner', 'created_at')
    list_filter = ('plan',)
    list_select_related = ('owner',)
    search_fields = ('name', 'slug', 'owner__email')
    prepopulated_fields = {'slug': ('name',)}
    autocomplete_fields = ('owner',)
    readonly_fields = ('created_at', 'updated_at')
    inlines = (MembershipInline,)
