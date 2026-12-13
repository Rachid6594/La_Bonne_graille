import django.core.validators
from django.db import migrations, models

import apps.core.models

# Correspondance des anciens emojis, puis du nom de la catégorie, vers les icônes SVG.
EMOJI_TO_ICON = {
    '🍗': 'poulet', '🍖': 'poulet', '🍚': 'riz', '🍛': 'riz', '🥣': 'to', '🍲': 'poisson', '🐟': 'poisson',
    '🍢': 'brochette', '🍻': 'boisson', '🍺': 'boisson', '☕': 'cafe', '🧃': 'jus', '🥤': 'jus',
    '🥖': 'pain', '🍞': 'pain', '🥭': 'fruits', '🍊': 'fruits', '🍩': 'beignet', '🥐': 'beignet',
}
WORD_TO_ICON = [
    ('poulet', 'poulet'), ('riz', 'riz'), ('garba', 'poisson'), ('poisson', 'poisson'), ('brochette', 'brochette'),
    ('maquis', 'boisson'), ('bar', 'boisson'), ('biere', 'boisson'), ('cafe', 'cafe'), ('jus', 'jus'),
    ('bissap', 'jus'), ('pain', 'pain'), ('boulang', 'pain'), ('fruit', 'fruits'), ('beignet', 'beignet'),
    ('patisserie', 'beignet'),
]


def stickers_to_icons(apps, schema_editor):
    Category = apps.get_model('core', 'Category')
    for category in Category.objects.all():
        icon = EMOJI_TO_ICON.get(category.sticker.replace('\ufe0f', ''))
        if icon is None:
            slug = category.slug
            icon = next((value for word, value in WORD_TO_ICON if word in slug), 'plat')
            if slug in ('to', 'tô') or slug.startswith('to-'):
                icon = 'to'
        category.icon = icon
        category.save(update_fields=['icon'])


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0004_postgis_location'),
    ]

    operations = [
        migrations.AddField(
            model_name='category',
            name='icon',
            field=models.CharField(
                default='plat', max_length=40, verbose_name='icône',
                help_text='Icône de la bibliothèque (fichiers de static/icons/categories/), affichée sur la carte.',
            ),
        ),
        migrations.AddField(
            model_name='category',
            name='icon_file',
            field=models.FileField(
                blank=True, upload_to=apps.core.models.category_icon_upload_to,
                validators=[django.core.validators.FileExtensionValidator(['svg'])],
                verbose_name='icône personnalisée (SVG)',
                help_text="Remplace l'icône de la bibliothèque. Le fichier est nettoyé à l'envoi.",
            ),
        ),
        migrations.RunPython(stickers_to_icons, migrations.RunPython.noop),
        migrations.RemoveField(model_name='category', name='sticker'),
    ]
