"""Aides communes aux tests (image factice, utilisateur connecté, MEDIA_ROOT temporaire)."""
import io
import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

PASSWORD = "Xk93!fjqLp"


def fake_image(name="p.png", size=(600, 600)):
    buf = io.BytesIO()
    Image.effect_noise(size, 40).convert("RGB").save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), "image/png")


class MediaTestCase(TestCase):
    """TestCase avec utilisateur connecté et dossier media jetable."""

    @classmethod
    def setUpClass(cls):
        cls._media = tempfile.mkdtemp(prefix="labvision_test_")
        cls._override = override_settings(MEDIA_ROOT=cls._media)
        cls._override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._override.disable()
        shutil.rmtree(cls._media, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user("amine", password=PASSWORD)
        self.client.login(username="amine", password=PASSWORD)
