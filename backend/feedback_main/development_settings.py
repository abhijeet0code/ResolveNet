"""Explicitly local-only settings for Django's development server.

Run with:
    python manage.py runserver --settings=feedback_main.development_settings

Production deployments must use feedback_main.settings and keep DEBUG=False.
"""

from .settings import *  # noqa: F403

# Never let local development silently inherit production HTTPS redirects.
DEBUG = True
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

# Development-only hosts; production ALLOWED_HOSTS remains unchanged.
ALLOWED_HOSTS = list(dict.fromkeys([*ALLOWED_HOSTS, "localhost", "127.0.0.1", "[::1]", "testserver"]))  # noqa: F405

# Do not advertise HSTS from a plain-HTTP local development server.
SECURE_HSTS_SECONDS = 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False

# Do not trust forwarded-proto headers on a direct local development server.
SECURE_PROXY_SSL_HEADER = None
