from io import BytesIO
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.throttling import ScopedRateThrottle

from apps.listings.constants.photo_constants import PHOTO_MAX_PER_LISTING, PHOTO_MAX_SIDE
from apps.listings.models import ListingPhoto
from apps.listings.services import ListingPhotoService

pytestmark = pytest.mark.django_db

EXIF_ORIENTATION = 0x0112
EXIF_MAKE = 0x010F
ROTATED_90 = 6  # EXIF orientation: the camera was turned, the picture must be rotated


def photos_url(pk: int) -> str:
    return reverse("listings:photos", args=[pk])


def order_url(pk: int) -> str:
    return reverse("listings:photo-order", args=[pk])


def photo_url(pk: int, photo_id: int) -> str:
    return reverse("listings:photo-detail", args=[pk, photo_id])


def image_file(
    fmt: str = "JPEG", size=(400, 300), name: str = "photo.jpg", exif=None, mode="RGB"
) -> SimpleUploadedFile:
    buffer = BytesIO()
    image = Image.new(mode, size, (200, 120, 60) if mode == "RGB" else (200, 120, 60, 0))
    kwargs = {"exif": exif} if exif is not None else {}
    image.save(buffer, fmt, **kwargs)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def stored_path(photo: ListingPhoto) -> Path:
    return Path(django_settings.MEDIA_ROOT) / photo.image.name


@pytest.fixture
def owner_client(lessor, auth_client_factory):
    return auth_client_factory(lessor)


@pytest.fixture
def listing(lessor, listing_factory):
    return listing_factory(owner=lessor)


def _upload(client, listing_id, file=None):
    return client.post(photos_url(listing_id), {"image": file or image_file()}, format="multipart")


def _add_photos(listing, count):
    service = ListingPhotoService()
    return [service.add(listing, image_file()) for _ in range(count)]


# ---------- upload ----------


def test_owner_uploads_photo(owner_client, listing):
    response = _upload(owner_client, listing.id)

    assert response.status_code == status.HTTP_201_CREATED, response.data
    photo = ListingPhoto.objects.get()
    assert response.data == {"id": photo.id, "url": photo.image.url, "position": 0}
    assert photo.image.url.startswith(f"/media/listings/{listing.id}/")
    assert stored_path(photo).exists()


def test_client_file_name_is_not_used(owner_client, listing):
    _upload(owner_client, listing.id, image_file(name="../../etc/passwd.jpg"))

    name = ListingPhoto.objects.get().image.name
    assert "passwd" not in name
    assert name.endswith(".jpg")


@pytest.mark.parametrize("fmt", ["PNG", "WEBP"])
def test_png_and_webp_are_stored_as_jpeg(owner_client, listing, fmt):
    response = _upload(owner_client, listing.id, image_file(fmt, name=f"x.{fmt.lower()}"))

    assert response.status_code == status.HTTP_201_CREATED, response.data
    with Image.open(stored_path(ListingPhoto.objects.get())) as stored:
        assert stored.format == "JPEG"


