from io import BytesIO

import pytest
from PIL import Image

from app.services.images import ImageError, normalize_image


def make_image(size, mode="RGB"):
    image = Image.new(mode, size, "white" if mode == "RGB" else None)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_normalize_resizes_long_side():
    result = normalize_image(make_image((2000, 1000)), 2 * 1024 * 1024, 1024)
    with Image.open(BytesIO(result)) as image:
        assert image.format == "JPEG"
        assert max(image.size) == 1024


def test_rejects_invalid_format():
    with pytest.raises(ImageError) as error:
        normalize_image(b"not an image", 2 * 1024 * 1024, 1024)
    assert error.value.code == "invalid_photo"


def test_rejects_oversized_file():
    with pytest.raises(ImageError) as error:
        normalize_image(b"x" * 11, 10, 1024)
    assert error.value.code == "photo_too_large"


def test_rejects_empty_file():
    with pytest.raises(ImageError) as error:
        normalize_image(b"", 10, 1024)
    assert error.value.code == "photo_required"
