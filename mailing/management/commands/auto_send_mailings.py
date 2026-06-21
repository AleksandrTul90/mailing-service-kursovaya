from django.core.management.base import BaseCommand

from mailing.services import MailingSendError, get_auto_send_mailings, send_mailing
from mailing.utils import invalidate_statistics_cache


class Command(BaseCommand):
    help = (
        'Автоматически отправляет рассылки, у которых наступило время старта '
        'и ещё не было попыток отправки'
    )

    def handle(self, *args, **options):
        mailings = get_auto_send_mailings()
        if not mailings.exists():
            self.stdout.write('Нет рассылок для автоматической отправки.')
            return

        for mailing in mailings:
            mailing.update_status()
            try:
                result = send_mailing(mailing)
                self.stdout.write(
                    self.style.SUCCESS(
                        f'Рассылка #{mailing.pk}: успешно — {result["success"]}, '
                        f'ошибок — {result["failure"]}.'
                    )
                )
            except MailingSendError as exc:
                self.stdout.write(
                    self.style.ERROR(f'Рассылка #{mailing.pk}: {exc}')
                )

        invalidate_statistics_cache()
