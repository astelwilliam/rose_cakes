"""Cloudinary storage that also accepts class videos (mp4/mov/webm)."""
from cloudinary_storage.storage import MediaCloudinaryStorage

VIDEO = ('.mp4', '.mov', '.webm', '.m4v')


class CakeMediaStorage(MediaCloudinaryStorage):
    def _get_resource_type(self, name):
        return 'video' if str(name).lower().endswith(VIDEO) else 'image'
