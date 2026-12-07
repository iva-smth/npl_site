# backend/core/views.py

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.core.mail import send_mail
from django.conf import settings
from research.models import ResearchDirection
from publications.models import Publication
from team.models import Employee
from core.models import Keyword, SiteSettings
from research.serializers import ResearchDirectionSerializer
from publications.serializers import PublicationListSerializer
from core.serializers import KeywordSerializer, FeedbackSerializer


@api_view(['GET'])
def home_view(request):
    """Главная страница API с данными для отображения"""
    directions = ResearchDirection.objects.all()
    directions_serializer = ResearchDirectionSerializer(directions, many=True, context={'request': request})

    latest_publications = Publication.objects.select_related('direction').prefetch_related('authors_employees').order_by('-year', '-created_at')[:5]
    pubs_serializer = PublicationListSerializer(latest_publications, many=True, context={'request': request})

    top_keywords = Keyword.objects.order_by('-count')[:20]
    keywords_serializer = KeywordSerializer(top_keywords, many=True)

    return Response({
        'message': 'NPL IPETT TPU API',
        'stats': {
            'directions': ResearchDirection.objects.count(),
            'publications': Publication.objects.count(),
            'employees': Employee.objects.count(),
        },
        'slider_directions': directions_serializer.data,
        'latest_publications': pubs_serializer.data,
        'top_keywords': keywords_serializer.data,
    })


@api_view(['POST'])
def feedback_view(request):
    """Обработка формы обратной связи"""
    serializer = FeedbackSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    # Получаем настройки сайта
    site_settings = SiteSettings.objects.first()
    
    # Получаем список получателей
    recipients = []
    if site_settings:
        recipients = site_settings.get_feedback_email_list()
    
    # Если не указаны email, используем default_from_email из настроек
    if not recipients and site_settings:
        recipients = [site_settings.default_from_email]
    elif not recipients:
        recipients = [settings.DEFAULT_FROM_EMAIL]

    # Получаем from_email из настроек сайта
    from_email = site_settings.default_from_email if site_settings else settings.DEFAULT_FROM_EMAIL

    name = serializer.validated_data['name']
    user_email = serializer.validated_data['email']
    message_text = serializer.validated_data['message']

    subject = f"Сообщение с сайта НПЛ ИПЭПТ от {name}"
    message_body = f"""Имя отправителя: {name}
Email для ответа: {user_email}

Сообщение:
{message_text}
"""

    try:
        send_mail(
            subject=subject,
            message=message_body,
            from_email=from_email,
            recipient_list=recipients,
            fail_silently=False,
        )
        return Response(
            {"message": "Сообщение успешно отправлено!"},
            status=status.HTTP_200_OK
        )
    except Exception as e:
        print(f"Ошибка отправки email: {e}")
        return Response(
            {"error": "Произошла ошибка при отправке сообщения. Попробуйте позже."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )