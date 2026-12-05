# ResolveNet Government Module

This app adds department verification, department-scoped complaint access, status history,
official responses, collaboration records, follows, and administrative audit events.

## Security model

- Government endpoints accept only Authorization: Bearer JWT. ResolveNet-issued HS256 access tokens are
  verified locally, expire after 20 minutes, and are revocable by jti. Supabase access JWTs are
  validated against Supabase Auth before resolving a local account.
- Only an active Django `is_superuser` can approve or reject verification requests.
  A public registration field never grants this permission.
- A verified official must have an active `DepartmentMembership`; dashboard and inbox
  queries are scoped to departments in which the current user is an active member.
- Department assignment is performed by the complaint author (or a Django superuser).
- Status changes and official responses are checked against active department membership.
- Approval and material actions are recorded in `GovernmentAuditLog`.

## Setup

1. Set `DEBUG=True` in your local `.env` for HTTP development; production must keep `DEBUG=False` and set explicit `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `SECRET_KEY`, Supabase credentials, and HTTPS.
2. Set `GOVERNMENT_ADMIN_EMAIL` to the inbox that should receive verification alerts.
3. Apply migrations: `python manage.py migrate`.
2. Create departments through Django Admin using a trusted superuser.
3. Configure `DEFAULT_FROM_EMAIL`, `ADMINS`, and SMTP settings for email notifications.
4. Use a Supabase access JWT in the `Authorization: Bearer <token>` header.

## Important limitations

This is a first backend slice. The existing password login now issues a short-lived first-party JWT, and protected account,
post, search, and government API views use the unified Bearer JWT authenticator. Supabase
OAuth access JWTs remain supported. Public registration and login are intentionally public.
Expired revocation rows should be periodically purged. The current email notification is
best-effort; production delivery should use a durable background queue and monitored provider.
Supporting-document upload and public profile presentation are not yet wired into the frontend.
