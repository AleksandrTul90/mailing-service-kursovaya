from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView, LogoutView
from django.core.cache import cache
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_control, cache_page
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from .forms import MailingForm, MessageForm, RecipientForm, UserRegisterForm
from .mixins import (
    ManagerRequiredMixin,
    MailingDetailMixin,
    OwnerEditMixin,
    OwnerOrManagerViewMixin,
    is_manager,
)
from .models import Mailing, MailingAttempt, Message, Recipient
from .services import MailingSendError, send_mailing
from .utils import (
    CACHE_TIMEOUT,
    get_home_statistics,
    invalidate_statistics_cache,
    send_verification_email,
)

# --- Главная ---


@method_decorator(cache_page(CACHE_TIMEOUT), name='dispatch')
@method_decorator(cache_control(public=True, max_age=CACHE_TIMEOUT), name='dispatch')
class HomeView(TemplateView):
    template_name = 'mailing/home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(get_home_statistics())
        return context


# --- Получатели ---


class RecipientListView(OwnerOrManagerViewMixin, ListView):
    model = Recipient
    template_name = 'mailing/recipient_list.html'
    context_object_name = 'recipients'


class RecipientDetailView(OwnerOrManagerViewMixin, DetailView):
    model = Recipient
    template_name = 'mailing/recipient_detail.html'


