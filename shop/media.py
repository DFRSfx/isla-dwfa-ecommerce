"""
Pipeline de imagens de produto · product image pipeline.

PT: valida o upload do gestor (JPEG/PNG, tamanho e dimensões máximas), guarda o original
e gera duas derivadas WebP lossy: 1200 px para o detalhe e 400 px para a grelha. Fica fora
de Product.save() para que gravar um produto nunca dispare reprocessamento de imagens.
EN: validates the gestor's upload (JPEG/PNG, max size and dimensions), stores the original
and generates two lossy WebP derivatives: 1200 px for the detail page and 400 px for the
grid. Kept out of Product.save() so saving a product never re-encodes images.
"""

from io import BytesIO
from pathlib import PurePath
from uuid import uuid4

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.exceptions import ValidationError

from .models import Product

ALLOWED_FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
# Limite de píxeis antes de descodificar: trava "decompression bombs" (≈ 40 MP)
# Pixel cap checked before decoding: stops decompression bombs (≈ 40 MP)
MAX_PIXELS = 40_000_000
DETAIL_BOX = (1200, 1200)
THUMB_BOX = (400, 400)
WEBP_OPTIONS = {"format": "WEBP", "quality": 85, "method": 6}

IMAGE_FIELDS = ("image", "image_webp", "image_thumb")


def _invalid(message: str) -> ValidationError:
    return ValidationError({"image": [message]})


def validate_upload(upload: UploadedFile) -> str:
    """Valida tipo, tamanho e dimensões; devolve a extensão canónica · returns the extension."""
    if upload.size is None or upload.size > MAX_UPLOAD_BYTES:
        raise _invalid(f"Image must be at most {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
    try:
        with Image.open(upload) as probe:
            fmt = probe.format
            width, height = probe.size
            probe.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise _invalid("Upload a valid JPEG, PNG, or WebP image.") from None
    finally:
        upload.seek(0)
    if fmt not in ALLOWED_FORMATS:
        raise _invalid("Only JPEG, PNG, and WebP images are accepted.")
    if width * height > MAX_PIXELS:
        raise _invalid(f"Image is too large ({width}x{height}); max {MAX_PIXELS:,} pixels.")
    return ALLOWED_FORMATS[fmt]


def encode_webp(source: Image.Image, box: tuple[int, int]) -> bytes:
    """
    Redimensiona para caber em `box` (mantém proporção, nunca amplia) e codifica WebP lossy;
    preserva a transparência dos PNG · fits inside `box` (keeps aspect, never upscales) and
    encodes lossy WebP, keeping PNG transparency.
    """
    image = ImageOps.exif_transpose(source)
    has_alpha = image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info)
    image = image.convert("RGBA" if has_alpha else "RGB")
    image.thumbnail(box, Image.Resampling.LANCZOS)
    buffer = BytesIO()
    image.save(buffer, **WEBP_OPTIONS)
    return buffer.getvalue()


def _delete_files(names: list[str], storage) -> None:
    for name in names:
        if name:
            storage.delete(name)


def set_product_image(product: Product, upload: UploadedFile) -> Product:
    """
    Guarda o original e as derivadas WebP; os ficheiros anteriores só são apagados depois
    do commit · stores the original and the WebP derivatives; previous files are deleted
    only after the transaction commits.
    """
    extension = validate_upload(upload)
    with Image.open(upload) as source:
        source.load()
        detail = encode_webp(source, DETAIL_BOX)
        thumb = encode_webp(source, THUMB_BOX)
    upload.seek(0)

    storage = product.image.storage
    previous = [getattr(product, field).name for field in IMAGE_FIELDS]
    stem = f"{PurePath(product.slug or 'product').name}-{uuid4().hex[:8]}"

    product.image.save(f"{stem}{extension}", upload, save=False)
    product.image_webp.save(f"{stem}.webp", ContentFile(detail), save=False)
    product.image_thumb.save(f"{stem}.webp", ContentFile(thumb), save=False)
    written = [getattr(product, field).name for field in IMAGE_FIELDS]
    try:
        with transaction.atomic():
            product.save(update_fields=[*IMAGE_FIELDS, "updated_at"])
            transaction.on_commit(lambda: _delete_files(previous, storage))
    except Exception:
        _delete_files(written, storage)
        raise
    return product


def clear_product_image(product: Product) -> Product:
    """Remove a imagem e as derivadas · removes the image and its derivatives."""
    storage = product.image.storage
    previous = [getattr(product, field).name for field in IMAGE_FIELDS]
    for field in IMAGE_FIELDS:
        setattr(product, field, None)
    with transaction.atomic():
        product.save(update_fields=[*IMAGE_FIELDS, "updated_at"])
        transaction.on_commit(lambda: _delete_files(previous, storage))
    return product
