class APINoStoreMiddleware:
    """Apply conservative browser security headers and prevent API caching."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # Django serves the API/admin, while the React SPA may be hosted separately.
        # CSP must be configured at the actual frontend host/reverse proxy.
        response["X-Content-Type-Options"] = "nosniff"
        response["X-Frame-Options"] = "DENY"
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
        )
        response["X-Permitted-Cross-Domain-Policies"] = "none"

        if request.path.startswith("/api/"):
            response["Cache-Control"] = "private, no-store, max-age=0"
            response["Pragma"] = "no-cache"
            response["Vary"] = "Authorization, Cookie"
        return response
