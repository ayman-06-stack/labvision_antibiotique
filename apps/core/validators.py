"""Validation des images envoyées (T19) : taille, extension, vraie image, nombre de pixels."""
from pathlib import Path

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "BMP", "TIFF", "WEBP"}


def validate_image_upload(file):
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if file.size > max_bytes:
        raise ValidationError(f"Image trop lourde (maximum {settings.MAX_UPLOAD_MB} Mo).")
    if Path(file.name).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValidationError("Format non accepté. Formats autorisés : JPG, PNG, BMP, TIFF, WEBP.")
    try:
        file.seek(0)
        with Image.open(file) as img:
            fmt, (w, h) = img.format, img.size
            img.verify()
    # ImportError : ultralytics remplace PIL.Image.open à son import et tente pi_heif sur un fichier
    # non reconnu ; sans pi_heif installé, on obtient ModuleNotFoundError au lieu d'UnidentifiedImageError.
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, ImportError, Image.DecompressionBombError):
        raise ValidationError("Le fichier n'est pas une image valide.")
    finally:
        file.seek(0)
    if fmt not in ALLOWED_FORMATS:
        raise ValidationError("Format d'image non accepté.")
    if w * h > settings.MAX_IMAGE_PIXELS:
        raise ValidationError("Image trop grande (trop de pixels).")


class ImageUploadFormMixin:
    """À mettre avant forms.ModelForm : applique validate_image_upload au champ `image`."""

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image is not None and hasattr(image, "size"):
            validate_image_upload(image)
        return image
