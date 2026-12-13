from django.db import migrations, models
from django.utils.text import slugify


def fill_slugs(apps, schema_editor):
    Place = apps.get_model('core', 'Place')
    used = set()
    for place in Place.objects.order_by('created_at'):
        base = slugify(place.name)[:200] or 'lieu'
        slug, suffix = base, 2
        while slug in used:
            slug = f'{base}-{suffix}'
            suffix += 1
        used.add(slug)
        place.slug = slug
        place.save(update_fields=['slug'])


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        # Champ temporaire sans index : sous PostgreSQL, un SlugField indexé reçoit aussi un index
        # « _like », que le passage en unique=True tenterait de recréer sous le même nom.
        migrations.AddField(
            model_name='place',
            name='slug',
            field=models.SlugField(blank=True, db_index=False, max_length=220, null=True),
        ),
        migrations.RunPython(fill_slugs, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='place',
            name='slug',
            field=models.SlugField(
                blank=True,
                help_text="Partie de l'adresse web du lieu. Générée depuis le nom si vide.",
                max_length=220,
                unique=True,
            ),
        ),
    ]
