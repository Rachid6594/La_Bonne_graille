from rest_framework.permissions import SAFE_METHODS


class WriteThrottleMixin:
    """Limite le nombre d'écritures (POST, PATCH...) sans limiter la lecture."""

    write_throttle_scope = 'contributions'

    def get_throttles(self):
        if self.request.method in SAFE_METHODS:
            return []
        self.throttle_scope = self.write_throttle_scope
        return super().get_throttles()
