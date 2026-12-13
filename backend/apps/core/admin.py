from django.conf import settings
from django.contrib import admin, messages

from apps.core.models import (
    Category,
    Favorite,
    Offer,
    Place,
    PlaceCategory,
    PlacePhoto,
    Report,
    Review,
    ReviewPhoto,
)
from apps.core.repositories import ReviewRepository
from apps.core.services import ReviewService


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'sticker', 'color', 'display_order', 'is_active')
    list_editable = ('display_order', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


class PlaceCategoryInline(admin.TabularInline):
    model = PlaceCategory
    extra = 1


class PlacePhotoInline(admin.TabularInline):
    model = PlacePhoto
    extra = 0


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    list_display = ('name', 'city', 'district', 'status', 'price_level', 'created_at')
    list_filter = ('status', 'city', 'categories')
    search_fields = ('name', 'address', 'district', 'city')
    autocomplete_fields = ('created_by',)
    readonly_fields = ('created_at', 'updated_at')
    inlines = [PlaceCategoryInline, PlacePhotoInline]
    actions = ['publish', 'reject']

    @admin.action(description='Publier les lieux sélectionnés')
    def publish(self, request, queryset):
        queryset.update(status=Place.Status.PUBLISHED)

    @admin.action(description='Rejeter les lieux sélectionnés')
    def reject(self, request, queryset):
        queryset.update(status=Place.Status.REJECTED)


class ReviewPhotoInline(admin.TabularInline):
    model = ReviewPhoto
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
    list_filter = ('status',)
    search_fields = ('reason', 'details')
    autocomplete_fields = ('reporter', 'place', 'review')
    actions = ['hide_reported_reviews', 'reject']

    @admin.action(description='Masquer les avis visés')
    def hide_reported_reviews(self, request, queryset):
        reviews = Review.objects.filter(reports__in=queryset).distinct()
        count = ReviewService().hide_reviews(reviews)
        self.message_user(request, f'{count} avis masqué(s).', messages.SUCCESS)

    @admin.action(description='Rejeter les signalements sélectionnés')
    def reject(self, request, queryset):
        queryset.update(status=Report.Status.REJECTED)


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    list_display = ('title', 'place', 'discount_percent', 'starts_at', 'ends_at', 'status')
    list_filter = ('status',)
    search_fields = ('title', 'place__name')
    autocomplete_fields = ('place',)
