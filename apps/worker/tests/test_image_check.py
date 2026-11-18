import pytest

from app.image_check import ImageRejectedError, check_image, detect_format
from tests.conftest import image_bytes


@pytest.mark.parametrize("image_format", ["PNG", "JPEG", "WEBP"])
def test_accepts_supported_formats(image_format: str) -> None:
    checked = check_image(image_bytes(800, 600, image_format))
    assert (checked.format, checked.width, checked.height) == (image_format, 800, 600)


def test_normalizes_wide_images_to_1920_pixels() -> None:
    checked = check_image(image_bytes(3840, 2000))
    assert (checked.normalized_width, checked.normalized_height) == (1920, 1000)


def test_rejects_unknown_magic_bytes() -> None:
    with pytest.raises(ImageRejectedError) as error:
        check_image(b"%PDF-1.7 not an image")
    assert error.value.code == "invalid_image"


def test_rejects_renamed_file_with_wrong_content() -> None:
    corrupted = image_bytes(100, 100)[:40]
    with pytest.raises(ImageRejectedError) as error:
        check_image(corrupted)
    assert error.value.code == "invalid_image"


def test_rejects_too_tall_page() -> None:
    with pytest.raises(ImageRejectedError) as error:
        check_image(image_bytes(100, 6001))
    assert error.value.code == "image_too_large"


def test_rejects_decompression_bomb_before_decoding() -> None:
    # Fichier minuscule qui annonce 10 000 × 10 000 pixels : refusé sur ses dimensions seules.
    bomb = image_bytes(10_000, 10_000)
    with pytest.raises(ImageRejectedError) as error:
        check_image(bomb)
    assert error.value.code == "image_too_large"


def test_detect_format_reads_webp_header() -> None:
    assert detect_format(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "WEBP"
    assert detect_format(b"GIF89a") is None
