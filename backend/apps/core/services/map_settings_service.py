from django.db import transaction

from apps.core.images import process_icon
from apps.core.models import MapSettings
from apps.core.signals import delete_after_commit


class MapSettingsService:
    def get(self) -> MapSettings:
        return MapSettings.load()

    @transaction.atomic
    def set_user_location_icon(self, uploaded) -> MapSettings:
        settings = MapSettings.load()
        content = process_icon(uploaded)
        if settings.user_location_icon:
            delete_after_commit(settings.user_location_icon)
        settings.user_location_icon.save(content.name, content, save=False)
        settings.save(update_fields=['user_location_icon'])
        return settings

    def remove_user_location_icon(self) -> MapSettings:
        settings = MapSettings.load()
        if settings.user_location_icon:
            delete_after_commit(settings.user_location_icon)
            settings.user_location_icon = ''
            settings.save(update_fields=['user_location_icon'])
        return settings
