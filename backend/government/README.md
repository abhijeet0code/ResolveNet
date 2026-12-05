# ResolveNet Government Module

This app adds department verification, department-scoped complaint access, status history,
official responses, collaboration records, follows, and administrative audit events.

## Security model

- Government endpoints accept only the existing Supabase Bearer authentication class.
  That class validates the bearer token against Supabase Auth before resolving a Django user.
- Only an active Django `is_superuser` can approve or reject verification requests.
  A public registration field never grants this permission.
- A verified official must have an active `DepartmentMembership`; dashboard and inbox
  queries are scoped to departments in which the current user is an active member.
- Department assignment is performed by the complaint author (or a Django superuser).
- Status changes and official responses are checked against active department membership.
- Approval and material actions are recorded in `GovernmentAuditLog`.

## Setup

1. Apply migrations: `python manage.py migrate`.
2. Create departments through Django Admin using a trusted superuser.
3. Configure `DEFAULT_FROM_EMAIL`, `ADMINS`, and SMTP settings for email notifications.
4. Use a Supabase access JWT in the `Authorization: Bearer <token>` header.

## Important limitations

This is a first backend slice. The existing ResolveNet endpoints still support legacy
DRF TokenAuthentication alongside Supabase Bearer authentication. Do not describe the
entire API surface as JWT-only until the legacy login/client flow is migrated and tested.
The current email notification is best-effort; production delivery should use a durable
background queue and monitored provider. Supporting-document upload and public profile
presentation are not yet wired into the frontend.
