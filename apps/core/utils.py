from io import BytesIO

from django.core.files.base import ContentFile
from PIL import Image, ImageDraw


def annotate(image_path, items):
    """items = [(bbox, couleur, texte)] -> ContentFile JPEG de l'image annotée."""
    img = Image.open(image_path).convert("RGB")
    d = ImageDraw.Draw(img)
    for bbox, color, label in items:
        d.rectangle(bbox, outline=color, width=3)
        if label:
            d.text((bbox[0] + 3, bbox[1] - 12), label, fill=color)
    buf = BytesIO()
    img.save(buf, "JPEG", quality=88)
    return ContentFile(buf.getvalue())
