# ResolveNet local development

## Backend

Keep your existing .env file and its database credentials. Do not replace it with the example file.

From the backend directory, start Django using the normal command:

```powershell
python manage.py runserver
```

The management entry point automatically selects feedback_main.development_settings for runserver only, so you do not need to type a port number or a settings argument. Django uses its normal default address, http://127.0.0.1:8000/. Other management commands retain feedback_main.settings unless DJANGO_SETTINGS_MODULE is explicitly set.

The local settings disable HTTPS redirection, secure-only cookies, and HSTS because Django's built-in development server speaks plain HTTP. They allow localhost and loopback hosts only. Never use these settings in production. Production WSGI/ASGI processes continue to load feedback_main.settings. If you intentionally run a production management command, set DJANGO_SETTINGS_MODULE=feedback_main.settings explicitly.

## Frontend

From the Frontend directory, run:

```powershell
npm ci
npm run dev
```

Open only http://127.0.0.1:5173/ in the browser. Vite forwards /api requests to http://127.0.0.1:8000/.

The browser API client uses the same-origin Vite proxy in development. VITE_API_BASE_URL is ignored in development so a stale HTTPS value cannot bypass the proxy. VITE_API_PROXY_TARGET is validated when Vite starts: it must be an HTTP loopback URL. A value such as https://127.0.0.1:8000 is rejected immediately with an actionable error instead of forwarding TLS traffic to Django. For the normal setup, leave VITE_API_PROXY_TARGET unset or set it to http://127.0.0.1:8000.

Do not open the Django development server directly with an https:// URL. The TLS-looking bytes in Django's 400 log mean an HTTPS client reached an HTTP-only socket. This is a protocol mismatch, not a Django view, database, migration, or application-data error. The normal development flow is browser -> http://127.0.0.1:5173 (Vite) -> http://127.0.0.1:8000 (Django).
