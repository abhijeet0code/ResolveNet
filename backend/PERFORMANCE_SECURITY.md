# ResolveNet API performance and security configuration

## Required deployment configuration

- Serve the frontend and API over HTTPS. Prefer a same-origin reverse proxy so the frontend can use the default `VITE_API_BASE_URL=/`.
- If the API is hosted on a separate origin, set `VITE_API_BASE_URL` to that HTTPS API origin and set the exact frontend origin in `CORS_ALLOWED_ORIGINS`.
- Keep `SUPABASE_SECRET_KEY`, `SUPABASE_JWT_SECRET`, and `SECRET_KEY` only in the backend environment. Never add them to a `VITE_*` variable or ship them to the browser.
- Supabase asymmetric JWT signing keys are verified against the project's JWKS endpoint and cached by the backend. For legacy HS256 projects, set `SUPABASE_JWT_SECRET` from the Supabase server-side signing configuration to avoid the compatibility verification round-trip. If it is absent, legacy tokens use Supabase's verified user endpoint with a short timeout.
- Keep `ENABLE_SEMANTIC_SEARCH=false` on small servers. The sentence-transformer model is deliberately not loaded in a web request or profile-save signal. Enable semantic search only after moving embedding generation and inference into a warmed background worker with resource limits.

## Data protection model

- TLS/HTTPS protects requests in transit. API responses are marked `private, no-store` to prevent browser and shared-proxy caching.
- Browser-side encryption is not a safe substitute for server authorization: any key delivered to JavaScript can be extracted by the user or by an XSS payload. Do not encrypt API payloads with a key embedded in the frontend.
- Keep service-role credentials and encryption keys server-side. Use managed database/storage encryption at rest, private storage buckets for verification documents, least-privilege database access, and audited access checks. Add application-level envelope encryption only for specific sensitive fields with server-managed keys and a documented key-rotation/recovery plan.
- Anonymous form submissions must remain free of account identifiers and network/device identifiers; do not add analytics or request logging that records those values for that endpoint.

## Performance changes in this branch

- The React router is stable across Redux updates and non-entry routes are lazy-loaded.
- Public pages do not make an unauthenticated `/api/auth/me/` request when no token exists.
- Supabase JWTs use local signature verification with cached signing keys for asymmetric projects and already-linked identities; only first-time identity linking needs the verified Supabase user lookup.
- Feed counts and viewer state are calculated in the database; related author memberships, assignments, and collaborations are prefetched to avoid per-post queries.
- Nearby search has validated coordinate ranges and a bounded candidate set. Heavy semantic search is opt-in.
- API requests are throttled, request parsing is bounded, and post uploads have count, size, content, text, and coordinate validation.

## Validation still required before production

Run the workflow on the exact deployment environment, configure the correct Supabase JWT signing mode, verify production CORS/HTTPS/proxy settings, inspect real query plans and p95 latency, and run browser end-to-end tests plus load tests against a staging deployment. CI checks do not replace those operational tests.
