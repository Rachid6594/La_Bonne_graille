import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import F, Q
from django.urls import reverse
from django.utils.text import slugify


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class Category(UUIDModel):
    """Categorie. Le nombre de lieux est calculé, il n'est pas stocké."""

    name = models.CharField('nom', max_length=100)
    slug = models.SlugField(unique=True)
    sticker = models.CharField(max_length=100, help_text='Icône affichée sur la carte.')
    color = models.CharField(
        'couleur',
        max_length=7,
        validators=[RegexValidator(r'^#[0-9A-Fa-f]{6}$', 'Format attendu : #RRGGBB.')],
    )
    image_url = models.URLField("image de l'accueil", max_length=500, blank=True)
    display_order = models.PositiveIntegerField("ordre d'affichage", default=0)
    is_active = models.BooleanField('active', default=True)

    class Meta:
        ordering = ['display_order', 'name']
        verbose_name = 'catégorie'
        verbose_name_plural = 'catégories'

    def __str__(self) -> str:
        return self.name


class Place(UUIDModel):
    """Lieu. La note moyenne et le nombre d'avis sont calculés par PlaceRepository."""

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'En attente'
        PUBLISHED = 'PUBLISHED', 'Publié'
        REJECTED = 'REJECTED', 'Rejeté'
        CLOSED = 'CLOSED', 'Fermé'

    name = models.CharField('nom', max_length=255)
    slug = models.SlugField(
        max_length=220, unique=True, blank=True,
        help_text="Partie de l'adresse web du lieu. Générée depuis le nom si vide.",
    )
    description = models.TextField(blank=True)
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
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
    """LieuCategorie. La catégorie principale donne le sticker affiché sur la carte."""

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
    url = models.URLField(max_length=500)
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
    url = models.URLField(max_length=500)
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


class Report(UUIDModel):
    """Signalement d'un lieu ou d'un avis."""

    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Ouvert'
        RESOLVED = 'RESOLVED', 'Traité'
        REJECTED = 'REJECTED', 'Rejeté'

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name='signalé par', on_delete=models.CASCADE, related_name='reports',
    )
    reason = models.CharField('motif', max_length=100)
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
        ]

    def __str__(self) -> str:
        return self.reason


class Offer(UUIDModel):
    """Offre (phase 2)."""

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Brouillon'
        PUBLISHED = 'PUBLISHED', 'Publiée'
        EXPIRED = 'EXPIRED', 'Expirée'

    place = models.ForeignKey(Place, verbose_name='lieu', on_delete=models.CASCADE, related_name='offers')
    title = models.CharField('titre', max_length=150)
    description = models.TextField(blank=True)
    discount_percent = models.PositiveSmallIntegerField(
        'réduction (%)', null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
    )
    starts_at = models.DateTimeField('début')
    ends_at = models.DateTimeField('fin')
    status = models.CharField('statut', max_length=10, choices=Status.choices, default=Status.DRAFT)

    class Meta:
        ordering = ['-starts_at']
        verbose_name = 'offre'
        verbose_name_plural = 'offres'
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__gt=F('starts_at')), name='offer_ends_after_start'),
            models.CheckConstraint(
                condition=Q(discount_percent__isnull=True) | Q(discount_percent__gte=1, discount_percent__lte=100),
                name='offer_discount_1_to_100',
            ),
        ]

    def __str__(self) -> str:
        return self.title
