import apps.core.models
import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0008_offer_bon_plan_image'),
    ]

    operations = [
        migrations.CreateModel(
            name='MapSettings',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                (
                    'user_location_icon',
                    models.FileField(
                        blank=True,
                        help_text="Pastille « moi » sur la carte (SVG ou PNG). Sinon l'icône par défaut.",
                        upload_to=apps.core.models.user_location_icon_upload_to,
                        validators=[django.core.validators.FileExtensionValidator(['svg', 'png'])],
                        verbose_name='icône position utilisateur',
                    ),
                ),
            ],
            options={
                'verbose_name': 'réglages carte',
                'verbose_name_plural': 'réglages carte',
            },
        ),
    ]
