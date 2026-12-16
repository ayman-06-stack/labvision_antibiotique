import io
import os
import subprocess
import sys
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from PIL import Image

from apps.colonies.models import ColonyAnalysis

from .testutils import MediaTestCase, fake_image
from .validators import validate_image_upload


def upload(name, data, ctype="image/png"):
    return SimpleUploadedFile(name, data, ctype)


class ValidatorTests(SimpleTestCase):
    def test_valid_png_passes(self):
        validate_image_upload(fake_image())

    def test_non_image_with_image_extension_rejected(self):
        with self.assertRaises(ValidationError):
            validate_image_upload(upload("a.png", b"<script>alert(1)</script>"))

    def test_bad_extension_rejected(self):
        buf = io.BytesIO()
        Image.new("RGB", (10, 10)).save(buf, "PNG")
        with self.assertRaises(ValidationError):
            validate_image_upload(upload("a.php", buf.getvalue()))

    @override_settings(MAX_UPLOAD_MB=0)
    def test_too_heavy_rejected(self):
        with self.assertRaises(ValidationError):
            validate_image_upload(fake_image())

    @override_settings(MAX_IMAGE_PIXELS=100)
    def test_too_many_pixels_rejected(self):
        with self.assertRaises(ValidationError):
            validate_image_upload(fake_image())


class UploadViewSecurityTests(MediaTestCase):
    def test_fake_image_is_refused_by_view(self):
        r = self.client.post("/colonies/nouvelle/", {"image": upload("a.png", b"not an image")})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(ColonyAnalysis.objects.count(), 0)
        self.assertContains(r, "image valide")

    def test_security_headers(self):
        r = self.client.get("/")
        self.assertEqual(r.headers["X-Frame-Options"], "DENY")
        self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")


class SettingsTests(SimpleTestCase):
    """Hors mode test, une SECRET_KEY absente doit bloquer le démarrage."""

    def run_check(self, env):
        root = Path(__file__).resolve().parents[2]
        code = "import os; os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; from django.conf import settings; print(settings.DEBUG, bool(settings.SECRET_KEY))"
        base = {k: v for k, v in os.environ.items() if not k.startswith("DJANGO_")}
        base["DJANGO_ENV_FILE"] = str(root / "pas_de_fichier_env_ici")  # ignore le vrai .env
        return subprocess.run([sys.executable, "-c", code], cwd=root, env={**base, **env},
                              capture_output=True, text=True)

    def test_missing_secret_key_refuses_to_start(self):
        p = self.run_check({})
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", p.stderr)

    def test_debug_off_by_default_with_key(self):
        p = self.run_check({"DJANGO_SECRET_KEY": "x" * 50})
        self.assertEqual(p.stdout.split(), ["False", "True"])
