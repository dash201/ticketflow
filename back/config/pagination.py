from rest_framework.pagination import PageNumberPagination


class DefaultPagination(PageNumberPagination):
    """20 résultats par page, réglable avec ?page_size= dans la limite de 100."""

    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100
