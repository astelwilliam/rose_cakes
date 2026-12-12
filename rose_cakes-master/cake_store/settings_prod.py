"""Production settings: the live site. Everything secret or site-specific comes from the environment."""
import os

from django.core.exceptions import ImproperlyConfigured

os.environ.setdefault('DJANGO_DEBUG', 'false')

from .settings_rebuild import *  # noqa: E402,F403

if DEBUG:  # noqa: F405
    raise ImproperlyConfigured('settings_prod must run with DJANGO_DEBUG=false.')

# No "Development preview" banner and no sample cakes on the live site.
ISOLATED_REBUILD = False

SITE_DOMAIN = os.environ.get('SITE_DOMAIN', '').strip()
if not SITE_DOMAIN:
    raise ImproperlyConfigured('Set SITE_DOMAIN, e.g. rosecakes.in')
ALLOWED_HOSTS = [SITE_DOMAIN, f'www.{SITE_DOMAIN}']
CSRF_TRUSTED_ORIGINS = [f'https://{SITE_DOMAIN}', f'https://www.{SITE_DOMAIN}']

# HTTPS is handled by the Caddy proxy in front of Django.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'
# HSTS for subdomains / browser preload list: turn on only once every subdomain is HTTPS for good.
SILENCED_SYSTEM_CHECKS = ['security.W005', 'security.W021']

# Caddy serves these folders directly.
STATIC_ROOT = '/app/staticfiles'
MEDIA_ROOT = '/app/media'

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': 'WARNING'},
}

# Behind Caddy: the real visitor IP is in X-Forwarded-For (used by the login lockout).
TRUST_X_FORWARDED_FOR = True
if ADMIN_PATH in ('admin/', 'store-admin/') or len(ADMIN_PATH) < 9:
    raise ImproperlyConfigured('Set DJANGO_ADMIN_PATH to a hard-to-guess address (8+ characters), not "admin".')
