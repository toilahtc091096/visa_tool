"""Images ImmD wants in a fixed shape: the photo (JPEG, at least 1200x1600) and the signature (PNG 500x300)."""
from __future__ import annotations

import io

from PIL import Image, ImageOps

PHOTO_SIZE = (1200, 1600)
SIGNATURE_SIZE = (500, 300)


def _open(data: bytes) -> Image.Image:
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception as exc:
        raise ValueError(f"không đọc được ảnh ({exc.__class__.__name__})") from exc
    return ImageOps.exif_transpose(img)


def _flatten(img: Image.Image) -> Image.Image:
    """RGB on a white background (transparent parts become white)."""
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, "white")
        bg.paste(rgba, mask=rgba.split()[-1])
        return bg
    return img.convert("RGB")


def photo_jpeg(data: bytes) -> bytes:
    """Portrait photo -> JPEG 1200x1600 (3:4), cropped to the centre and resized as needed."""
    img = _flatten(_open(data))
    img = ImageOps.fit(img, PHOTO_SIZE, method=Image.LANCZOS, centering=(0.5, 0.4))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=92)
    return out.getvalue()


def signature_png(data: bytes) -> bytes:
    """Signature image -> PNG 500x300: ink trimmed, fitted with a margin, centred on white."""
    img = _flatten(_open(data))
    gray = ImageOps.grayscale(img)
    ink = gray.point(lambda p: 255 if p < 200 else 0)       # dark pixels = ink
    box = ink.getbbox()
    if not box:
        raise ValueError("ảnh chữ ký trống")
    crop = img.crop(box)
    margin = 20
    crop.thumbnail((SIGNATURE_SIZE[0] - 2 * margin, SIGNATURE_SIZE[1] - 2 * margin), Image.LANCZOS)
    canvas = Image.new("RGB", SIGNATURE_SIZE, "white")
    canvas.paste(crop, ((SIGNATURE_SIZE[0] - crop.width) // 2, (SIGNATURE_SIZE[1] - crop.height) // 2))
    out = io.BytesIO()
    canvas.save(out, "PNG", optimize=True)
    return out.getvalue()
