from django.conf import settings
from django.contrib import admin, messages
from django.contrib.gis.admin import GISModelAdmin
from django.utils.html import format_html

from apps.core.forms import CategoryForm, ProcessedImageForm
from apps.core.models import (
    Category,
    Favorite,
    MapSettings,
    Offer,
    Place,
    PlaceCategory,
    PlacePhoto,
    Report,
    Review,
    ReviewPhoto,
)
from apps.core.repositories import ReviewRepository
from apps.core.services import ReportService, ReviewService


@admin.register(MapSettings)
class MapSettingsAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'icon_preview')

    @admin.display(description='icône position')
    def icon_preview(self, settings_obj):
        return format_html(
            '<img src="{}" alt="" width="36" height="36">',
            settings_obj.user_location_icon_url,
        )

    def has_add_permission(self, request):
        return not MapSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    form = CategoryForm
    list_display = ('icon_preview', 'name', 'slug', 'rating_unit', 'color', 'display_order', 'is_active')
    list_display_links = ('icon_preview', 'name')
    list_editable = ('display_order', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}
    fieldsets = (
        (None, {'fields': ('name', 'slug', 'color', 'icon', 'icon_file', 'image', 'display_order', 'is_active')}),
        (
            'Notation appli',
            {
                'fields': ('rating_unit', 'rating_criteria', 'rating_verdicts'),
                'description': "Unité (groin, thon…), critères détaillés et 5 verdicts affichés dans l'appli.",
            },
        ),
    )

    @admin.display(description='icône')
    def icon_preview(self, category):
        return format_html('<img src="{}" alt="" width="28" height="28">', category.icon_url)


class PlaceCategoryInline(admin.TabularInline):
    model = PlaceCategory
    extra = 1


class PlacePhotoInline(admin.TabularInline):
    model = PlacePhoto
    form = ProcessedImageForm
    extra = 0


@admin.register(Place)
class PlaceAdmin(GISModelAdmin):
    # Carte OpenStreetMap pour placer le point, centrée sur Ouagadougou.
    gis_widget_kwargs = {'attrs': {
        'default_lat': settings.MAP_DEFAULT_CENTER[0],
        'default_lon': settings.MAP_DEFAULT_CENTER[1],
        'default_zoom': settings.MAP_DEFAULT_ZOOM,
    }}
    list_display = ('name', 'city', 'district', 'status', 'price_level', 'created_at')
    list_filter = ('status', 'city', 'categories')
    search_fields = ('name', 'address', 'district', 'city')
    autocomplete_fields = ('created_by',)
    readonly_fields = ('created_at', 'updated_at')
    inlines = [PlaceCategoryInline, PlacePhotoInline]
    actions = ['publish', 'hide', 'reject']

    @admin.action(description='Publier les lieux sélectionnés')
    def publish(self, request, queryset):
        queryset.update(status=Place.Status.PUBLISHED)

    @admin.action(description='Masquer les lieux sélectionnés')
    def hide(self, request, queryset):
        queryset.update(status=Place.Status.HIDDEN)

    @admin.action(description='Rejeter les lieux sélectionnés')
    def reject(self, request, queryset):
        queryset.update(status=Place.Status.REJECTED)


class ReviewPhotoInline(admin.TabularInline):
    model = ReviewPhoto
    form = ProcessedImageForm
    extra = 0


class ReportedFilter(admin.SimpleListFilter):
    title = 'signalements ouverts'
    parameter_name = 'reported'

    def lookups(self, request, model_admin):
        return [
            ('any', 'Signalé'),
            ('many', f'Très signalé ({settings.REVIEW_REPORTS_ALERT_THRESHOLD} ou plus)'),
        ]

    def queryset(self, request, queryset):
        if self.value() == 'any':
            return queryset.filter(open_report_count__gte=1)
        if self.value() == 'many':
            return queryset.filter(open_report_count__gte=settings.REVIEW_REPORTS_ALERT_THRESHOLD)
        return queryset


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('place', 'author', 'rating', 'status', 'open_reports', 'created_at')
    list_filter = (ReportedFilter, 'status', 'rating')
    search_fields = ('place__name', 'author__pseudo', 'comment')
    autocomplete_fields = ('place', 'author')
    inlines = [ReviewPhotoInline]
    actions = ['hide', 'publish']

    def get_queryset(self, request):
        return ReviewRepository().with_open_report_count(super().get_queryset(request))

    @admin.display(description='signalements ouverts', ordering='open_report_count')
    def open_reports(self, obj):
        return obj.open_report_count

    @admin.action(description='Masquer les avis sélectionnés et clore leurs signalements')
    def hide(self, request, queryset):
        count = ReviewService().hide_reviews(queryset)
        self.message_user(request, f'{count} avis masqué(s).', messages.SUCCESS)

    @admin.action(description='Republier les avis sélectionnés')
    def publish(self, request, queryset):
        count = ReviewService().publish_reviews(queryset)
        self.message_user(request, f'{count} avis republié(s).', messages.SUCCESS)


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ('user', 'place', 'created_at')
    autocomplete_fields = ('user', 'place')


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ('reason', 'place', 'review', 'reporter', 'status', 'created_at')
    list_filter = ('status', 'reason')
    search_fields = ('details', 'reporter__pseudo', 'place__name')
    autocomplete_fields = ('reporter', 'place', 'review')
    actions = ['hide_reported_reviews', 'reject']

    @admin.action(description='Masquer les avis visés')
    def hide_reported_reviews(self, request, queryset):
        count = ReviewService().hide_reported(queryset)
        self.message_user(request, f'{count} avis masqué(s).', messages.SUCCESS)

    @admin.action(description='Rejeter les signalements sélectionnés')
    def reject(self, request, queryset):
        count = ReportService().reject_open(queryset)
        self.message_user(request, f'{count} signalement(s) rejeté(s).', messages.SUCCESS)


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    list_display = ('title', 'place', 'starts_at', 'ends_at', 'status', 'has_image')
    list_filter = ('status',)
    search_fields = ('title', 'place__name')
    autocomplete_fields = ('place',)

    @admin.display(boolean=True, description='Image')
    def has_image(self, offer):
        return bool(offer.image)
