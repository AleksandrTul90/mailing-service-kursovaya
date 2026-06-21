from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand

from mailing.mixins import MANAGERS_GROUP
from mailing.models import Mailing, Message, Recipient


class Command(BaseCommand):
    help = 'Создаёт группу «Менеджеры» с необходимыми правами'

    def handle(self, *args, **options):
        group, created = Group.objects.get_or_create(name=MANAGERS_GROUP)

        mailing_ct = ContentType.objects.get_for_model(Mailing)
        recipient_ct = ContentType.objects.get_for_model(Recipient)
        message_ct = ContentType.objects.get_for_model(Message)

        permission_codenames = [
            ('view_all_mailings', mailing_ct),
            ('disable_mailing', mailing_ct),
            ('block_user', mailing_ct),
            ('view_all_users', mailing_ct),
            ('view_all_recipients', recipient_ct),
            ('view_all_messages', message_ct),
        ]

        permissions = []
        for codename, ct in permission_codenames:
            try:
                perm = Permission.objects.get(
                    codename=codename,
                    content_type=ct,
                )
                permissions.append(perm)
            except Permission.DoesNotExist:
                self.stdout.write(
                    self.style.WARNING(f'Право {codename} не найдено. Выполните migrate.')
                )

        group.permissions.set(permissions)

        action = 'создана' if created else 'обновлена'
        self.stdout.write(
            self.style.SUCCESS(
                f'Группа «{MANAGERS_GROUP}» {action}. Назначено прав: {len(permissions)}.'
            )
        )