def test_large_photo_is_downscaled(owner_client, listing):
    _upload(owner_client, listing.id, image_file(size=(3200, 1600)))

    with Image.open(stored_path(ListingPhoto.objects.get())) as stored:
        assert stored.size == (PHOTO_MAX_SIDE, PHOTO_MAX_SIDE // 2)


def test_metadata_is_removed_and_rotation_applied(owner_client, listing):
    exif = Image.Exif()
    exif[EXIF_MAKE] = "PhoneCam"
    exif[EXIF_ORIENTATION] = ROTATED_90

    _upload(owner_client, listing.id, image_file(size=(400, 200), exif=exif))

    with Image.open(stored_path(ListingPhoto.objects.get())) as stored:
        assert stored.size == (200, 400)  # turned upright
        assert dict(stored.getexif()) == {}  # no camera data, no GPS


def test_transparent_png_gets_white_background(owner_client, listing):
    _upload(owner_client, listing.id, image_file("PNG", mode="RGBA", name="logo.png"))

    with Image.open(stored_path(ListingPhoto.objects.get())) as stored:
        assert stored.getpixel((0, 0)) == pytest.approx((255, 255, 255), abs=3)


@pytest.mark.parametrize(
    "file",
    [
        SimpleUploadedFile("photo.jpg", b"not an image at all", content_type="image/jpeg"),
        image_file("GIF", name="anim.gif"),
        image_file("BMP", name="photo.jpg"),  # the name doesn't matter, the content does
    ],
)
def test_only_real_jpeg_png_webp_are_accepted(owner_client, listing, file):
    response = _upload(owner_client, listing.id, file)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "INVALID_PHOTO"
    assert not ListingPhoto.objects.exists()


def test_too_large_file_is_rejected(owner_client, listing, settings, monkeypatch):
    monkeypatch.setattr("apps.listings.services.listing_photo_service.PHOTO_MAX_BYTES", 1000)

    response = _upload(owner_client, listing.id, image_file(size=(800, 800)))

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "PHOTO_TOO_LARGE"


def test_too_many_pixels_are_rejected_before_decoding(owner_client, listing, monkeypatch):
    monkeypatch.setattr("apps.listings.services.listing_photo_service.PHOTO_MAX_PIXELS", 100 * 100)

    response = _upload(owner_client, listing.id, image_file(size=(101, 100)))

    assert response.data["error"] == "INVALID_PHOTO"


def test_missing_file_is_a_validation_error(owner_client, listing):
    response = owner_client.post(photos_url(listing.id), {}, format="multipart")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "image" in response.data["detail"]


def test_json_body_is_not_accepted(owner_client, listing):
    response = owner_client.post(photos_url(listing.id), {"image": "x"}, format="json")

    assert response.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE


def test_at_most_ten_photos(owner_client, listing):
    _add_photos(listing, PHOTO_MAX_PER_LISTING)

    response = _upload(owner_client, listing.id)

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.data["error"] == "TOO_MANY_PHOTOS"
    assert ListingPhoto.objects.count() == PHOTO_MAX_PER_LISTING


def test_new_photos_go_to_the_end(owner_client, listing):
    _add_photos(listing, 2)

    response = _upload(owner_client, listing.id)

    assert response.data["position"] == 2


# ---------- who may upload ----------


def test_other_lessor_cannot_upload(listing, user_factory, auth_client_factory):
    other = auth_client_factory(user_factory(roles=["LESSOR"]))

    response = _upload(other, listing.id)

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert not ListingPhoto.objects.exists()


def test_renter_cannot_upload(listing, renter, auth_client_factory):
    response = _upload(auth_client_factory(renter), listing.id)

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_anonymous_gets_401(api_client, listing):
    response = _upload(api_client, listing.id)

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_hidden_listing_of_another_owner_is_404(listing_factory, lessor, auth_client_factory):
    hidden = listing_factory(is_active=False)

    response = _upload(auth_client_factory(lessor), hidden.id)

    assert response.status_code == status.HTTP_404_NOT_FOUND


# ---------- delete ----------


def test_owner_deletes_photo_and_its_file(
    owner_client, listing, django_capture_on_commit_callbacks
):
    photo = _add_photos(listing, 1)[0]
    path = stored_path(photo)

    with django_capture_on_commit_callbacks(execute=True):
        response = owner_client.delete(photo_url(listing.id, photo.id))

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert not ListingPhoto.objects.exists()
    assert not path.exists()


def test_listing_folder_is_removed_with_its_last_photo(
    owner_client, listing, django_capture_on_commit_callbacks
):
    first, second = _add_photos(listing, 2)
    folder = stored_path(first).parent

    with django_capture_on_commit_callbacks(execute=True):
        owner_client.delete(photo_url(listing.id, first.id))
    assert folder.is_dir()  # the second photo is still there

    with django_capture_on_commit_callbacks(execute=True):
        owner_client.delete(photo_url(listing.id, second.id))
    assert not folder.exists()


def test_deleting_listing_removes_its_photo_folder(listing, django_capture_on_commit_callbacks):
    folder = stored_path(_add_photos(listing, 2)[0]).parent

    with django_capture_on_commit_callbacks(execute=True):
        listing.delete()

    assert not folder.exists()


def test_photo_of_another_listing_is_404(owner_client, listing, lessor, listing_factory):
    other_photo = _add_photos(listing_factory(owner=lessor), 1)[0]

    response = owner_client.delete(photo_url(listing.id, other_photo.id))

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.data["error"] == "PHOTO_NOT_FOUND"


def test_deleting_listing_deletes_photo_files(listing, django_capture_on_commit_callbacks):
    paths = [stored_path(photo) for photo in _add_photos(listing, 2)]

    with django_capture_on_commit_callbacks(execute=True):
        listing.delete()

    assert not any(path.exists() for path in paths)


# ---------- order ----------


def test_reorder_photos(owner_client, listing):
    first, second, third = _add_photos(listing, 3)

    response = owner_client.put(
        order_url(listing.id), {"photo_ids": [third.id, first.id, second.id]}
    )

    assert response.status_code == status.HTTP_200_OK, response.data
    assert [p["id"] for p in response.data] == [third.id, first.id, second.id]
    assert [p["position"] for p in response.data] == [0, 1, 2]


@pytest.mark.parametrize("ids", ["missing", "duplicate", "foreign"])
def test_order_must_list_every_photo_once(owner_client, listing, lessor, listing_factory, ids):
    first, second = _add_photos(listing, 2)
    foreign = _add_photos(listing_factory(owner=lessor), 1)[0]
    photo_ids = {
        "missing": [first.id],
        "duplicate": [first.id, first.id, second.id],
        "foreign": [first.id, second.id, foreign.id],
    }[ids]

    response = owner_client.put(order_url(listing.id), {"photo_ids": photo_ids})

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"] == "INVALID_PHOTO_ORDER"


# ---------- in listing responses ----------


def test_detail_shows_photos_in_order(api_client, listing):
    first, second = _add_photos(listing, 2)
    ListingPhotoService().reorder(listing, [second.id, first.id])

    response = api_client.get(reverse("listings:detail", args=[listing.id]))

    assert [p["id"] for p in response.data["photos"]] == [second.id, first.id]
    assert response.data["cover_url"] == second.image.url


def test_list_shows_cover_without_extra_queries(
    api_client, listing_factory, django_assert_num_queries
):
    for _ in range(3):
        _add_photos(listing_factory(), 2)
    listing_factory()  # without photos

    with django_assert_num_queries(2):  # count + page, however many photos
        response = api_client.get(reverse("listings:list"))

    covers = [item["cover_url"] for item in response.data["results"]]
    assert sum(url is not None for url in covers) == 3
    assert covers.count(None) == 1


def test_listing_without_photos(api_client, listing):
    response = api_client.get(reverse("listings:detail", args=[listing.id]))

    assert response.data["photos"] == []
    assert response.data["cover_url"] is None


def test_admin_shows_photos_read_only(client, user_factory, listing):
    _add_photos(listing, 1)
    client.force_login(user_factory(is_staff=True, is_superuser=True))

    response = client.get(reverse("admin:listings_listing_change", args=[listing.id]))

    assert response.status_code == 200
    assert b"/media/listings/" in response.content


def test_uploads_are_rate_limited_per_user(owner_client, listing, monkeypatch):
    # DRF reads the rates once at import: patch them for this test.
    monkeypatch.setitem(ScopedRateThrottle.THROTTLE_RATES, "photo_upload", "2/minute")

    statuses = [_upload(owner_client, listing.id).status_code for _ in range(3)]

    assert statuses == [status.HTTP_201_CREATED, status.HTTP_201_CREATED, 429]
