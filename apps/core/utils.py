from io import BytesIO

from django.core.files.base import ContentFile
from PIL import Image, ImageDraw, ImageFont, ImageOps


def annotate(image_path, items, badges=()):
    """items = [(bbox, couleur, texte)], badges = [(bbox du disque, couleur, texte)] -> JPEG annoté.

    Un badge est une étiquette lisible posée juste au-dessus du disque (elle ne cache pas son code).
    Traits et texte suivent la taille de l'image, pour rester lisibles sur une grande photo.
    """
    img = ImageOps.exif_transpose(Image.open(image_path)).convert("RGB")   # même orientation que le modèle
    d = ImageDraw.Draw(img)
    unit = min(img.size)
    width = max(3, round(unit / 300))
    small = ImageFont.load_default(size=max(10, unit / 70))
    big = ImageFont.load_default(size=max(12, unit / 32))
    for bbox, color, label in items:
        d.rectangle(bbox, outline=color, width=width)
        if label:
            d.text((bbox[0] + 3, bbox[1] - 2), label, fill=color, font=small, anchor="ld")
    for bbox, color, text in badges:
        pad = max(3, unit // 150)
        left, top, right, bottom = d.textbbox((0, 0), text, font=big)
        w, h = right - left + 2 * pad, bottom - top + 2 * pad
        x = min(max((bbox[0] + bbox[2] - w) / 2, 0), max(img.width - w, 0))
        y = bbox[1] - h - pad
        if y < 0:                       # pas de place au-dessus : en dessous du disque
            y = min(bbox[3] + pad, max(img.height - h, 0))
        d.rectangle((x, y, x + w, y + h), fill=color, outline="white", width=max(1, width // 2))
        d.text((x + pad - left, y + pad - top), text, fill="white", font=big)
    buf = BytesIO()
    img.save(buf, "JPEG", quality=88)
    return ContentFile(buf.getvalue())
