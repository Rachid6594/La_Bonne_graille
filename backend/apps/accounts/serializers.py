import re

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.repositories import UserRepository


def check_password_strength(password: str, user: User, field: str) -> None:
    """Règles de AUTH_PASSWORD_VALIDATORS, avec les erreurs rattachées au champ du mot de passe."""
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({field: list(exc.messages)}) from exc

PSEUDO_PATTERN = re.compile(r'^[\w.-]{3,30}$')


def absolute_media_url(request, field_file) -> str | None:
    if not field_file:
        return None
    url = field_file.url
    return request.build_absolute_uri(url) if request is not None else url


def avatar_url_for(user: User, request) -> str | None:
    return absolute_media_url(request, user.avatar) or user.avatar_url or None


def validate_pseudo_value(value: str, exclude: User | None = None) -> str:
    value = value.strip()
    if not PSEUDO_PATTERN.match(value):
        raise serializers.ValidationError(
            'De 3 à 30 caractères : lettres, chiffres, point, tiret ou tiret bas.'
        )
    if UserRepository().pseudo_taken(value, exclude=exclude):
        raise serializers.ValidationError('Ce pseudo est déjà pris.')
    return value


class PublicUserSerializer(serializers.ModelSerializer):
    """Ce que les autres voient d'un utilisateur (auteur d'un avis)."""

    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'pseudo', 'avatar_url']

    def get_avatar_url(self, user) -> str | None:
        return avatar_url_for(user, self.context.get('request'))


class MeSerializer(serializers.ModelSerializer):
    avatar_url = serializers.SerializerMethodField()
    providers = serializers.SerializerMethodField()
    has_password = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'pseudo', 'email', 'avatar_url', 'role', 'invitation_code',
            'notifications_enabled', 'providers', 'has_password', 'created_at',
        ]
        read_only_fields = ['id', 'email', 'role', 'invitation_code', 'created_at']

    def get_avatar_url(self, user) -> str | None:
        return avatar_url_for(user, self.context.get('request'))

    def get_providers(self, user) -> list[str]:
        return sorted({identity.provider for identity in user.identities.all()})

    def get_has_password(self, user) -> bool:
        return user.has_usable_password()

    def validate_pseudo(self, value):
        return validate_pseudo_value(value, exclude=self.instance)


class RegisterSerializer(serializers.Serializer):
    pseudo = serializers.CharField(max_length=30)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_pseudo(self, value):
        return validate_pseudo_value(value)

    def validate_email(self, value):
        value = value.strip().lower()
        if UserRepository().email_taken(value):
            raise serializers.ValidationError('Un compte existe déjà avec cet email.')
        return value

    def validate(self, attrs):
        check_password_strength(attrs['password'], User(pseudo=attrs['pseudo'], email=attrs['email']), 'password')
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class ProviderLoginSerializer(serializers.Serializer):
    id_token = serializers.CharField(write_only=True)
    pseudo = serializers.CharField(
        required=False, allow_blank=True, max_length=30,
        help_text="Pseudo souhaité à la création du compte (Apple ne transmet pas toujours le nom).",
    )


class AuthResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    user = MeSerializer()
    created = serializers.BooleanField(required=False)


class RefreshTokenSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class AdminAuthResponseSerializer(serializers.Serializer):
    """Connexion au backoffice : le jeton de rafraîchissement part dans un cookie HttpOnly, pas dans la réponse."""

    access = serializers.CharField()
    user = MeSerializer()
    permissions = serializers.ListField(child=serializers.CharField(), help_text='Codes CRUD, ex. place.read')


class AccessTokenSerializer(serializers.Serializer):
    access = serializers.CharField()


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        user = self.context['request'].user
        if not user.has_usable_password():
            raise serializers.ValidationError(
                {'current_password': 'Ce compte se connecte avec Google ou Apple, il n\'a pas de mot de passe.'}
            )
        if not user.check_password(attrs['current_password']):
            raise serializers.ValidationError({'current_password': 'Mot de passe actuel incorrect.'})
        check_password_strength(attrs['new_password'], user, 'new_password')
        return attrs


