# ResolveNet security assessment — 2026-12-12

## Scope and verdict

This is a repository-level review of the feature branch. It is not a penetration test, production certification, or proof that the deployed Supabase project is secure. No Supabase dashboard credentials, production host configuration, storage policies, database RLS policies, or deployed browser environment were available during this review.

## Implemented in the application branch

- DRF defaults require authentication unless a view explicitly opts into public access.
- API responses are marked private/no-store.
- Anonymous and authenticated API throttling is configured.
- JSON-only API rendering and bounded request parsing are configured.
- Post image count, image validation, caption/location lengths, and coordinate ranges are checked.
- Search query/type/coordinate/radius inputs are bounded.
- ResolveNet-issued JWTs are signature/issuer/expiry checked and revocation IDs are checked.
- Supabase asymmetric JWT verification uses cached JWKS keys; legacy HS256 verification is server-side.
- Django secure cookie, MIME sniffing, framing, referrer, and HSTS controls are configured.
- Cross-origin credentialed CORS is disabled because API requests use Bearer tokens, not cross-origin cookies.
- Trusted-proxy HTTPS handling is opt-in and must only be enabled behind a proxy that overwrites forwarded headers.
- Conservative response security headers are applied by middleware.
- Automated backend/frontend CI gates and regression tests run in GitHub Actions.

## Confirmed remaining application risks

### 1. Browser token storage / XSS

Frontend/src/config/axiosInstance.jsx reads the access token from localStorage; Supabase's browser client also uses its browser-side session storage defaults. JavaScript-accessible tokens can be stolen by successful same-origin XSS. This branch does not claim to solve that risk.

A full mitigation requires an intentional authentication architecture migration:
- Exchange/validate the Supabase identity server-side.
- Issue a short-lived opaque session or token in Secure; HttpOnly; SameSite cookies.
- Add CSRF protection for state-changing cookie-authenticated requests.
- Implement refresh, rotation, logout/revocation, OAuth callback and cross-subdomain rules.
- Remove every localStorage/sessionStorage token read/write and test all login flows.
Do not add an encryption key to frontend code: it cannot be kept secret from the browser or XSS.

### 2. Content Security Policy

The React SPA is a separate Vite-built frontend. A CSP header added only to Django API responses does not protect the SPA document. Configure CSP at the actual frontend host/CDN/reverse proxy, initially in Report-Only mode, then enforce after checking all scripts, styles, fonts, API, Supabase Auth and Storage origins. Avoid unsafe-eval; minimize unsafe-inline and use nonces/hashes where the hosting architecture supports them.

### 3. Supabase database and storage

No Supabase project policies or bucket configuration are stored in this repository. Verify in the Supabase dashboard/SQL:
- RLS enabled on every exposed table and views/functions reviewed.
- Anonymous/authenticated roles have least privilege; service-role key never reaches frontend.
- avatars and post-images are intentionally public only if that is the product decision.
- Verification evidence and private form responses use private buckets and short-lived signed URLs.
- Upload policies restrict owner/path, MIME, size, and allowed operations.
- Database network restrictions, TLS, backups/PITR, encryption-at-rest, audit logs and key rotation are enabled as appropriate.
- Storage object paths are not treated as authorization; every private download is authorized server-side.

### 4. Endpoint-by-endpoint authorization

Global DRF defaults are not a substitute for a route inventory. Review every URL/view for public access intent, object-level ownership, role/department membership, organization boundaries, and safe handling of anonymous submission. Add negative tests for cross-user and cross-organization object IDs. Pay particular attention to endpoints that override authentication_classes or permission_classes.

## Deployment acceptance checklist

These checks require access to the real staging/production environment and cannot be truthfully marked complete from repository access alone:

- [ ] Set DEBUG=False, strong unique SECRET_KEY, exact ALLOWED_HOSTS, and exact CORS_ALLOWED_ORIGINS.
- [ ] Configure CSRF_TRUSTED_ORIGINS for any Django admin/session origins.
- [ ] Enable TRUST_X_FORWARDED_PROTO=True only behind a trusted proxy that overwrites the header.
- [ ] Configure HSTS; enable includeSubDomains/preload only after confirming every affected subdomain is HTTPS-capable.
- [ ] Configure and enforce a frontend CSP at the SPA host.
- [ ] Migrate browser authentication to HttpOnly cookies if XSS token-theft resistance is required.
- [ ] Verify Supabase RLS, private buckets, signed URLs, and service-role secret isolation.
- [ ] Run authenticated DAST (e.g. OWASP ZAP) and manual authorization/IDOR tests against staging.
- [ ] Run dependency, secret, SAST, and container/image scans on the release artifact.
- [ ] Load-test with realistic concurrent users; record p50/p95/p99 API latency and error rates.
- [ ] Verify backups by performing a restore drill and test retention/incident procedures.

## Do not claim

Do not describe ResolveNet as unhackable, fully secure, OWASP-certified, or production security-assessed until the outstanding deployment checks and independent testing have been completed.