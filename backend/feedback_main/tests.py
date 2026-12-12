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

    def test_non_api_responses_are_not_cached_by_this_middleware(self):
        response = self.middleware(self.factory.get("/health/"))
        self.assertNotIn("Cache-Control", response)

    def test_all_responses_receive_browser_security_headers(self):
        response = self.middleware(self.factory.get("/health/"))
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["Referrer-Policy"], "strict-origin-when-cross-origin")
        self.assertIn("geolocation=()", response["Permissions-Policy"])
        self.assertEqual(response["X-Permitted-Cross-Domain-Policies"], "none")
