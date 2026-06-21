# Сервис управления рассылками

Веб-приложение на Django для управления email-рассылками, клиентами и статистикой (курсовая работа).

## Установка

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py create_managers_group
python manage.py createsuperuser
python manage.py runserver
```

## Management-команды

```bash
python manage.py run_mailing --id 1
python manage.py create_managers_group
python manage.py auto_send_mailings
```

## Назначение менеджера

```python
from django.contrib.auth.models import User, Group
user = User.objects.get(username='manager')
user.groups.add(Group.objects.get(name='Менеджеры'))
```
