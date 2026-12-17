import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q

def fill_invitation_codes(apps, schema_editor):
    from apps.accounts.models import generate_invitation_code

    User = apps.get_model('accounts', 'User')
    used = set(User.objects.exclude(invitation_code='').values_list('invitation_code', flat=True))
    for user in User.objects.all():
        if user.invitation_code:
            continue
        code = generate_invitation_code()
        while code in used:
            code = generate_invitation_code()
        used.add(code)
        user.invitation_code = code
        user.save(update_fields=['invitation_code'])


def noop_reverse(apps, schema_editor):
    pass


def sync_friend_rbac(apps, schema_editor):
    from apps.accounts.rbac import sync_rbac_catalog

    sync_rbac_catalog(reset_assignments=False)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0005_rbac_permissions_roles'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='invitation_code',
            field=models.CharField(blank=True, default='', max_length=12, verbose_name="code d'invitation"),
        ),
        migrations.RunPython(fill_invitation_codes, noop_reverse),
        migrations.AlterField(
            model_name='user',
            name='invitation_code',
            field=models.CharField(max_length=12, unique=True, verbose_name="code d'invitation"),
        ),
        migrations.CreateModel(
            name='FriendRequest',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                (
                    'status',
                    models.CharField(
                        choices=[
                            ('PENDING', 'En attente'),
                            ('ACCEPTED', 'Acceptée'),
                            ('REJECTED', 'Refusée'),
                        ],
                        db_index=True,
                        default='PENDING',
                        max_length=10,
                        verbose_name='statut',
                    ),
                ),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='créé le')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='modifié le')),
                (
                    'from_user',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='friend_requests_sent',
                        to=settings.AUTH_USER_MODEL,
                        verbose_name='de',
                    ),
                ),
                (
                    'to_user',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='friend_requests_received',
                        to=settings.AUTH_USER_MODEL,
                        verbose_name='à',
                    ),
                ),
            ],
            options={
                'verbose_name': 'demande de pote',
                'verbose_name_plural': 'demandes de potes',
                'ordering': ['-created_at'],
            },
        ),
        migrations.CreateModel(
            name='Friendship',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='créé le')),
                (
                    'user_high',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='friendships_as_high',
                        to=settings.AUTH_USER_MODEL,
                        verbose_name='utilisateur B',
                    ),
                ),
                (
                    'user_low',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='friendships_as_low',
                        to=settings.AUTH_USER_MODEL,
                        verbose_name='utilisateur A',
                    ),
                ),
            ],
            options={
                'verbose_name': 'pote',
                'verbose_name_plural': 'potes',
                'ordering': ['-created_at'],
            },
        ),
        migrations.AddConstraint(
            model_name='friendrequest',
            constraint=models.CheckConstraint(
                condition=~Q(from_user=models.F('to_user')),
                name='friend_request_not_self',
            ),
        ),
        migrations.AddConstraint(
            model_name='friendrequest',
            constraint=models.UniqueConstraint(
                condition=Q(status='PENDING'),
                fields=('from_user', 'to_user'),
                name='unique_pending_friend_request',
            ),
        ),
        migrations.AddConstraint(
            model_name='friendship',
            constraint=models.CheckConstraint(
                condition=Q(user_low__lt=models.F('user_high')),
                name='friendship_ordered_pair',
            ),
        ),
        migrations.AddConstraint(
            model_name='friendship',
            constraint=models.UniqueConstraint(
                fields=('user_low', 'user_high'),
                name='unique_friendship',
            ),
        ),
        migrations.RunPython(sync_friend_rbac, noop_reverse),
    ]
