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
if os.environ.get('RENDER_EXTERNAL_HOSTNAME'):
    ALLOWED_HOSTS.append(os.environ['RENDER_EXTERNAL_HOSTNAME'])
CSRF_TRUSTED_ORIGINS = [f'https://{SITE_DOMAIN}', f'https://www.{SITE_DOMAIN}']

# HTTPS is handled by the proxy in front of Django (Render, or Caddy on a VPS).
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

# Static files: served by WhiteNoise from inside Django (works on any host).
STATIC_ROOT = BASE_DIR / 'staticfiles'  # noqa: F405
MIDDLEWARE.insert(MIDDLEWARE.index('django.middleware.security.SecurityMiddleware') + 1,  # noqa: F405
                  'whitenoise.middleware.WhiteNoiseMiddleware')
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}
MEDIA_ROOT = os.environ.get('MEDIA_ROOT', '/app/media')
# Uploaded photos: Cloudinary when CLOUDINARY_URL is set (free hosts forget local files on restart).
# Cloudinary's copy button includes "CLOUDINARY_URL=" in the text; accept the value with or without it.
_cloud = os.environ.get('CLOUDINARY_URL', '').strip().removeprefix('CLOUDINARY_URL=').strip(' "\'')
if _cloud:
    os.environ['CLOUDINARY_URL'] = _cloud
    STORAGES['default'] = {'BACKEND': 'rose_cakes.media_storage.CakeMediaStorage'}
elif os.environ.get('RENDER'):
    raise ImproperlyConfigured('On Render, set CLOUDINARY_URL so uploaded photos are kept.')
if not HOOK_SECRET or len(HOOK_SECRET) < 24:  # noqa: F405
    raise ImproperlyConfigured('Set HOOK_SECRET (24+ random characters) for the Telegram webhook and daily job.')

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

# No mail account is set up, and the free host blocks SMTP: trying to send would hang checkout.
# Orders are handled on Telegram and WhatsApp. Set EMAIL_BACKEND to turn email on later.
EMAIL_BACKEND = os.environ.get('EMAIL_BACKEND') or 'django.core.mail.backends.dummy.EmailBackend'
EMAIL_TIMEOUT = 5
