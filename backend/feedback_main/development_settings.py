"""Local-only settings for running ResolveNet on a developer workstation.

Start with:
    python manage.py runserver --settings=feedback_main.development_settings

Never use this settings module in production.
"""
from .settings import *  # noqa: F401,F403

# A local runserver speaks plain HTTP. Production settings remain HTTPS-only.
DEBUG = True
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_HSTS_SECONDS = 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False

# Bind the local development server only to loopback by default.
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
