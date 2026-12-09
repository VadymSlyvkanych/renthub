"""Delete a photo's file when its row is deleted.

A signal and not ListingPhotoService: rows also disappear without the service
(cascade when a listing is deleted, admin). The file goes only after the
transaction commits, so a rolled-back delete keeps it.
"""

from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.listings.models import ListingPhoto


@receiver(post_delete, sender=ListingPhoto)
def delete_photo_file(sender, instance: ListingPhoto, **kwargs) -> None:
    if instance.image:
        storage, name = instance.image.storage, instance.image.name
        transaction.on_commit(lambda: storage.delete(name))
