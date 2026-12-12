from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase

from feedback_main.middleware import APINoStoreMiddleware


class APINoStoreMiddlewareTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.middleware = APINoStoreMiddleware(lambda request: HttpResponse("ok"))

    def test_api_responses_are_private_and_not_cached(self):
        response = self.middleware(self.factory.get("/api/auth/me/"))
        self.assertEqual(response["Cache-Control"], "private, no-store, max-age=0")
        self.assertEqual(response["Pragma"], "no-cache")
        self.assertIn("Authorization", response["Vary"])

    def test_non_api_responses_are_not_modified(self):
        response = self.middleware(self.factory.get("/health/"))
        self.assertNotIn("Cache-Control", response)
