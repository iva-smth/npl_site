# publications/views.py
from rest_framework import viewsets, filters
from django_filters.rest_framework import DjangoFilterBackend
from .models import Publication
from .serializers import PublicationListSerializer, PublicationDetailSerializer
from .filters import PublicationFilter
from rest_framework.decorators import action
from rest_framework.response import Response
from core.search import smart_search, PUBLICATION_SEARCH_CONFIG


class PublicationViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = []
    lookup_field = 'slug'

    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = PublicationFilter

    search_fields = ['title', 'external_authors', 'authors_employees__full_name', 'doi', 'abstract']
    ordering_fields = ['year', 'title', 'created_at']
    ordering = ['-year', '-created_at']

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return PublicationDetailSerializer
        return PublicationListSerializer

    def get_queryset(self):
        return Publication.objects.select_related(
            'direction'
        ).prefetch_related('authors_employees').order_by('-year', '-created_at')

    @action(detail=False, methods=['get'])
    def years(self, request):
        """Возвращает список доступных лет для фильтра"""
        years = Publication.objects.values_list('year', flat=True).distinct().order_by('-year')
        return Response(list(years))

    @action(detail=False, methods=['get'], url_path='search')
    def search(self, request):
        """Умный поиск публикаций."""
        query = request.query_params.get('q', '').strip()

        # Где искать: 'all' | 'title' | 'abstract' | 'authors' | 'doi'.
        search_in = request.query_params.get('search_in', 'all')
        if search_in not in ('all', 'title', 'abstract', 'authors', 'doi'):
            search_in = 'all'

        ordering_param = request.query_params.get('ordering')
        rank_by_title = not ordering_param

        qs = self.get_queryset()
        qs = self.filter_queryset(qs)
        result = smart_search(
            qs,
            query,
            PUBLICATION_SEARCH_CONFIG,
            search_in=search_in,
            rank_by_title=rank_by_title,
        )

        page = self.paginate_queryset(result.queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            paginated = self.get_paginated_response(serializer.data)
            return Response({
                'query': result.query,
                'used_query': result.used_query,
                'match_type': result.match_type,
                'is_approximate': result.is_approximate,
                'search_in': search_in,
                'count': paginated.data['count'],
                'next': paginated.data.get('next'),
                'previous': paginated.data.get('previous'),
                'results': paginated.data['results'],
            })

        serializer = self.get_serializer(result.queryset, many=True)
        return Response({
            'query': result.query,
            'used_query': result.used_query,
            'match_type': result.match_type,
            'is_approximate': result.is_approximate,
            'search_in': search_in,
            'count': result.queryset.count(),
            'results': serializer.data,
        })