"""Upload validation, original preservation, and privacy-safe derivatives (SPEC §24, §45).

* Files are identified by their *content*, never by name or browser-supplied type. Only common
  photo formats and PDF are accepted; SVG and anything else is refused.
* Originals are stored byte-for-byte under a random name, never served from a public path.
* Images get a display copy and a thumbnail, re-encoded as JPEG with all embedded metadata
  (EXIF, GPS location, camera serial numbers) dropped. Members are served these copies.
"""

import hashlib
import io
import uuid
import warnings
from dataclasses import dataclass

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

Image.MAX_IMAGE_PIXELS = 60_000_000  # refuse decompression bombs (~60 megapixels)

IMAGE_FORMATS = {
    "JPEG": ("image/jpeg", ".jpg"),
    "MPO": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "GIF": ("image/gif", ".gif"),
    "WEBP": ("image/webp", ".webp"),
    "TIFF": ("image/tiff", ".tif"),
}
PDF = ("application/pdf", ".pdf")
DISPLAY_SIZE = 2000
THUMB_SIZE = 480
ACCEPT_ATTR = "image/jpeg,image/png,image/gif,image/webp,image/tiff,application/pdf"


class UploadError(ValueError):
    pass


@dataclass
class Processed:
    original: ContentFile
    original_name: str
    content_type: str
    size: int
    sha256: str
    width: int | None = None
    height: int | None = None
    display: ContentFile | None = None
    thumbnail: ContentFile | None = None


def max_bytes() -> int:
    return getattr(settings, "MAX_UPLOAD_BYTES", 25 * 1024 * 1024)


def _jpeg(img: Image.Image, size: int) -> bytes:
    copy = img.copy()
    copy.thumbnail((size, size), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    copy.save(out, "JPEG", quality=85, optimize=True)  # no exif= → metadata dropped
    return out.getvalue()


def _flatten(img: Image.Image) -> Image.Image:
    img = ImageOps.exif_transpose(img)  # honour camera rotation before discarding EXIF
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.getchannel("A"))
        return background
    return img.convert("RGB")


def process_upload(uploaded) -> Processed:
    size = uploaded.size
    if size == 0:
        raise UploadError("That file is empty.")
    if size > max_bytes():
        raise UploadError(
            f"That file is too large. The limit is {max_bytes() // (1024 * 1024)} MB."
        )
    data = uploaded.read()
    digest = hashlib.sha256(data).hexdigest()
    token = uuid.uuid4().hex
    display_name = (getattr(uploaded, "name", "") or "upload")[-200:]

    if data[:5] == b"%PDF-":
        content_type, ext = PDF
        return Processed(
            ContentFile(data, name=f"{token}{ext}"), display_name, content_type, size, digest
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            probe = Image.open(io.BytesIO(data))
            fmt = probe.format
            probe.verify()
            img = Image.open(io.BytesIO(data))
            img.load()
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        SyntaxError,
    ) as exc:
        raise UploadError(
            "That file isn't a photo or PDF we can accept. Please use JPEG, PNG, "
            "GIF, WebP, TIFF or PDF."
        ) from exc
    if fmt not in IMAGE_FORMATS:
        raise UploadError("Please use a JPEG, PNG, GIF, WebP or TIFF photo, or a PDF.")
    content_type, ext = IMAGE_FORMATS[fmt]
    flat = _flatten(img)
    return Processed(
        original=ContentFile(data, name=f"{token}{ext}"),
        original_name=display_name,
        content_type=content_type,
        size=size,
        sha256=digest,
        width=flat.width,
        height=flat.height,
        display=ContentFile(_jpeg(flat, DISPLAY_SIZE), name=f"{token}-display.jpg"),
        thumbnail=ContentFile(_jpeg(flat, THUMB_SIZE), name=f"{token}-thumb.jpg"),
    )
