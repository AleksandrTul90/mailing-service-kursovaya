from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Recipient(models.Model):
    email = models.EmailField('Email', unique=True)
    full_name = models.CharField('Ф. И. О.', max_length=255)
    comment = models.TextField('Комментарий', blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='recipients',
        verbose_name='Владелец',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Получатель рассылки'
        verbose_name_plural = 'Получатели рассылки'
        ordering = ['full_name']
        permissions = [
            ('view_all_recipients', 'Просмотр всех получателей'),
        ]

    def __str__(self):
        return f'{self.full_name} ({self.email})'


class Message(models.Model):
    subject = models.CharField('Тема письма', max_length=255)
    body = models.TextField('Тело письма')
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='messages',
        verbose_name='Владелец',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Сообщение'
        verbose_name_plural = 'Сообщения'
        ordering = ['-created_at']
        permissions = [
            ('view_all_messages', 'Просмотр всех сообщений'),
        ]

    def __str__(self):
        return self.subject


class Mailing(models.Model):
    STATUS_CREATED = 'Создана'
    STATUS_STARTED = 'Запущена'
    STATUS_COMPLETED = 'Завершена'
    STATUS_CHOICES = [
        (STATUS_CREATED, 'Создана'),
        (STATUS_STARTED, 'Запущена'),
        (STATUS_COMPLETED, 'Завершена'),
    ]

    start_time = models.DateTimeField('Дата и время начала отправки')
    end_time = models.DateTimeField('Дата и время окончания отправки')
    status = models.CharField(
        'Статус',
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_CREATED,
    )
    message = models.ForeignKey(
        Message,
        on_delete=models.CASCADE,
        related_name='mailings',
        verbose_name='Сообщение',
    )
    recipients = models.ManyToManyField(
        Recipient,
        related_name='mailings',
        verbose_name='Получатели',
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='mailings',
        verbose_name='Владелец',
    )
    is_active = models.BooleanField('Активна', default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Рассылка'
        verbose_name_plural = 'Рассылки'
        ordering = ['-created_at']
        permissions = [
            ('view_all_mailings', 'Просмотр всех рассылок'),
            ('disable_mailing', 'Отключение рассылок'),
            ('block_user', 'Блокировка пользователей'),
            ('view_all_users', 'Просмотр всех пользователей'),
        ]

    def __str__(self):
        return f'Рассылка #{self.pk} — {self.message.subject}'

    def compute_status(self):
        now = timezone.now()
        if now < self.start_time:
            return self.STATUS_CREATED
        if self.start_time <= now <= self.end_time:
            return self.STATUS_STARTED
        return self.STATUS_COMPLETED

    def update_status(self):
        new_status = self.compute_status()
        if self.status != new_status:
            self.status = new_status
            self.save(update_fields=['status'])

    def clean(self):
        errors = {}
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            errors['end_time'] = 'Дата окончания должна быть позже даты начала.'
        if self.pk is None and self.start_time and self.start_time < timezone.now():
            errors['start_time'] = 'Дата начала не может быть в прошлом.'
        if errors:
            raise ValidationError(errors)

    def is_in_send_window(self):
        now = timezone.now()
        return self.start_time <= now <= self.end_time


class MailingAttempt(models.Model):
    STATUS_SUCCESS = 'Успешно'
    STATUS_FAILURE = 'Не успешно'
    STATUS_CHOICES = [
        (STATUS_SUCCESS, 'Успешно'),
        (STATUS_FAILURE, 'Не успешно'),
    ]

    attempt_time = models.DateTimeField('Дата и время попытки', auto_now_add=True)
    status = models.CharField('Статус', max_length=20, choices=STATUS_CHOICES)
    server_response = models.TextField('Ответ почтового сервера', blank=True)
    mailing = models.ForeignKey(
        Mailing,
        on_delete=models.CASCADE,
        related_name='attempts',
        verbose_name='Рассылка',
    )
    recipient = models.ForeignKey(
        Recipient,
        on_delete=models.CASCADE,
        related_name='attempts',
        verbose_name='Получатель',
    )

    class Meta:
        verbose_name = 'Попытка рассылки'
        verbose_name_plural = 'Попытки рассылок'
        ordering = ['-attempt_time']

    def __str__(self):
        return f'{self.mailing_id} → {self.recipient.email} ({self.status})'


class EmailVerificationToken(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='email_verification',
    )
    token = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Токен подтверждения email'
        verbose_name_plural = 'Токены подтверждения email'
