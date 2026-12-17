"""
Données de démonstration pour le développement : catégories, lieux fictifs à Ouagadougou et Bobo-Dioulasso,
avis, un lieu en attente et un signalement. Prévu pour une base vide (refuse de tourner sinon).

    python manage.py seed_demo

Permissions + Super Admin : python manage.py init_data
"""

from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.repositories import UserRepository
from apps.core.models import Place, Report
from apps.core.services import CategoryService, PlaceService, ReportService, ReviewService

VERDICTS = [
    'À éviter',
    'Bof, ça dépanne',
    'Correct',
    'Très bon',
    'Le meilleur de la ville',
]

CATEGORIES = [
    # nom, slug, icône, couleur, unité, critères
    ('Poulet braisé', 'poulet-braise', 'poulet', '#E76F51', 'groin', ['Tendre', 'Cuisson', 'Piment', 'Prix']),
    ('Riz gras', 'riz-gras', 'riz', '#E9C46A', 'louche', ['Riz', 'Sauce', 'Portion', 'Prix']),
    ('Tô', 'to', 'to', '#8D6E63', 'calebasse', ['Tô', 'Sauce', 'Portion', 'Prix']),
    ('Garba', 'garba', 'poisson', '#2A9D8F', 'thon', ['Thon', 'Attiéké', 'Piment', 'Prix']),
    ('Brochettes', 'brochettes', 'brochette', '#C45C26', 'groin', ['Tendre', 'Cuisson', 'Assaisonnement', 'Prix']),
    ('Maquis', 'maquis', 'boisson', '#264653', 'groin', ['Tendre', 'Cuisson', 'Piment', 'Prix']),
]

DEMO_USERS = ['awa', 'issa', 'mariam']

PLACES = [
    # nom, catégories (la première est la principale), quartier, ville, latitude, longitude, prix
    ('Chez Tantie Awa', ['garba'], 'Gounghin', 'Ouagadougou', 12.3655, -1.5450, 1),
    ('Le Braisé du Yaar', ['poulet-braise', 'maquis'], 'Koulouba', 'Ouagadougou', 12.3730, -1.5150, 2),
    ('Riz gras de la gare', ['riz-gras'], 'Tampouy', 'Ouagadougou', 12.4010, -1.5600, 1),
    ('Maquis Le Baobab', ['maquis', 'brochettes'], 'Ouaga 2000', 'Ouagadougou', 12.3200, -1.5000, 3),
    ('Tô de Maman Salif', ['to'], 'Pissy', 'Ouagadougou', 12.3500, -1.5700, 1),
    ('Brochettes de Zogona', ['brochettes'], 'Zogona', 'Ouagadougou', 12.3800, -1.4900, 1),
    ('Poulet bicyclette Dassasgho', ['poulet-braise'], 'Dassasgho', 'Ouagadougou', 12.3750, -1.4700, 2),
    ('Garba du marché', ['garba', 'riz-gras'], 'Cissin', 'Ouagadougou', 12.3300, -1.5500, 1),
    ('Le Coin du Sya', ['riz-gras', 'to'], 'Koko', 'Bobo-Dioulasso', 11.1770, -4.2970, 1),
]

REVIEWS = [
    # index du lieu, auteur, note, commentaire
    (0, 'issa', 5, "Le garba est toujours frais, le piment est fait maison."),
    (0, 'mariam', 4, "Bon et pas cher. Il y a du monde à midi."),
    (1, 'awa', 5, "Poulet bien grillé, servi avec de l'alloco."),
    (1, 'mariam', 3, "Bon poulet mais attente un peu longue le soir."),
    (2, 'issa', 4, "Grosse portion pour le prix."),
    (3, 'awa', 4, "Cadre agréable, brochettes bien assaisonnées."),
    (4, 'mariam', 5, "Tô sauce gombo comme au village."),
    (5, 'issa', 2, "Achetez mes produits sur ce numéro !!!"),
]


class Command(BaseCommand):
    help = 'Remplit une base vide avec des données de démonstration (développement uniquement).'

    @transaction.atomic
    def handle(self, *args, **options):
        categories = CategoryService()
        if categories.list_all().exists():
            raise CommandError('La base contient déjà des catégories : seed_demo est prévu pour une base vide.')

        for order, (name, slug, icon, color, unit, criteria) in enumerate(CATEGORIES):
            categories.create(
                name=name,
                slug=slug,
                icon=icon,
                color=color,
                display_order=order,
                rating_unit=unit,
                rating_criteria=criteria,
                rating_verdicts=VERDICTS,
            )

        users = UserRepository()
        authors = {pseudo: users.create_user(pseudo=pseudo, email=f'{pseudo}@demo.graillemap.invalid')
                   for pseudo in DEMO_USERS}

        places_service = PlaceService()
        places = []
        for index, (name, slugs, district, city, lat, lng, price) in enumerate(PLACES):
            places.append(places_service.create_place(
                created_by=authors[DEMO_USERS[index % len(DEMO_USERS)]],
                category_slugs=slugs,
                name=name,
                description='Lieu de démonstration.',
                location=Point(lng, lat, srid=4326),
                district=district,
                city=city,
                price_level=price,
            ))
        places_service.set_status([place.pk for place in places], Place.Status.PUBLISHED)

        pending = places_service.create_place(
            created_by=authors['awa'], category_slugs=['maquis'], name='Nouveau maquis à valider',
            description='Lieu de démonstration en attente de validation.',
            location=Point(-1.5300, 12.3600, srid=4326), district='Hamdalaye', city='Ouagadougou',
        )

        reviews = ReviewService()
        created = [
            reviews.create_review(author=authors[pseudo], place=places[index], rating=rating, comment=comment)
            for index, pseudo, rating, comment in REVIEWS
        ]
        spam = created[-1]
        ReportService().create_report(
            reporter=authors['awa'], reason=Report.Reason.SPAM, review=spam, details='Publicité dans un avis.',
        )

        self.stdout.write(self.style.SUCCESS(
            f'{len(CATEGORIES)} catégories, {len(places)} lieux publiés, 1 lieu en attente ({pending.name}), '
            f'{len(created)} avis et 1 signalement créés.'
        ))
        self.stdout.write('Compte admin : python manage.py init_data')
