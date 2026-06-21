from mailing.mixins import is_manager


def manager_context(request):
    return {
        'is_manager': is_manager(request.user) if request.user.is_authenticated else False,
    }
