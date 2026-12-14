# ResolveNet local development

## Backend

Keep your existing `.env` file and its database credentials. Do not replace it with the example file.

From the `backend` directory, start Django with the local-only settings module:

```powershell
python manage.py runserver 127.0.0.1:8000 --settings=feedback_main.development_settings
```

The local settings module disables HTTPS redirection, secure-only cookies, and HSTS because Django's built-in development server speaks plain HTTP. It binds the allowed hosts to loopback addresses. **Never use this settings module in production.** Production must continue using `feedback_main.settings` behind a properly configured HTTPS reverse proxy.

## Frontend

From the `Frontend` directory, keep API calls same-origin and use the Vite proxy:

```powershell
npm ci
npm run dev -- --host 127.0.0.1
```

Open `http://127.0.0.1:5173` in the browser. Vite forwards `/api` requests to `http://127.0.0.1:8000`.

If you have a local `.env` file in `Frontend`, remove or clear any `VITE_API_BASE_URL` that points to `https://localhost:8000` or `https://127.0.0.1:8000`. Leave it empty to use the proxy. Set `VITE_API_PROXY_TARGET=http://127.0.0.1:8000` if you need to override the proxy target.

Do not open the Django development server using an `https://` URL. The TLS handshake bytes in Django's 400 log are produced when a browser attempts HTTPS against an HTTP-only server; they are not evidence of a database or application-data corruption.
