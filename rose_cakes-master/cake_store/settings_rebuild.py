"""Isolated local rebuild settings; not production configuration."""
from .settings import *  # noqa: F403
import os
ISOLATED_REBUILD = True

if os.environ.get('DATABASE_URL'):
    # Hosted database (e.g. Neon): postgresql://user:pass@host/dbname?sslmode=require
    from urllib.parse import parse_qsl, unquote, urlparse
    _u = urlparse(os.environ['DATABASE_URL'])
    DATABASES = {'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': _u.path.lstrip('/'), 'USER': unquote(_u.username or ''), 'PASSWORD': unquote(_u.password or ''),
        'HOST': _u.hostname, 'PORT': str(_u.port or 5432),
        'OPTIONS': dict(parse_qsl(_u.query)) or {'sslmode': 'require'},
        'CONN_MAX_AGE': 60, 'CONN_HEALTH_CHECKS': True,
    }}
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.environ['POSTGRES_DB'],
            'USER': os.environ['POSTGRES_USER'],
            'PASSWORD': os.environ['POSTGRES_PASSWORD'],
            'HOST': os.environ.get('POSTGRES_HOST', 'db'),
            'PORT': '5432',
        }
    }

TIME_ZONE = 'Asia/Kolkata'
TELEGRAM_BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '')
TELEGRAM_CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID', '')
HOOK_SECRET = os.environ.get('HOOK_SECRET', '')
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')
GEMINI_MODEL = os.environ.get('GEMINI_MODEL', 'gemini-flash-lite-latest')
