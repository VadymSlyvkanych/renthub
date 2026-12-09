"""Simple drawn pictures for demo listings (no real photos in the repository).

A module name starting with "_" is not a management command. The pictures go
through ListingPhotoService like real uploads, so the demo shows the real path.
"""

import random
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageDraw, ImageFont

from apps.listings.choices import PropertyType

WIDTH, HEIGHT = 960, 640
CAPTION = "RentHub demo photo"

WALLS = [(237, 230, 218), (222, 232, 226), (230, 226, 238), (241, 233, 222), (226, 233, 240)]
FACADES = [(214, 196, 168), (190, 120, 96), (236, 226, 204), (168, 182, 196), (222, 214, 190)]
ACCENTS = [(64, 112, 160), (176, 84, 72), (88, 136, 96), (200, 150, 60), (110, 90, 150)]


def demo_photos(seed: str, property_type: str, count: int) -> list[SimpleUploadedFile]:
    """`count` pictures for one listing: the outside first, then rooms."""
    rng = random.Random(seed)
    palette = {
        "wall": rng.choice(WALLS),
        "facade": rng.choice(FACADES),
        "accent": rng.choice(ACCENTS),
    }
    painters = [_outside, _living_room, _bedroom]
    return [
        _to_upload(painters[i % len(painters)](palette, property_type, rng), f"demo-{i}.jpg")
        for i in range(count)
    ]


def _to_upload(image: Image.Image, name: str) -> SimpleUploadedFile:
    buffer = BytesIO()
    draw = ImageDraw.Draw(image)
    draw.text(
        (20, HEIGHT - 40),
        CAPTION,
        fill=(255, 255, 255),
        font=_font(20),
        stroke_width=2,
        stroke_fill=(60, 60, 60),
    )
    image.save(buffer, "JPEG", quality=88)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def _font(size: int) -> ImageFont.ImageFont:
    return ImageFont.load_default(size=size)


def _sky(draw: ImageDraw.ImageDraw, top: int, bottom: int) -> None:
    for y in range(top, bottom):
        t = (y - top) / max(bottom - top, 1)
        draw.line([(0, y), (WIDTH, y)], fill=(int(120 + 100 * t), int(170 + 60 * t), 235))


def _outside(palette: dict, property_type: str, rng: random.Random) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    ground = int(HEIGHT * 0.8)
    _sky(draw, 0, ground)
    draw.rectangle([0, ground, WIDTH, HEIGHT], fill=(108, 150, 92))
    sun_x = rng.randint(80, WIDTH - 80)
    draw.ellipse([sun_x - 36, 50, sun_x + 36, 122], fill=(255, 224, 130))

    if property_type == PropertyType.HOUSE:
        left, right, top = 260, 700, 300
        draw.rectangle([left, top, right, ground], fill=palette["facade"])
        draw.polygon(
            [(left - 30, top), ((left + right) // 2, 150), (right + 30, top)],
            fill=palette["accent"],
        )
        floors, columns = 2, 3
    else:  # apartment building
        left, right, top = 220, 740, 110
        draw.rectangle([left, top, right, ground], fill=palette["facade"])
        draw.rectangle([left - 10, top - 18, right + 10, top], fill=palette["accent"])
        floors, columns = 5, 5

    door_w = 60
    door_x = (left + right) // 2 - door_w // 2
    draw.rectangle([door_x, ground - 110, door_x + door_w, ground], fill=palette["accent"])
    cell_w = (right - left) / columns
    cell_h = (ground - 130 - top) / floors
    for floor in range(floors):
        for column in range(columns):
            x = left + column * cell_w + cell_w * 0.25
            y = top + 25 + floor * cell_h
            lit = rng.random() < 0.3
            draw.rectangle(
                [x, y, x + cell_w * 0.5, y + cell_h * 0.6],
                fill=(255, 236, 170) if lit else (176, 210, 236),
                outline=(250, 250, 250),
                width=4,
            )
    return image


def _room(palette: dict) -> tuple[Image.Image, ImageDraw.ImageDraw, int]:
    image = Image.new("RGB", (WIDTH, HEIGHT), palette["wall"])
    draw = ImageDraw.Draw(image)
    floor = int(HEIGHT * 0.68)
    draw.rectangle([0, floor, WIDTH, HEIGHT], fill=(176, 136, 98))
    for x in range(0, WIDTH, 80):  # parquet
        draw.line([(x, floor), (x - 60, HEIGHT)], fill=(160, 122, 86), width=2)
    # window with sky
    draw.rectangle([600, 90, 860, 330], fill=(250, 250, 250))
    _window = Image.new("RGB", (236, 216))
    _sky(ImageDraw.Draw(_window), 0, 216)
    image.paste(_window, (612, 102))
    draw.line([(730, 102), (730, 318)], fill=(250, 250, 250), width=8)
    return image, draw, floor


def _living_room(palette: dict, property_type: str, rng: random.Random) -> Image.Image:
    image, draw, floor = _room(palette)
    accent = palette["accent"]
    # sofa
    draw.rounded_rectangle([90, floor - 150, 470, floor + 30], radius=24, fill=accent)
    draw.rounded_rectangle(
        [110, floor - 90, 450, floor + 10], radius=18, fill=tuple(min(c + 40, 255) for c in accent)
    )
    # picture on the wall and a lamp
    draw.rectangle([180, 120, 380, 260], fill=(250, 250, 250), outline=(90, 70, 50), width=8)
    draw.polygon([(200, 240), (270, 160), (330, 240)], fill=(120, 160, 120))
    draw.line([(530, floor + 20), (530, floor - 220)], fill=(70, 70, 70), width=6)
    draw.polygon(
        [(490, floor - 220), (570, floor - 220), (550, floor - 280), (510, floor - 280)],
        fill=(250, 230, 180),
    )
    # rug
    draw.ellipse([150, floor + 60, 650, floor + 170], fill=tuple(c // 2 + 100 for c in accent))
    return image


def _bedroom(palette: dict, property_type: str, rng: random.Random) -> Image.Image:
    image, draw, floor = _room(palette)
    accent = palette["accent"]
    # bed: headboard, mattress, blanket, pillows
    draw.rectangle([110, floor - 190, 520, floor - 60], fill=(120, 90, 64))
    draw.rectangle([90, floor - 80, 540, floor + 70], fill=(245, 245, 245))
    draw.rectangle([90, floor - 30, 540, floor + 70], fill=accent)
    draw.rounded_rectangle([130, floor - 120, 300, floor - 60], radius=14, fill=(255, 255, 255))
    draw.rounded_rectangle([330, floor - 120, 500, floor - 60], radius=14, fill=(255, 255, 255))
    # bedside table with a plant
    draw.rectangle([560, floor - 60, 660, floor + 50], fill=(150, 112, 80))
    draw.ellipse([585, floor - 140, 640, floor - 60], fill=(90, 150, 90))
    return image
