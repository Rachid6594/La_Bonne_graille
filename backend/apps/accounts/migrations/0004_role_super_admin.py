from django.db import migrations, models


def forwards_admin_to_super_admin(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    User.objects.filter(role='ADMIN').update(role='SUPER_ADMIN')


def backwards_super_admin_to_admin(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    User.objects.filter(role='SUPER_ADMIN').update(role='ADMIN')


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0003_case_insensitive_unique'),
    ]

    operations = [
        migrations.AlterField(
            model_name='user',
            name='role',
            field=models.CharField(
                choices=[('USER', 'Utilisateur'), ('SUPER_ADMIN', 'Super Admin')],
                default='USER',
                max_length=20,
                verbose_name='rôle',
            ),
        ),
        migrations.RunPython(forwards_admin_to_super_admin, backwards_super_admin_to_admin),
    ]
