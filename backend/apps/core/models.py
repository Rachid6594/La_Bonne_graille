import uuid

from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import F, Q
from django.urls import reverse
from django.utils.text import slugify

from apps.core.icons import DEFAULT_ICON, library_icon_url


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


# Les images envoyées sont recompressées en JPEG (voir apps/core/images.py), d'où l'extension fixe.
def category_image_upload_to(instance, filename: str) -> str:
    return f'categories/{uuid.uuid4().hex}.jpg'


def category_icon_upload_to(instance, filename: str) -> str:
    ext = (filename.rsplit('.', 1)[-1] if '.' in filename else 'png').lower()
    if ext not in {'svg', 'png'}:
        ext = 'png'
    return f'categories/icones/{uuid.uuid4().hex}.{ext}'


def place_photo_upload_to(instance, filename: str) -> str:
    return f'places/{instance.place_id}/{uuid.uuid4().hex}.jpg'


def review_photo_upload_to(instance, filename: str) -> str:
    return f'reviews/{instance.review_id}/{uuid.uuid4().hex}.jpg'


def offer_image_upload_to(instance, filename: str) -> str:
    return f'offers/{uuid.uuid4().hex}.jpg'


def user_location_icon_upload_to(instance, filename: str) -> str:
    ext = (filename.rsplit('.', 1)[-1] if '.' in filename else 'png').lower()
    if ext not in {'svg', 'png'}:
        ext = 'png'
    return f'map/user-location/{uuid.uuid4().hex}.{ext}'


class MapSettings(models.Model):
    """Réglages carte (singleton pk=1) : icône de la position utilisateur, etc."""

    user_location_icon = models.FileField(
        'icône position utilisateur',
        upload_to=user_location_icon_upload_to,
        blank=True,
        validators=[FileExtensionValidator(['svg', 'png'])],
        help_text="Pastille « moi » sur la carte (SVG ou PNG). Sinon l'icône par défaut.",
    )

    class Meta:
        verbose_name = 'réglages carte'
        verbose_name_plural = 'réglages carte'

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        pass

    @classmethod
    def load(cls) -> 'MapSettings':
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def user_location_icon_url(self) -> str:
        if self.user_location_icon:
            return self.user_location_icon.url
        from django.templatetags.static import static
        return static('icons/map/moi.svg')

    def __str__(self) -> str:
        return 'Réglages carte'


def _default_rating_criteria():
    return ['Qualité', 'Service', 'Ambiance', 'Prix']


def _default_rating_verdicts():
    return [
        'À éviter',
        'Bof, ça dépanne',
        'Correct',
        'Très bon',
        'Le meilleur de la ville',
    ]


class Category(UUIDModel):
    """Categorie. Le nombre de lieux est calculé, il n'est pas stocké."""

    name = models.CharField('nom', max_length=100)
    slug = models.SlugField(unique=True)
    icon = models.CharField(
        'icône', max_length=40, default=DEFAULT_ICON,
        help_text="Icône de la bibliothèque (fichiers de static/icons/categories/), affichée sur la carte.",
    )
    icon_file = models.FileField(
        'icône personnalisée', upload_to=category_icon_upload_to, blank=True,
        validators=[FileExtensionValidator(['svg', 'png'])],
        help_text="Remplace l'icône de la bibliothèque (SVG ou PNG).",
    )
    color = models.CharField(
        'couleur',
        max_length=7,
        validators=[RegexValidator(r'^#[0-9A-Fa-f]{6}$', 'Format attendu : #RRGGBB.')],
    )
    image = models.ImageField("image de l'accueil", upload_to=category_image_upload_to, blank=True)
    # Thème de notation appli (unité « groin », critères détaillés, verdicts 1→5).
    rating_unit = models.CharField(
        'unité de note',
        max_length=40,
        default='étoile',
        help_text="Singulier affiché dans l'appli : groin, thon, mousse, étoile…",
    )
    rating_criteria = models.JSONField(
        'critères de note',
        default=_default_rating_criteria,
        blank=True,
        help_text='Liste de libellés (ex. Tendre, Cuisson, Piment, Prix).',
    )
    rating_verdicts = models.JSONField(
        'verdicts',
        default=_default_rating_verdicts,
        blank=True,
        help_text='Cinq phrases, une par note de 1 à 5.',
    )
    display_order = models.PositiveIntegerField("ordre d'affichage", default=0)
    is_active = models.BooleanField('active', default=True)

    class Meta:
        ordering = ['display_order', 'name']
        verbose_name = 'catégorie'
        verbose_name_plural = 'catégories'

    def __str__(self) -> str:
        return self.name

    @property
    def icon_url(self) -> str:
        """Adresse de l'icône (relative au site) : fichier envoyé, sinon bibliothèque."""
        return self.icon_file.url if self.icon_file else library_icon_url(self.icon)


