"""Turns an uploaded picture into a passport-size photo. It is never sent to an AI model."""

import io
import warnings

from PIL import Image, ImageOps

from app.errors import BadInput, UnsupportedFile

PHOTO_MM = (35, 45)  # the usual passport size, width by height
_PIXELS = (413, 531)  # 35 x 45 mm at 300 dots per inch
_SMALLEST_SIDE = 150  # anything smaller prints as a blur
_LARGEST_PIXELS = 50_000_000  # stops a tiny file that unpacks into a huge picture


def passport_photo(content: bytes) -> bytes:
    """Crop to 35 x 45 mm and return a new JPEG, without the camera's hidden data such as location."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)  # we check the size ourselves
            picture = Image.open(io.BytesIO(content), formats=("JPEG", "PNG", "WEBP"))
        if picture.width * picture.height > _LARGEST_PIXELS:
            raise BadInput("This picture has too many pixels. Please use a smaller one.", code="photo_too_large")
        picture = ImageOps.exif_transpose(picture)  # phones store the rotation separately
        picture = picture.convert("RGBA")
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise UnsupportedFile("Please upload the photo as a JPG, PNG or WEBP picture.") from error
    if min(picture.size) < _SMALLEST_SIDE:
        raise BadInput(f"This picture is too small. Each side needs at least {_SMALLEST_SIDE} pixels.", code="photo_too_small")
    page = Image.new("RGB", picture.size, "white")  # a see-through background becomes white, not black
    page.paste(picture, mask=picture.getchannel("A"))
    # Tall pictures are cut mostly from the bottom, because the face is near the top.
    photo = ImageOps.fit(page, _PIXELS, method=Image.Resampling.LANCZOS, centering=(0.5, 0.25))
    out = io.BytesIO()
    photo.save(out, "JPEG", quality=90, dpi=(300, 300))
    return out.getvalue()
