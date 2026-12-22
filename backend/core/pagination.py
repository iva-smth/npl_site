from rest_framework.pagination import PageNumberPagination

ALLOWED_PAGE_SIZES = (15, 30, 45)
DEFAULT_PAGE_SIZE = 15


class StandardResultsSetPagination(PageNumberPagination):
    """Пагинация с фиксированным выбором размера страницы: 15, 30 или 45."""

    page_size = DEFAULT_PAGE_SIZE
    page_size_query_param = 'page_size'
    max_page_size = max(ALLOWED_PAGE_SIZES)

    def get_page_size(self, request):
        raw_value = request.query_params.get(self.page_size_query_param)
        if raw_value not in (None, ''):
            try:
                requested = int(raw_value)
            except (TypeError, ValueError):
                return self.page_size
            if requested in ALLOWED_PAGE_SIZES:
                return requested
        return self.page_size