class Place(UUIDModel):
    """Lieu. La note moyenne et le nombre d'avis sont calculés par PlaceRepository."""

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'En attente'
        PUBLISHED = 'PUBLISHED', 'Publié'
        HIDDEN = 'HIDDEN', 'Masqué'  # retiré de la carte par un admin, sans être fermé
        REJECTED = 'REJECTED', 'Rejeté'
        CLOSED = 'CLOSED', 'Fermé'

    name = models.CharField('nom', max_length=255)
    slug = models.SlugField(
        max_length=220, unique=True, blank=True,
        help_text="Partie de l'adresse web du lieu. Générée depuis le nom si vide.",
    )
    description = models.TextField(blank=True)
    # Point PostGIS (longitude, latitude) en type geography : les distances sont en mètres.
    location = gis_models.PointField('position', geography=True, srid=4326)
    address = models.CharField('adresse', max_length=255, blank=True)
    district = models.CharField('quartier', max_length=100, blank=True)
    city = models.CharField('ville', max_length=100)
    phone = models.CharField('téléphone', max_length=30, blank=True)
    price_level = models.PositiveSmallIntegerField(
        'niveau de prix', null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(3)],
    )
    opening_hours = models.CharField('horaires', max_length=255, blank=True)
    status = models.CharField(
        'statut', max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name='ajouté par',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='places',
    )
    categories = models.ManyToManyField(Category, through='PlaceCategory', related_name='places')
    created_at = models.DateTimeField('créé le', auto_now_add=True)
    updated_at = models.DateTimeField('modifié le', auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'lieu'
        verbose_name_plural = 'lieux'
        constraints = [
            models.CheckConstraint(
                condition=Q(price_level__isnull=True) | Q(price_level__gte=1, price_level__lte=3),
                name='place_price_level_1_to_3',
            ),
        ]

    def __str__(self) -> str:
        return self.name

    PRICE_LABELS = {1: 'Petit prix', 2: 'Prix moyen', 3: 'Prix élevé'}

    @property
    def latitude(self) -> float:
        return self.location.y

    @property
    def longitude(self) -> float:
        return self.location.x

    @property
    def price_label(self) -> str:
        return self.PRICE_LABELS.get(self.price_level, '')

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = self._unique_slug()
        super().save(*args, **kwargs)

    def _unique_slug(self) -> str:
        base = slugify(self.name)[:200] or 'lieu'
        slug, suffix = base, 2
        while Place.objects.filter(slug=slug).exclude(pk=self.pk).exists():
            slug = f'{base}-{suffix}'
            suffix += 1
        return slug

    def get_absolute_url(self) -> str:
        return reverse('core:place-page', args=[self.slug])


class PlaceCategory(models.Model):
    """LieuCategorie. La catégorie principale donne l'icône et la couleur du lieu sur la carte."""

    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name='category_links')
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='place_links')
    is_primary = models.BooleanField('principale', default=False)

    class Meta:
        verbose_name = 'catégorie du lieu'
        verbose_name_plural = 'catégories du lieu'
        constraints = [
            models.UniqueConstraint(fields=['place', 'category'], name='unique_place_category'),
            models.UniqueConstraint(
                fields=['place'], condition=Q(is_primary=True), name='one_primary_category_per_place',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.place} / {self.category}'


class PlacePhoto(UUIDModel):
    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name='photos')
    image = models.ImageField(upload_to=place_photo_upload_to)
    order = models.PositiveIntegerField('ordre', default=0)
    created_at = models.DateTimeField('créé le', auto_now_add=True)

    class Meta:
        ordering = ['order', 'created_at']
        verbose_name = 'photo du lieu'
        verbose_name_plural = 'photos du lieu'


