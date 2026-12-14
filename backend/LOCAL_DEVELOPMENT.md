# ResolveNet local development

ResolveNet's local development environment uses plain HTTP end-to-end. HTTPS is reserved for deployed environments and is not enabled by Django runserver or the local Vite server.

## Backend

Keep your existing .env file and its database credentials. Do not replace it with the example file.

From the backend directory, start Django:

```powershell
python manage.py runserver
```

The management entry point automatically selects feedback_main.development_settings for runserver only. Django binds to its default loopback address, http://127.0.0.1:8000/. No port or settings argument is required.

The local settings explicitly disable SSL redirects, forwarded-HTTPS trust, secure-only cookies, and HSTS. They accept localhost/loopback hosts only. Never use these settings in production. Production WSGI/ASGI processes continue to load feedback_main.settings, which retains the deployed HTTPS security configuration.

## Frontend

From the Frontend directory, run:

```powershell
npm ci
npm run dev
```

Open only http://127.0.0.1:5173/ in the browser. Vite binds to 127.0.0.1:5173 using plain HTTP, and its hot-module-reload connection uses unencrypted WebSocket (ws). It does not configure HTTPS certificates or a TLS listener.

The browser API client uses the same-origin Vite proxy in development. VITE_API_BASE_URL is ignored in development so a stale HTTPS value cannot bypass the proxy. VITE_API_PROXY_TARGET must be an HTTP loopback URL; an HTTPS or non-loopback value is rejected at Vite startup. Leave it unset or use:

```env
VITE_API_BASE_URL=
VITE_API_PROXY_TARGET=http://127.0.0.1:8000
```

Do not open either local development server with an https:// URL. Django's TLS-looking 400 log entries mean an HTTPS client attempted to connect to a plain-HTTP socket. This is a protocol mismatch, not a Django view, database, migration, or application-data error.

Expected local request path:

Browser (HTTP) -> Vite at http://127.0.0.1:5173 (HTTP) -> Django at http://127.0.0.1:8000 (HTTP).

This repository configuration prevents ResolveNet's own local frontend/proxy from initiating HTTPS connections to Django. It cannot prevent an unrelated browser extension, antivirus HTTPS scanner, manually opened URL, or other local process from probing port 8000; those clients must also be configured to use HTTP or stopped. Production HTTPS settings are not weakened by this local-only change.
