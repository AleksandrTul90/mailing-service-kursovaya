from django.core.mail import send_mail
from django.utils import timezone

from .models import Mailing, MailingAttempt


class MailingSendError(Exception):
    pass


def send_mailing(mailing: Mailing) -> dict:
    """Отправляет рассылку всем получателям. Возвращает статистику."""
    mailing.update_status()

    if not mailing.is_active:
        raise MailingSendError('Рассылка отключена менеджером.')

    if not mailing.is_in_send_window():
        raise MailingSendError(
            'Отправка разрешена только в период с '
            f'{mailing.start_time:%d.%m.%Y %H:%M} по '
            f'{mailing.end_time:%d.%m.%Y %H:%M}.'
        )

    recipients = list(mailing.recipients.all())
    if not recipients:
        raise MailingSendError('У рассылки нет получателей.')

    message = mailing.message
    attempts_to_create = []
    success_count = 0
    failure_count = 0
    now = timezone.now()

    for recipient in recipients:
        try:
            send_mail(
                subject=message.subject,
                message=message.body,
                from_email=None,
                recipient_list=[recipient.email],
                fail_silently=False,
            )
            attempts_to_create.append(
                MailingAttempt(
                    mailing=mailing,
                    recipient=recipient,
                    status=MailingAttempt.STATUS_SUCCESS,
                    server_response='Письмо успешно отправлено.',
                    attempt_time=now,
                )
            )
            success_count += 1
        except Exception as exc:
            attempts_to_create.append(
                MailingAttempt(
                    mailing=mailing,
                    recipient=recipient,
                    status=MailingAttempt.STATUS_FAILURE,
                    server_response=str(exc),
                    attempt_time=now,
                )
            )
            failure_count += 1

    MailingAttempt.objects.bulk_create(attempts_to_create)

    return {
        'success': success_count,
        'failure': failure_count,
        'total': len(recipients),
    }


def get_auto_send_mailings():
    """Рассылки, готовые к автоматической отправке при наступлении start_time."""
    from django.db.models import Count

    now = timezone.now()
    return (
        Mailing.objects.filter(
            is_active=True,
            start_time__lte=now,
            end_time__gte=now,
        )
        .annotate(attempt_count=Count('attempts'))
        .filter(attempt_count=0)
    )
