import hashlib
import json
from unittest import mock

from django.test import TestCase, override_settings

SECRET = 'x+/=' * 8  # like Render's: has symbols Telegram refuses
TG_SECRET = hashlib.sha256(SECRET.encode()).hexdigest()


@override_settings(HOOK_SECRET=SECRET, TELEGRAM_BOT_TOKEN='t', TELEGRAM_CHAT_ID='42')
class HostingTests(TestCase):
    def post_update(self, update, key=TG_SECRET):
        return self.client.post('/hooks/telegram/', json.dumps(update), content_type='application/json',
                                HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=key)

    def test_webhook_needs_secret(self):
        with mock.patch('rose_cakes.telegram_updates.handle_update') as h:
            self.assertEqual(self.post_update({'update_id': 1}, key='wrong').status_code, 403)
            self.assertEqual(self.post_update({'update_id': 1}, key='').status_code, 403)
        h.assert_not_called()

    def test_webhook_runs_update(self):
        with mock.patch('rose_cakes.telegram_updates.handle_update') as h:
            r = self.post_update({'update_id': 1, 'message': {'text': '/today'}})
        self.assertEqual(r.status_code, 200)
        h.assert_called_once()

    def test_webhook_error_still_200(self):
        with mock.patch('rose_cakes.telegram_updates.handle_update', side_effect=RuntimeError):
            self.assertEqual(self.post_update({'update_id': 1}).status_code, 200)

    def test_webhook_get_not_allowed(self):
        self.assertEqual(self.client.get('/hooks/telegram/').status_code, 405)

    def test_today_command_via_webhook(self):
        with mock.patch('rose_cakes.telegram_alerts.call') as call:
            self.post_update({'update_id': 2, 'message': {'chat': {'id': 42}, 'text': '/today'}})
        self.assertIn('Good morning', call.call_args[0][1]['text'])

    def test_daily_needs_key(self):
        self.assertEqual(self.client.get('/hooks/daily/?key=nope').status_code, 403)

    def test_daily_sends_summary(self):
        with mock.patch('rose_cakes.telegram_alerts.call') as call:
            r = self.client.get('/hooks/daily/', HTTP_X_TASK_KEY=SECRET)
        self.assertEqual(r.status_code, 200)
        self.assertIn('Good morning', call.call_args[0][1]['text'])

    @override_settings(HOOK_SECRET='')
    def test_no_secret_means_closed(self):
        self.assertEqual(self.client.get('/hooks/daily/?key=').status_code, 403)

    def test_ping(self):
        self.assertContains(self.client.get('/healthz/'), 'ok')


class CloudinaryVideoTests(TestCase):
    """No network: Cloudinary's upload and delete calls are faked."""
    def setUp(self):
        with mock.patch.dict('os.environ', {'CLOUDINARY_URL': 'cloudinary://1:x@demo'}):
            from .media_storage import CakeMediaStorage
        self.s = CakeMediaStorage()

    def save(self, name, public_id):
        from django.core.files.base import ContentFile
        with mock.patch('cloudinary.uploader.upload', return_value={'public_id': public_id}) as up:
            return self.s.save(name, ContentFile(b'x')), up.call_args.kwargs['resource_type']

    def test_video_keeps_ending(self):
        name, kind = self.save('classes/media/a.mp4', 'media/classes/media/a_x1')
        self.assertEqual((name, kind), ('media/classes/media/a_x1.mp4', 'video'))
        self.assertIn('/video/upload/', self.s.url(name))

    def test_photo_is_image(self):
        name, kind = self.save('cakes/a.jpg', 'media/cakes/a_x1')
        self.assertEqual((name, kind), ('media/cakes/a_x1', 'image'))
        self.assertIn('/image/upload/', self.s.url(name))

    def test_delete_video_uses_plain_id(self):
        with mock.patch('cloudinary.uploader.destroy', return_value={'result': 'ok'}) as d:
            self.assertTrue(self.s.delete('media/classes/media/a_x1.mp4'))
        d.assert_called_once_with('media/classes/media/a_x1', invalidate=True, resource_type='video')
