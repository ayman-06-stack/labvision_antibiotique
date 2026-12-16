import io

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from apps.antibiogram.models import AntibiogramAnalysis
from apps.colonies.models import ColonyAnalysis


def fake_image():
    buf = io.BytesIO()
    Image.effect_noise((600, 600), 40).convert("RGB").save(buf, "PNG")
    return SimpleUploadedFile("p.png", buf.getvalue(), "image/png")


@override_settings(MEDIA_ROOT="/tmp/labvision_test_media")
class FlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("amine", password="Xk93!fjqLp")
        self.client.login(username="amine", password="Xk93!fjqLp")

    def test_pages_require_login(self):
        self.client.logout()
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_colonies_flow(self):
        r = self.client.post("/colonies/nouvelle/", {"image": fake_image()})
        a = ColonyAnalysis.objects.get()
        self.assertEqual((r.status_code, a.status), (302, "done"))
        self.assertEqual(self.client.get(a.get_absolute_url()).status_code, 200)
        self.assertEqual(self.client.get("/colonies/").status_code, 200)

    def test_antibiogram_flow(self):
        self.client.post("/antibiogram/nouvelle/", {"standard": "EUCAST", "image": fake_image()})
        a = AntibiogramAnalysis.objects.get()
        self.assertEqual((a.status, a.results.count()), ("done", 6))
        self.assertEqual(self.client.get(a.get_absolute_url()).status_code, 200)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_other_user_gets_404_and_delete_works(self):
        self.client.post("/colonies/nouvelle/", {"image": fake_image()})
        a = ColonyAnalysis.objects.get()
        self.client.logout()
        User.objects.create_user("autre", password="Xk93!fjqLp")
        self.client.login(username="autre", password="Xk93!fjqLp")
        self.assertEqual(self.client.get(a.get_absolute_url()).status_code, 404)
        self.client.logout()
        self.client.login(username="amine", password="Xk93!fjqLp")
        self.client.post(a.get_delete_url())
        self.assertEqual(ColonyAnalysis.objects.count(), 0)