class RecipientCreateView(LoginRequiredMixin, CreateView):
    model = Recipient
    form_class = RecipientForm
    template_name = 'mailing/recipient_form.html'
    success_url = reverse_lazy('mailing:recipient_list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        messages.success(self.request, 'Получатель успешно создан.')
        return super().form_valid(form)


class RecipientUpdateView(OwnerEditMixin, UpdateView):
    model = Recipient
    form_class = RecipientForm
    template_name = 'mailing/recipient_form.html'
    success_url = reverse_lazy('mailing:recipient_list')

    def form_valid(self, form):
        messages.success(self.request, 'Получатель обновлён.')
        return super().form_valid(form)


class RecipientDeleteView(OwnerEditMixin, DeleteView):
    model = Recipient
    template_name = 'mailing/recipient_confirm_delete.html'
    success_url = reverse_lazy('mailing:recipient_list')

    def form_valid(self, form):
        messages.success(self.request, 'Получатель удалён.')
        return super().form_valid(form)


# --- Сообщения ---


class MessageListView(OwnerOrManagerViewMixin, ListView):
    model = Message
    template_name = 'mailing/message_list.html'
    context_object_name = 'messages_list'


class MessageDetailView(OwnerOrManagerViewMixin, DetailView):
    model = Message
    template_name = 'mailing/message_detail.html'


class MessageCreateView(LoginRequiredMixin, CreateView):
    model = Message
    form_class = MessageForm
    template_name = 'mailing/message_form.html'
    success_url = reverse_lazy('mailing:message_list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        messages.success(self.request, 'Сообщение создано.')
        return super().form_valid(form)


class MessageUpdateView(OwnerEditMixin, UpdateView):
    model = Message
    form_class = MessageForm
    template_name = 'mailing/message_form.html'
    success_url = reverse_lazy('mailing:message_list')

    def form_valid(self, form):
        messages.success(self.request, 'Сообщение обновлено.')
        return super().form_valid(form)


class MessageDeleteView(OwnerEditMixin, DeleteView):
    model = Message
    template_name = 'mailing/message_confirm_delete.html'
    success_url = reverse_lazy('mailing:message_list')

    def form_valid(self, form):
        messages.success(self.request, 'Сообщение удалено.')
        return super().form_valid(form)


# --- Рассылки ---


class MailingListView(OwnerOrManagerViewMixin, ListView):
    model = Mailing
    template_name = 'mailing/mailing_list.html'
    context_object_name = 'mailings'

    def get_queryset(self):
        qs = super().get_queryset()
        for mailing in qs:
            mailing.update_status()
        return qs


class MailingDetailView(MailingDetailMixin, DetailView):
    model = Mailing
    template_name = 'mailing/mailing_detail.html'


class MailingCreateView(LoginRequiredMixin, CreateView):
    model = Mailing
    form_class = MailingForm
    template_name = 'mailing/mailing_form.html'
    success_url = reverse_lazy('mailing:mailing_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.owner = self.request.user
        form.instance.status = Mailing.STATUS_CREATED
        messages.success(self.request, 'Рассылка создана.')
        invalidate_statistics_cache()
        return super().form_valid(form)


class MailingUpdateView(OwnerEditMixin, UpdateView):
    model = Mailing
    form_class = MailingForm
    template_name = 'mailing/mailing_form.html'
    success_url = reverse_lazy('mailing:mailing_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        messages.success(self.request, 'Рассылка обновлена.')
        invalidate_statistics_cache()
        return super().form_valid(form)


class MailingDeleteView(OwnerEditMixin, DeleteView):
    model = Mailing
    template_name = 'mailing/mailing_confirm_delete.html'
    success_url = reverse_lazy('mailing:mailing_list')

    def form_valid(self, form):
        messages.success(self.request, 'Рассылка удалена.')
        invalidate_statistics_cache()
        return super().form_valid(form)


@login_required
def mailing_send_view(request, pk):
    mailing = get_object_or_404(Mailing, pk=pk)
    if not is_manager(request.user) and mailing.owner != request.user:
        messages.error(request, 'Нет доступа к этой рассылке.')
        return redirect('mailing:mailing_list')

    try:
        result = send_mailing(mailing)
        messages.success(
            request,
            f'Рассылка отправлена: успешно — {result["success"]}, '
            f'ошибок — {result["failure"]} из {result["total"]}.',
        )
        invalidate_statistics_cache()
    except MailingSendError as exc:
        messages.error(request, str(exc))

    return redirect('mailing:mailing_detail', pk=pk)


@login_required
def statistics_view(request):
    user = request.user
    if is_manager(user):
        attempts_qs = MailingAttempt.objects.all()
        mailings_qs = Mailing.objects.all()
    else:
        attempts_qs = MailingAttempt.objects.filter(mailing__owner=user)
        mailings_qs = Mailing.objects.filter(owner=user)

    cache_key = f'stats_user_{user.id}_manager_{is_manager(user)}'
    stats = cache.get(cache_key)
    if stats is None:
        stats = {
            'success_count': attempts_qs.filter(
                status=MailingAttempt.STATUS_SUCCESS
            ).count(),
            'failure_count': attempts_qs.filter(
                status=MailingAttempt.STATUS_FAILURE
            ).count(),
            'total_attempts': attempts_qs.count(),
            'total_mailings': mailings_qs.count(),
            'sent_messages': attempts_qs.filter(
                status=MailingAttempt.STATUS_SUCCESS
            ).count(),
        }
        cache.set(cache_key, stats, CACHE_TIMEOUT)

    return render(request, 'mailing/statistics.html', stats)


# --- Аутентификация ---


class UserLoginView(LoginView):
    template_name = 'mailing/auth/login.html'
    redirect_authenticated_user = True


class UserLogoutView(LogoutView):
    next_page = reverse_lazy('mailing:home')


def register_view(request):
    if request.user.is_authenticated:
        return redirect('mailing:home')

    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_active = False
            user.save()
            send_verification_email(user, request)
            messages.success(
                request,
                'Регистрация успешна. Проверьте email для подтверждения аккаунта.',
            )
            return redirect('mailing:login')
    else:
        form = UserRegisterForm()

    return render(request, 'mailing/auth/register.html', {'form': form})


def verify_email_view(request, token):
    from .models import EmailVerificationToken

    verification = get_object_or_404(EmailVerificationToken, token=token)
    user = verification.user
    user.is_active = True
    user.save()
    verification.delete()
    messages.success(request, 'Email подтверждён. Теперь вы можете войти.')
    return redirect('mailing:login')


# --- Менеджер ---


class UserListView(ManagerRequiredMixin, LoginRequiredMixin, ListView):
    model = User
    template_name = 'mailing/manager/user_list.html'
    context_object_name = 'users'

    def get_queryset(self):
        return User.objects.annotate(
            mailing_count=Count('mailings'),
        ).order_by('username')


@login_required
def toggle_user_active(request, pk):
    if not is_manager(request.user):
        messages.error(request, 'Доступ только для менеджеров.')
        return redirect('mailing:home')

    user = get_object_or_404(User, pk=pk)
    if user == request.user:
        messages.error(request, 'Нельзя заблокировать самого себя.')
        return redirect('mailing:user_list')

    user.is_active = not user.is_active
    user.save()
    action = 'разблокирован' if user.is_active else 'заблокирован'
    messages.success(request, f'Пользователь {user.username} {action}.')
    return redirect('mailing:user_list')


@login_required
def toggle_mailing_active(request, pk):
    if not is_manager(request.user):
        messages.error(request, 'Доступ только для менеджеров.')
        return redirect('mailing:home')

    mailing = get_object_or_404(Mailing, pk=pk)
    mailing.is_active = not mailing.is_active
    mailing.save(update_fields=['is_active'])
    action = 'включена' if mailing.is_active else 'отключена'
    messages.success(request, f'Рассылка #{mailing.pk} {action}.')
    invalidate_statistics_cache()
    return redirect('mailing:mailing_detail', pk=pk)
