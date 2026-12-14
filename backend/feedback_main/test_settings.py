
from .settings import *

# Automated Django tests use HTTP test clients by default.
# Keep production HTTPS enforcement unchanged.
SECURE_SSL_REDIRECT = False

# Avoid secure-cookie assumptions in HTTP-only test requests.
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
