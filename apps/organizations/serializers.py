from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.serializers import UserSerializer

from .models import Invitation, Membership, Organization


class OrganizationSerializer(serializers.ModelSerializer):
    # Rôle de l'utilisateur connecté, fourni par Organization.objects.for_user().
    role = serializers.CharField(read_only=True)

    class Meta:
        model = Organization
        fields = ('id', 'name', 'slug', 'auto_assign', 'role', 'created_at', 'updated_at')
        read_only_fields = ('slug',)  # le slug est dans les URL : le changer casserait les liens


class CreateOrganizationSerializer(serializers.ModelSerializer):
    # Déclaré ici car l'unicité doit être vérifiée après la mise en minuscules.
    slug = serializers.SlugField(max_length=100, required=False)

    class Meta:
        model = Organization
        fields = ('name', 'slug', 'auto_assign')

    def validate_slug(self, value):
        slug = value.lower()
        if Organization.objects.filter(slug=slug).exists():
            raise serializers.ValidationError('Ce slug est déjà pris.')
        return slug


class MembershipSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = Membership
        fields = ('id', 'user', 'role', 'joined_at')


class InvitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invitation
        fields = ('id', 'email', 'role', 'created_at', 'expires_at')


class InviteSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    role = serializers.ChoiceField(choices=Invitation.Role)

    def validate_email(self, value):
        return User.objects.normalize_email(value)


class AcceptInvitationSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=100)
