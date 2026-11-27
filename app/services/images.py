import base64
import warnings
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

Image.MAX_IMAGE_PIXELS = 20_000_000

ALLOWED_FORMATS = {"JPEG", "PNG"}


class ImageError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def normalize_image(data: bytes, max_bytes: int, max_side: int) -> bytes:
    if not data:
        raise ImageError("photo_required")
    if len(data) > max_bytes:
        raise ImageError("photo_too_large")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as probe:
                probe.verify()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ImageError("photo_too_large") from exc
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageError("invalid_photo") from exc

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as image:
                if image.format not in ALLOWED_FORMATS:
                    raise ImageError("invalid_photo")
                image = ImageOps.exif_transpose(image)
                image = _flatten_to_rgb(image)
                image.thumbnail((max_side, max_side), Image.LANCZOS)
                output = BytesIO()
                image.save(output, format="JPEG", quality=85, optimize=True)
                result = output.getvalue()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ImageError("photo_too_large") from exc
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageError("invalid_photo") from exc

    if len(result) > max_bytes:
        raise ImageError("photo_too_large")
    return result


def _flatten_to_rgb(image: Image.Image) -> Image.Image:
    if image.mode in {"RGBA", "LA"} or (
            image.mode == "P" and "transparency" in image.info
    ):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.split()[-1])
        return background
    return image.convert("RGB")


def to_base64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")
