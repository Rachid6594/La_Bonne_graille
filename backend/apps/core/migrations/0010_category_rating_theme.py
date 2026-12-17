from django.db import migrations, models


def _default_criteria():
    return ['Qualité', 'Service', 'Ambiance', 'Prix']


def _default_verdicts():
    return [
        'À éviter',
        'Bof, ça dépanne',
        'Correct',
        'Très bon',
        'Le meilleur de la ville',
    ]


THEMES = {
    'garba': (
        'thon',
        ['Thon', 'Attiéké', 'Piment', 'Prix'],
    ),
    'maquis': (
        'groin',
        ['Tendre', 'Cuisson', 'Piment', 'Prix'],
    ),
    'poulet-braise': (
        'groin',
        ['Tendre', 'Cuisson', 'Piment', 'Prix'],
    ),
    'brochettes': (
        'groin',
        ['Tendre', 'Cuisson', 'Assaisonnement', 'Prix'],
    ),
    'riz-gras': (
        'louche',
        ['Riz', 'Sauce', 'Portion', 'Prix'],
    ),
    'to': (
        'calebasse',
        ['Tô', 'Sauce', 'Portion', 'Prix'],
    ),
}


def seed_themes(apps, schema_editor):
    Category = apps.get_model('core', 'Category')
    verdicts = _default_verdicts()
    for category in Category.objects.all():
        slug = (category.slug or '').lower()
        unit, criteria = THEMES.get(slug, ('étoile', _default_criteria()))
        # Slugs custom (ex. GARBA) : détection souple.
        if slug not in THEMES:
            if 'garba' in slug or 'atti' in slug:
                unit, criteria = THEMES['garba']
            elif 'maquis' in slug or 'porc' in slug or 'braise' in slug:
                unit, criteria = THEMES['maquis']
            elif 'brochette' in slug:
                unit, criteria = THEMES['brochettes']
        category.rating_unit = unit
        category.rating_criteria = criteria
        category.rating_verdicts = verdicts
        category.save(update_fields=['rating_unit', 'rating_criteria', 'rating_verdicts'])


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0009_map_settings_user_location_icon'),
    ]

    operations = [
        migrations.AddField(
            model_name='category',
            name='rating_unit',
            field=models.CharField(
                default='étoile',
                help_text='Singulier affiché dans l’appli : groin, thon, mousse, étoile…',
                max_length=40,
                verbose_name='unité de note',
            ),
        ),
        migrations.AddField(
            model_name='category',
            name='rating_criteria',
            field=models.JSONField(
                blank=True,
                default=_default_criteria,
                help_text='Liste de libellés (ex. Tendre, Cuisson, Piment, Prix).',
                verbose_name='critères de note',
            ),
        ),
        migrations.AddField(
            model_name='category',
            name='rating_verdicts',
            field=models.JSONField(
                blank=True,
                default=_default_verdicts,
                help_text='Cinq phrases, une par note de 1 à 5.',
                verbose_name='verdicts',
            ),
        ),
        migrations.RunPython(seed_themes, migrations.RunPython.noop),
    ]
