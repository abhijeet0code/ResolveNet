from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from rest_framework.test import APIRequestFactory, force_authenticate
from unittest.mock import patch

from search.views import SearchView


class SearchValidationAndPerformanceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="search-test-user",
            email="search-test@example.com",
            password="Strong-Test-Password-2026!",
        )
        self.factory = APIRequestFactory()

    def request(self, query):
        request = self.factory.get("/api/search/", query)
        force_authenticate(request, user=self.user)
        return SearchView.as_view()(request)

    def test_rejects_overlong_search_query(self):
        response = self.request({"q": "x" * 101, "type": "posts"})
        self.assertEqual(response.status_code, 400)

    def test_rejects_unknown_search_type(self):
        response = self.request({"q": "road", "type": "unbounded"})
        self.assertEqual(response.status_code, 400)

    def test_rejects_out_of_range_coordinates(self):
        response = self.request({"q": "road", "type": "near", "lat": "91", "lng": "0"})
        self.assertEqual(response.status_code, 400)

    @override_settings(ENABLE_SEMANTIC_SEARCH=False)
    @patch("search.views.get_embedding")
    def test_text_account_search_does_not_load_transformer_model(self, mock_embedding):
        response = self.request({"q": "no matching account", "type": "accounts"})
        self.assertEqual(response.status_code, 200)
        mock_embedding.assert_not_called()
