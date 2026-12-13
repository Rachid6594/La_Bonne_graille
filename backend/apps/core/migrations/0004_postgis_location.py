"""Latitude et longitude deviennent un point PostGIS ; extension unaccent pour la recherche."""

import django.contrib.gis.db.models.fields
from django.contrib.gis.geos import Point
from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


def coordinates_to_point(apps, schema_editor):
    Place = apps.get_model('core', 'Place')
    for place in Place.objects.all():
        place.location = Point(float(place.longitude), float(place.latitude), srid=4326)
        place.save(update_fields=['location'])


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0003_uploaded_images_report_reasons'),
    ]

    operations = [
        UnaccentExtension(),
        migrations.AddField(
            model_name='place',
            name='location',
            field=django.contrib.gis.db.models.fields.PointField(
                geography=True, null=True, srid=4326, verbose_name='position',
            ),
        ),
        migrations.RunPython(coordinates_to_point, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='place',
            name='location',
            field=django.contrib.gis.db.models.fields.PointField(geography=True, srid=4326, verbose_name='position'),
        ),
        migrations.RemoveField(model_name='place', name='latitude'),
        migrations.RemoveField(model_name='place', name='longitude'),
    ]
