from rest_framework.decorators import api_view
from rest_framework.response import Response
from research.models import ResearchDirection
from publications.models import Publication
from team.models import Employee
from core.models import Keyword
from research.serializers import ResearchDirectionSerializer
from publications.serializers import PublicationListSerializer
from core.serializers import KeywordSerializer
from .models import SiteSettings
from .serializers import FeedbackSerializer
from django.core.mail import send_mail
from django.conf import settings

@api_view(['GET'])
def home_view(request):
    """Главная страница API с данными для отображения"""
    
    # 1. Получаем направления для слайдера
    directions = ResearchDirection.objects.all()
    directions_serializer = ResearchDirectionSerializer(directions, many=True, context={'request': request})
    
    # 2. Получаем последние 5 публикаций
    latest_publications = Publication.objects.select_related('direction').prefetch_related('authors_employees').order_by('-year', '-created_at')[:5]
    pubs_serializer = PublicationListSerializer(latest_publications, many=True, context={'request': request})
    
    # 3. Получаем топ-20 ключевых слов для облака компетенций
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

    # Получаем список получателей из настроек сайта
    site_settings = SiteSettings.objects.first()
    recipients = []
    
    if site_settings and site_settings.feedback_emails:
        # Разбиваем строку по запятым и убираем пробелы
        recipients = [email.strip() for email in site_settings.feedback_emails.split(',') if email.strip()]

    # Если в админке ничего не задано, отправляем на дефолтный email из settings.py
    if not recipients:
        recipients = [settings.DEFAULT_FROM_EMAIL]

    name = serializer.validated_data['name']
    user_email = serializer.validated_data['email']
    message_text = serializer.validated_data['message']

    subject = f"Сообщение с сайта НПЛ ИПЭПТ от {name}"
    message_body = f"Имя отправителя: {name}\nEmail для ответа: {user_email}\n\nСообщение:\n{message_text}"

    try:
        send_mail(
            subject=subject,
            message=message_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipients,
            fail_silently=False,
        )
        return Response({"message": "Сообщение успешно отправлено!"}, status=200)
    except Exception as e:
        # В продакшене лучше логировать ошибку, а пользователю возвращать общий текст
        print(f"Ошибка отправки email: {e}") 
        return Response({"error": "Произошла ошибка при отправке сообщения. Попробуйте позже."}, status=500)