"""Cloudinary storage that also accepts class videos (mp4/mov/webm)."""
import os

from cloudinary_storage.storage import MediaCloudinaryStorage

VIDEO = ('.mp4', '.mov', '.webm', '.m4v')


class CakeMediaStorage(MediaCloudinaryStorage):
    def _get_resource_type(self, name):
        return 'video' if str(name).lower().endswith(VIDEO) else 'image'

    def _save(self, name, content):
        # Cloudinary returns names without the ending; keep it for videos, or they would be treated as photos.
        saved = super()._save(name, content)
        ext = os.path.splitext(name)[1].lower()
        return saved + ext if ext in VIDEO else saved

    def delete(self, name):
        import cloudinary.uploader
        kind = self._get_resource_type(name)
        public_id = os.path.splitext(name)[0] if kind == 'video' else name
        return cloudinary.uploader.destroy(public_id, invalidate=True, resource_type=kind)['result'] == 'ok'