class ImageUploadSerializer(serializers.Serializer):
    image = serializers.ImageField(help_text='JPEG, PNG ou WebP, 8 Mo maximum.')


class AdminUserSerializer(serializers.ModelSerializer):
    avatar_url = serializers.SerializerMethodField()
    providers = serializers.SerializerMethodField()
    has_password = serializers.SerializerMethodField(help_text='Peut se connecter par email et mot de passe')

    class Meta:
        model = User
        fields = [
            'id', 'pseudo', 'email', 'avatar_url', 'role', 'is_active', 'providers', 'has_password',
            'created_at', 'last_login',
        ]
        read_only_fields = ['id', 'pseudo', 'email', 'created_at', 'last_login']

    def get_avatar_url(self, user) -> str | None:
        return avatar_url_for(user, self.context.get('request'))

    def get_providers(self, user) -> list[str]:
        return sorted({identity.provider for identity in user.identities.all()})

    def get_has_password(self, user) -> bool:
        return user.has_usable_password()


class AdminUserCreateSerializer(serializers.Serializer):
    """Création d'un compte depuis le backoffice (email + mot de passe)."""

    pseudo = serializers.CharField(max_length=30)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    role = serializers.ChoiceField(choices=User.Role.choices, default=User.Role.USER)

    def validate_pseudo(self, value):
        return validate_pseudo_value(value)

    def validate_email(self, value):
        value = value.strip().lower()
        if UserRepository().email_taken(value):
            raise serializers.ValidationError('Un compte existe déjà avec cet email.')
        return value

    def validate(self, attrs):
        check_password_strength(
            attrs['password'],
            User(pseudo=attrs['pseudo'], email=attrs['email']),
            'password',
        )
        return attrs


class AdminRoleSerializer(serializers.Serializer):
    code = serializers.CharField()
    label = serializers.CharField()
    permissions = serializers.ListField(child=serializers.CharField())
    is_system = serializers.BooleanField()


class AdminRoleMatrixSerializer(serializers.Serializer):
    resources = serializers.ListField(child=serializers.DictField())
    actions = serializers.ListField(child=serializers.DictField())
    roles = AdminRoleSerializer(many=True)


class AdminRolePermissionsWriteSerializer(serializers.Serializer):
    permissions = serializers.ListField(
        child=serializers.CharField(max_length=40),
        allow_empty=True,
        help_text='Liste complète des codes à garder, ex. place.read',
    )


class FriendLatestReviewSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    place_id = serializers.UUIDField(source='place.id')
    place_name = serializers.CharField(source='place.name')
    rating = serializers.IntegerField()
    created_at = serializers.DateTimeField()


class FriendSerializer(serializers.Serializer):
    user = PublicUserSerializer()
    dernier_avis = FriendLatestReviewSerializer(allow_null=True)


class FriendRequestSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    from_user = PublicUserSerializer()
    status = serializers.CharField()
    created_at = serializers.DateTimeField()


class FriendRequestCreateSerializer(serializers.Serializer):
    invitation_code = serializers.CharField(max_length=12)


class FriendRequestRespondSerializer(serializers.Serializer):
    accepted = serializers.BooleanField()


class MessagePlaceSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    district = serializers.CharField()
    city = serializers.CharField()


class DirectMessageSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    sender = PublicUserSerializer()
    recipient = PublicUserSerializer()
    text = serializers.SerializerMethodField()
    place = MessagePlaceSerializer(allow_null=True)
    is_mine = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()
    read_at = serializers.DateTimeField(allow_null=True)

    def get_text(self, msg) -> str:
        from apps.accounts.message_crypto import decrypt_message_text

        return decrypt_message_text(msg.text)

    def get_is_mine(self, msg) -> bool:
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        return bool(user and user.is_authenticated and msg.sender_id == user.pk)


class DirectMessageCreateSerializer(serializers.Serializer):
    text = serializers.CharField(required=False, allow_blank=True, max_length=1000)
    place = serializers.UUIDField(required=False)


class ConversationSerializer(serializers.Serializer):
    user = PublicUserSerializer()
    last_message = DirectMessageSerializer(allow_null=True)
    unread_count = serializers.IntegerField()

