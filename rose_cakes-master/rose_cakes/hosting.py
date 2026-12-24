"""Endpoints for the free host: Telegram webhook and scheduled jobs (called by cron-job.org)."""
import hashlib
import hmac
import json

from django.conf import settings
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST


def _secret_ok(given):
    want = getattr(settings, 'HOOK_SECRET', '')
    return bool(want) and hmac.compare_digest(str(given or ''), want)


def telegram_secret():
    """Telegram only allows letters, numbers, _ and - in its secret, so send it a hash of HOOK_SECRET."""
    want = getattr(settings, 'HOOK_SECRET', '')
    return hashlib.sha256(want.encode()).hexdigest() if want else ''


@csrf_exempt
@require_POST
def telegram_webhook(request):
    want = telegram_secret()
    given = request.headers.get('X-Telegram-Bot-Api-Secret-Token', '')
    if not want or not hmac.compare_digest(given.encode(), want.encode()):
        return HttpResponseForbidden()
    try:
        update = json.loads(request.body.decode('utf-8'))
    except ValueError:
        return HttpResponse(status=400)
    from .telegram_updates import handle_update
    try:
        handle_update(update)
    except Exception:
        pass  # never make Telegram retry the same update forever
    return HttpResponse('ok')


@csrf_exempt
def daily_task(request):
    if not _secret_ok(request.headers.get('X-Task-Key') or request.GET.get('key')):
        return HttpResponseForbidden()
    from .telegram_updates import daily_job
    daily_job()
    return JsonResponse({'ok': True})


def ping(request):
    """Cheap page for the keep-awake ping."""
    return HttpResponse('ok', content_type='text/plain')
