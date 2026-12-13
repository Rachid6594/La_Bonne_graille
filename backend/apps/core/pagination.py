from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """?page=2&page_size=50 ; réponse {count, next, previous, results}."""

    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class OptionalPagination(StandardPagination):
    """
    Pagination à la demande : sans ?page ni ?page_size, la liste complète (ce qu'attend le code mobile
    actuel) ; avec l'un des deux, la même réponse paginée que les autres listes.
    """

    def paginate_queryset(self, queryset, request, view=None):
        params = request.query_params
        if self.page_query_param not in params and self.page_size_query_param not in params:
            return None
        return super().paginate_queryset(queryset, request, view)
