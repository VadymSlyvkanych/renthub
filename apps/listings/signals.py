"""Delete a photo's file when its row is deleted.

A signal and not ListingPhotoService: rows also disappear without the service
(cascade when a listing is deleted, admin). The file goes only after the
transaction commits, so a rolled-back delete keeps it.
"""

import os

from django.core.files.storage import Storage
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.listings.models import ListingPhoto


@receiver(post_delete, sender=ListingPhoto)
def delete_photo_file(sender, instance: ListingPhoto, **kwargs) -> None:
    if instance.image:
        storage, name = instance.image.storage, instance.image.name
        transaction.on_commit(lambda: _delete_file(storage, name))


def _delete_file(storage: Storage, name: str) -> None:
    storage.delete(name)
    # Photos live in a folder per listing (listings/<id>/). The storage removes
    # only the file, so drop the folder too once its last photo is gone.
    folder = os.path.dirname(name)
    if not folder:
        return
    try:
        path = storage.path(folder)
    except NotImplementedError:  # storage without local paths (e.g. S3): no folders
        return
    try:
        os.rmdir(path)  # succeeds only if the folder is empty
    except OSError:
        pass
