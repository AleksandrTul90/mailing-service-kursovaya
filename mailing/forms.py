from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Mailing, Message, Recipient


class RecipientForm(forms.ModelForm):
    full_name_input = forms.CharField(
        label='Ф. И. О. (одной строкой через пробел)',
        required=False,
        help_text='Например: Иванов Иван Иванович',
    )
    first_name = forms.CharField(label='Имя', required=False)
    last_name = forms.CharField(label='Фамилия', required=False)
    patronymic = forms.CharField(label='Отчество', required=False)

    class Meta:
        model = Recipient
        fields = ['email', 'comment']
        labels = {
            'email': 'Email',
            'comment': 'Комментарий',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.full_name:
            parts = self.instance.full_name.split()
            if len(parts) >= 1:
                self.fields['last_name'].initial = parts[0]
            if len(parts) >= 2:
                self.fields['first_name'].initial = parts[1]
            if len(parts) >= 3:
                self.fields['patronymic'].initial = ' '.join(parts[2:])

    def clean(self):
        cleaned = super().clean()
        full_name_input = cleaned.get('full_name_input', '').strip()
        first_name = cleaned.get('first_name', '').strip()
        last_name = cleaned.get('last_name', '').strip()
        patronymic = cleaned.get('patronymic', '').strip()

        if full_name_input:
            cleaned['full_name'] = full_name_input
        elif last_name or first_name:
            parts = [p for p in [last_name, first_name, patronymic] if p]
            cleaned['full_name'] = ' '.join(parts)
        elif self.instance and self.instance.pk:
            cleaned['full_name'] = self.instance.full_name
        else:
            raise ValidationError('Укажите Ф. И. О. одной строкой или в отдельных полях.')

        return cleaned

    def save(self, commit=True):
        self.instance.full_name = self.cleaned_data['full_name']
        return super().save(commit=commit)


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ['subject', 'body']
        labels = {
            'subject': 'Тема письма',
            'body': 'Тело письма',
        }
        widgets = {
            'body': forms.Textarea(attrs={'rows': 6}),
        }


class MailingForm(forms.ModelForm):
    class Meta:
        model = Mailing
        fields = ['start_time', 'end_time', 'message', 'recipients']
        labels = {
            'start_time': 'Дата и время начала',
            'end_time': 'Дата и время окончания',
            'message': 'Сообщение',
            'recipients': 'Получатели',
        }
        widgets = {
            'start_time': forms.DateTimeInput(
                attrs={'type': 'datetime-local'},
                format='%Y-%m-%dT%H:%M',
            ),
            'end_time': forms.DateTimeInput(
                attrs={'type': 'datetime-local'},
                format='%Y-%m-%dT%H:%M',
            ),
            'recipients': forms.CheckboxSelectMultiple(),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user:
            self.fields['message'].queryset = Message.objects.filter(owner=user)
            self.fields['recipients'].queryset = Recipient.objects.filter(owner=user)

    def clean_start_time(self):
        start_time = self.cleaned_data['start_time']
        if self.instance.pk is None and start_time < timezone.now():
            raise ValidationError('Дата начала не может быть в прошлом.')
        return start_time

    def clean(self):
        cleaned = super().clean()
        start_time = cleaned.get('start_time')
        end_time = cleaned.get('end_time')
        if start_time and end_time and start_time >= end_time:
            raise ValidationError('Дата начала должна быть раньше даты окончания.')
        return cleaned


class UserRegisterForm(UserCreationForm):
    email = forms.EmailField(label='Email', required=True)

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2')

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email=email).exists():
            raise ValidationError('Пользователь с таким email уже существует.')
        return email