class Review(UUIDModel):
    """Avis."""

    class Status(models.TextChoices):
        PUBLISHED = 'PUBLISHED', 'Publié'
        HIDDEN = 'HIDDEN', 'Masqué'

    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name='reviews')
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='auteur', on_delete=models.CASCADE, related_name='reviews',
    )
    rating = models.PositiveSmallIntegerField(
        'note', validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    comment = models.TextField('commentaire', blank=True)
    criteria = models.JSONField(
        'notes par critère', default=dict, blank=True,
        help_text='Note de 1 à 5 par critère de la catégorie, par exemple {"Cuisson": 4}',
    )
    status = models.CharField(
        'statut', max_length=10, choices=Status.choices, default=Status.PUBLISHED,
    )
    created_at = models.DateTimeField('créé le', auto_now_add=True)
    updated_at = models.DateTimeField('modifié le', auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'avis'
        verbose_name_plural = 'avis'
        constraints = [
            models.CheckConstraint(
                condition=Q(rating__gte=1, rating__lte=5), name='review_rating_1_to_5',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.author} sur {self.place} ({self.rating}/5)'


class ReviewPhoto(UUIDModel):
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name='photos')
    image = models.ImageField(upload_to=review_photo_upload_to)
    order = models.PositiveIntegerField('ordre', default=0)
    created_at = models.DateTimeField('créé le', auto_now_add=True)

    class Meta:
        ordering = ['order', 'created_at']
        verbose_name = "photo de l'avis"
        verbose_name_plural = "photos de l'avis"


class Favorite(models.Model):
    """Favori."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='favorites')
    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name='favorited_by')
    created_at = models.DateTimeField('créé le', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'favori'
        verbose_name_plural = 'favoris'
        constraints = [
            models.UniqueConstraint(fields=['user', 'place'], name='unique_favorite'),
        ]


class HungryReaction(models.Model):
    """« J'ai faim » : l'avis d'un autre a donné envie d'y aller."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='hungry_reactions')
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name='hungry_reactions')
    created_at = models.DateTimeField('créé le', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = '« J\'ai faim »'
        verbose_name_plural = '« J\'ai faim »'
        constraints = [
            models.UniqueConstraint(fields=['user', 'review'], name='unique_hungry_reaction'),
        ]


class CrowdReport(UUIDModel):
    """« C'est comment, là ? » : l'affluence vue sur place. Seul le dernier compte, et pas longtemps."""

    class Level(models.TextChoices):
        CALM = 'CALM', 'Tranquille'
        BUSY = 'BUSY', 'Ça chauffe'
        FULL = 'FULL', 'Plein feu'

    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name='crowd_reports')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='crowd_reports')
    level = models.CharField('affluence', max_length=10, choices=Level.choices)
    created_at = models.DateTimeField('signalé le', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'affluence signalée'
        verbose_name_plural = 'affluences signalées'
        indexes = [models.Index(fields=['place', '-created_at'], name='crowd_place_recent')]


class Report(UUIDModel):
    """Signalement d'un lieu ou d'un avis."""

    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Ouvert'
        RESOLVED = 'RESOLVED', 'Traité'
        REJECTED = 'REJECTED', 'Rejeté'

    class Reason(models.TextChoices):
        CLOSED = 'CLOSED', 'Lieu fermé'
        WRONG_INFO = 'WRONG_INFO', 'Informations fausses'
        INAPPROPRIATE = 'INAPPROPRIATE', 'Contenu inapproprié'
        SPAM = 'SPAM', 'Spam ou publicité'
        OTHER = 'OTHER', 'Autre'

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='signalé par', on_delete=models.CASCADE, related_name='reports',
    )
    reason = models.CharField('motif', max_length=20, choices=Reason.choices)
    details = models.TextField('détails', blank=True)
    place = models.ForeignKey(
        Place, verbose_name='lieu', on_delete=models.CASCADE, null=True, blank=True, related_name='reports',
    )
    review = models.ForeignKey(
        Review, verbose_name='avis', on_delete=models.CASCADE, null=True, blank=True, related_name='reports',
    )
    status = models.CharField('statut', max_length=10, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField('créé le', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'signalement'
        verbose_name_plural = 'signalements'
        constraints = [
            models.CheckConstraint(
                condition=Q(place__isnull=False) | Q(review__isnull=False), name='report_has_target',
            ),
            # Un utilisateur ne peut avoir qu'un signalement ouvert par cible : le seuil « très signalé »
            # compte donc des personnes différentes.
            models.UniqueConstraint(
                fields=['reporter', 'place'],
                condition=Q(status='OPEN', review__isnull=True),
                name='one_open_report_per_place',
            ),
            models.UniqueConstraint(
                fields=['reporter', 'review'],
                condition=Q(status='OPEN', review__isnull=False),
                name='one_open_report_per_review',
            ),
        ]

    def __str__(self) -> str:
        return self.get_reason_display()


class Offer(UUIDModel):
    """Bon plan : une image, une période et un lieu."""

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Brouillon'
        PUBLISHED = 'PUBLISHED', 'Publié'
        EXPIRED = 'EXPIRED', 'Expiré'

    place = models.ForeignKey(Place, verbose_name='lieu', on_delete=models.CASCADE, related_name='offers')
    title = models.CharField('titre', max_length=150, blank=True)
    description = models.TextField(blank=True)
    discount_percent = models.PositiveSmallIntegerField(
        'réduction (%)', null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
    )
    image = models.ImageField('image', upload_to=offer_image_upload_to, blank=True)
    starts_at = models.DateTimeField('début')
    ends_at = models.DateTimeField('fin')
    status = models.CharField('statut', max_length=10, choices=Status.choices, default=Status.DRAFT)

    class Meta:
        ordering = ['-starts_at']
        verbose_name = 'bon plan'
        verbose_name_plural = 'bons plans'
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__gt=F('starts_at')), name='offer_ends_after_start'),
            models.CheckConstraint(
                condition=Q(discount_percent__isnull=True) | Q(discount_percent__gte=1, discount_percent__lte=100),
                name='offer_discount_1_to_100',
            ),
        ]

    def __str__(self) -> str:
        return self.title or f'Bon plan chez {self.place}'
