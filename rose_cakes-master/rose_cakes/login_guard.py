"""Lock a login for 15 minutes after too many wrong passwords.

Counts failures per username and per IP address in the cache. Works for the
site login, the admin login and the store admin, because all use authenticate().
"""
from django.conf import settings
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.dispatch import receiver

USER_LIMIT = 5
IP_LIMIT = 20
WINDOW = 15 * 60


def client_ip(request):
    if request is None:
        return ''
    if getattr(settings, 'TRUST_X_FORWARDED_FOR', False):
        forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
        if forwarded:
            return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '')


def _keys(request, username):
    name = (username or '').strip().lower()
    return f'login-fail:user:{name}', f'login-fail:ip:{client_ip(request)}'


def is_locked(request, username):
    user_key, ip_key = _keys(request, username)
    return cache.get(user_key, 0) >= USER_LIMIT or cache.get(ip_key, 0) >= IP_LIMIT


class GuardedBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            username = kwargs.get('email') or kwargs.get(self._username_field())
        if is_locked(request, username):
            raise PermissionDenied('Too many failed logins. Try again in 15 minutes.')
        return super().authenticate(request, username=username, password=password, **kwargs)

    @staticmethod
    def _username_field():
        from django.contrib.auth import get_user_model
        return get_user_model().USERNAME_FIELD


def _bump(key):
    if cache.add(key, 1, WINDOW):
        return
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, WINDOW)


@receiver(user_login_failed)
def record_failure(sender, credentials, request=None, **kwargs):
    for key in _keys(request, credentials.get('username')):
        _bump(key)


@receiver(user_logged_in)
def clear_failures(sender, request, user, **kwargs):
    cache.delete(_keys(request, user.get_username())[0])
