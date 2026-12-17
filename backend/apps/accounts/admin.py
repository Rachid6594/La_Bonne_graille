from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm

from apps.accounts.models import (
    AuthIdentity, DirectMessage, FriendRequest, Friendship, Permission, Role, User,
)
from apps.core.forms import ProcessedImageForm


class UserCreationAdminForm(AdminUserCreationForm):
    class Meta:
        model = User
        fields = ('pseudo', 'email')


class UserChangeAdminForm(ProcessedImageForm, UserChangeForm):
    image_field = 'avatar'
    image_max_side = 512

    class Meta:
        model = User
        fields = '__all__'


class AuthIdentityInline(admin.TabularInline):
    model = AuthIdentity
    extra = 0


@admin.register(FriendRequest)
class FriendRequestAdmin(admin.ModelAdmin):
    list_display = ('from_user', 'to_user', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('from_user__pseudo', 'to_user__pseudo')
    raw_id_fields = ('from_user', 'to_user')


@admin.register(Friendship)
class FriendshipAdmin(admin.ModelAdmin):
    list_display = ('user_low', 'user_high', 'created_at')
    search_fields = ('user_low__pseudo', 'user_high__pseudo')


@admin.register(DirectMessage)
class DirectMessageAdmin(admin.ModelAdmin):
    list_display = ('sender', 'recipient', 'texte_lisible', 'place', 'created_at', 'read_at')
    search_fields = ('sender__pseudo', 'recipient__pseudo')
    raw_id_fields = ('sender', 'recipient', 'place')
    list_filter = ('created_at',)
    readonly_fields = ('texte_lisible',)

    @admin.display(description='texte')
    def texte_lisible(self, obj):
        from apps.accounts.message_crypto import decrypt_message_text

        return decrypt_message_text(obj.text)


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ('code', 'resource', 'action', 'label')
    list_filter = ('resource', 'action')
    search_fields = ('code', 'label')
    ordering = ('resource', 'action')


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ('code', 'label', 'is_system', 'created_at')
    list_filter = ('is_system',)
    search_fields = ('code', 'label')
    filter_horizontal = ('permissions',)
    readonly_fields = ('created_at',)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = UserChangeAdminForm
    add_form = UserCreationAdminForm
    inlines = [AuthIdentityInline]

    list_display = ('pseudo', 'email', 'role', 'invitation_code', 'is_active', 'created_at')
    list_filter = ('role', 'is_active')
    search_fields = ('pseudo', 'email', 'invitation_code')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'last_login', 'invitation_code')

    fieldsets = (
        (None, {'fields': ('pseudo', 'email', 'password')}),
        ('Profil', {'fields': ('avatar', 'avatar_url', 'invitation_code', 'notifications_enabled')}),
        ('Droits', {'fields': ('role', 'is_active', 'is_superuser', 'groups', 'user_permissions')}),
        ('Dates', {'fields': ('last_login', 'created_at')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('pseudo', 'email', 'role', 'usable_password', 'password1', 'password2'),
        }),
    )
