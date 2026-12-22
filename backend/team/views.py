# team/views.py
from rest_framework import viewsets, filters
from django_filters.rest_framework import DjangoFilterBackend
from .models import Employee
from .serializers import EmployeeDetailSerializer, EmployeeSerializer
from rest_framework.decorators import action
from rest_framework.response import Response
from core.search import smart_search, EMPLOYEE_SEARCH_CONFIG

class EmployeeViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [] 

    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['direction', 'group', 'position']
    search_fields = [
        'full_name',
        'position__title' 
    ]
    
    def get_serializer_class(self):
        if self.action == 'retrieve':
            return EmployeeDetailSerializer
        return EmployeeSerializer

    def get_queryset(self):
        return Employee.objects.select_related(
            'direction', 'group', 'position'
        ).order_by(
            'position__order',
            'direction__order',
            'group__title',
            'full_name'
        )

    @action(detail=False, methods=['get'])
    def contacts(self, request):
        """
        Возвращает список сотрудников, помеченных как контактные лица.
        Для них мы форсируем показ email и телефона, если они есть в базе,
        независимо от личных настроек приватности (опционально, по ТЗ "всегда видно").
        """
        queryset = self.get_queryset().filter(is_public_contact=True)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], url_path='search')
    def search(self, request):
        """Умный поиск сотрудников."""
        query = request.query_params.get('q', '').strip()
        search_in = request.query_params.get('search_in', 'all')
        qs = self.get_queryset()
        qs = self.filter_queryset(qs)
        result = smart_search(
            qs,
            query,
            EMPLOYEE_SEARCH_CONFIG,
            search_in=search_in,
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
                'search_in': result.search_in,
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
            'search_in': result.search_in,
            'count': result.queryset.count(),
            'results': serializer.data,
        })