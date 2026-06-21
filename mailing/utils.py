import secrets

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import timezone

from .models import EmailVerificationToken, Mailing, Recipient

CACHE_TIMEOUT = 300  # 5 минут
HOME_STATS_CACHE_KEY = 'home_statistics'


def send_verification_email(user: User, request) -> None:
    token = secrets.token_urlsafe(32)
    EmailVerificationToken.objects.update_or_create(
        user=user,
        defaults={'token': token},
    )
    verify_url = request.build_absolute_uri(
        reverse('mailing:verify_email', kwargs={'token': token})
    )
    send_mail(
        subject='Подтверждение регистрации',
        message=(
            f'Здравствуйте, {user.username}!\n\n'
            f'Для подтверждения email перейдите по ссылке:\n{verify_url}'
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


def get_home_statistics() -> dict:
    stats = cache.get(HOME_STATS_CACHE_KEY)
    if stats is not None:
        return stats

    now = timezone.now()
    total_mailings = Mailing.objects.count()
    active_mailings = Mailing.objects.filter(
        start_time__lte=now,
        end_time__gte=now,
        is_active=True,
    ).count()
    unique_recipients = Recipient.objects.count()

    stats = {
        'total_mailings': total_mailings,
        'active_mailings': active_mailings,
        'unique_recipients': unique_recipients,
    }
    cache.set(HOME_STATS_CACHE_KEY, stats, CACHE_TIMEOUT)
    return stats


def invalidate_statistics_cache() -> None:
    cache.delete(HOME_STATS_CACHE_KEY)
    for user in User.objects.values_list('id', flat=True):
        cache.delete(f'stats_user_{user}_manager_True')
        cache.delete(f'stats_user_{user}_manager_False')
