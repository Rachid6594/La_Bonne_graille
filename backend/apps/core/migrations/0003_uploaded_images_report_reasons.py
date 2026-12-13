"""
Photos et image de catégorie deviennent des fichiers envoyés (plus des URL),
le motif d'un signalement devient une liste fixe, un seul signalement ouvert
par personne et par cible.
"""

import apps.core.models
from django.conf import settings
from django.db import migrations, models

KNOWN_REASONS = {'CLOSED', 'WRONG_INFO', 'INAPPROPRIATE', 'SPAM', 'OTHER'}


def prepare_data(apps, schema_editor):
    # Les photos enregistrées comme simples URL n'existaient qu'en développement.
    apps.get_model('core', 'PlacePhoto').objects.all().delete()
    apps.get_model('core', 'ReviewPhoto').objects.all().delete()

    Category = apps.get_model('core', 'Category')
    for category in Category.objects.all():
        if len(category.sticker) > 16:
            category.sticker = '🍽️'
            category.save(update_fields=['sticker'])

    Report = apps.get_model('core', 'Report')
    for report in Report.objects.exclude(reason__in=KNOWN_REASONS):
        report.details = f'{report.reason}\n{report.details}'.strip()
        report.reason = 'OTHER'
        report.save(update_fields=['reason', 'details'])

    # Doublons ouverts (même personne, même cible) : on garde le plus ancien.
    seen = set()
    for report in Report.objects.filter(status='OPEN').order_by('created_at'):
        key = (report.reporter_id, report.review_id) if report.review_id else (report.reporter_id, 'place', report.place_id)
        if key in seen:
            report.status = 'REJECTED'
            report.save(update_fields=['status'])
        seen.add(key)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0002_place_slug'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(prepare_data, migrations.RunPython.noop),
        migrations.RemoveField(model_name='category', name='image_url'),
        migrations.RemoveField(model_name='placephoto', name='url'),
        migrations.RemoveField(model_name='reviewphoto', name='url'),
        migrations.AddField(
            model_name='category',
            name='image',
            field=models.ImageField(
                blank=True,
                upload_to=apps.core.models.category_image_upload_to,
                verbose_name="image de l'accueil",
            ),
        ),
        migrations.AddField(
            model_name='placephoto',
            name='image',
            field=models.ImageField(default='', upload_to=apps.core.models.place_photo_upload_to),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='reviewphoto',
            name='image',
            field=models.ImageField(default='', upload_to=apps.core.models.review_photo_upload_to),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name='category',
            name='sticker',
            field=models.CharField(help_text='Emoji affiché sur la carte, par exemple 🍗.', max_length=16),
        ),
        migrations.AlterField(
            model_name='report',
            name='reason',
            field=models.CharField(
                choices=[
                    ('CLOSED', 'Lieu fermé'),
                    ('WRONG_INFO', 'Informations fausses'),
                    ('INAPPROPRIATE', 'Contenu inapproprié'),
                    ('SPAM', 'Spam ou publicité'),
                    ('OTHER', 'Autre'),
                ],
                max_length=20,
                verbose_name='motif',
            ),
        ),
        migrations.AddConstraint(
            model_name='report',
            constraint=models.UniqueConstraint(
                condition=models.Q(('review__isnull', True), ('status', 'OPEN')),
                fields=('reporter', 'place'),
                name='one_open_report_per_place',
            ),
        ),
        migrations.AddConstraint(
            model_name='report',
            constraint=models.UniqueConstraint(
                condition=models.Q(('review__isnull', False), ('status', 'OPEN')),
                fields=('reporter', 'review'),
                name='one_open_report_per_review',
            ),
        ),
    ]
