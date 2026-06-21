from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404


MANAGERS_GROUP = 'Менеджеры'


def is_manager(user):
    return user.is_authenticated and user.groups.filter(name=MANAGERS_GROUP).exists()


class ManagerRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return is_manager(self.request.user)


class OwnerOrManagerViewMixin(LoginRequiredMixin):
    """Владелец — полный доступ; менеджер — только просмотр чужих объектов."""

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if is_manager(user):
            return qs
        return qs.filter(owner=user)

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        return super().dispatch(request, *args, **kwargs)


class OwnerEditMixin(OwnerOrManagerViewMixin):
    """Редактирование и удаление только владельцем."""

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if is_manager(self.request.user) and obj.owner != self.request.user:
            raise PermissionDenied('Менеджер не может редактировать чужие данные.')
        return obj


class MailingDetailMixin(OwnerOrManagerViewMixin):
    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        obj.update_status()
        return obj


def get_object_for_user(model, user, pk):
    if is_manager(user):
        return get_object_or_404(model, pk=pk)
    return get_object_or_404(model, pk=pk, owner=user)
