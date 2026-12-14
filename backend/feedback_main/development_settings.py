"""Local-only settings for running ResolveNet on a developer workstation.

Start with:
    python manage.py runserver

Never use this settings module in production.
"""
from .settings import *  # noqa: F401,F403

# Django's built-in runserver is plain HTTP only. Explicitly disable every
# Django HTTPS redirect / proxy signal in this local-only settings module.
DEBUG = True
SECURE_SSL_REDIRECT = False
SECURE_SSL_HOST = None
SECURE_PROXY_SSL_HEADER = None
USE_X_FORWARDED_HOST = False

SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_HSTS_SECONDS = 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False

# Bind and accept local development traffic only.
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
