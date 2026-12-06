# ResolveNet Government Module

This app provides manual government affiliation verification, department-scoped complaint routing, status history, official responses, collaboration records, follows, and audit events.

## Verification workflow

1. A signed-in applicant opens **Government Workspace** and enters the department name as printed on their authorisation letter, designation, official email, contact number, jurisdiction, and a short role description.
2. The applicant uploads a signed permission / authorisation letter from the department head. Accepted formats are PDF, JPG and PNG, maximum 5 MB.
3. The request is stored in the database and the document is uploaded to the private Supabase Storage bucket named `verification-documents`.
4. ResolveNet sends a notification to `GOVERNMENT_ADMIN_EMAIL`. The request is also available in the Super Admin Government Workspace.
5. A Super Admin reviews the applicant details and opens the time-limited signed document link from the review queue. The link expires after 10 minutes.
6. On approval, ResolveNet reuses an existing department with the same name or creates the department, adds an active membership for the applicant, and marks the profile as an official. On rejection, no department or official membership is created.
7. The Create Post department list only includes active departments with at least one active membership belonging to an active account.

## Required configuration

1. In Supabase Storage, create a bucket named `verification-documents` and set it to **Private**. Do not make this bucket public.
2. Set `GOVERNMENT_ADMIN_EMAIL` in the backend `.env` to the administrator inbox.
3. Configure `DEFAULT_FROM_EMAIL`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, and `EMAIL_USE_SSL` in `.env`. In local `DEBUG=True`, Django uses the console backend by default, so the verification notification appears in the backend terminal. Production defaults to SMTP and must have valid provider credentials.
4. Run `python manage.py migrate`.
5. Ensure the Super Admin account is provisioned through `python manage.py createsuperuser`. Public registration cannot grant Super Admin privileges.

## Security model

- Government endpoints use the shared ResolveNet JWT authenticator, which validates first-party short-lived access JWTs and Supabase access JWTs.
- Only an authenticated Django `is_superuser` can approve or reject applications.
- Department membership is created only during the Super Admin approval transaction.
- The private authorisation document is never returned to ordinary users; only the Super Admin queue receives a short-lived signed URL.
- The public profile endpoint exposes selected profile details only. It does not expose email, phone, tokens, or editable profile fields.
- Government approval and review actions are recorded in `GovernmentAuditLog`.

## Admin review

Sign in using the Super Admin account, open **Dashboard → Government**, inspect the application and document, then select **Approve** or **Reject**. Approval enables the Government Workspace for the applicant and makes the department eligible for complaint tagging.

Email is a notification channel; the database queue is the source of truth. If SMTP is unavailable, the request remains available in the Super Admin queue and the email can be retried after mail configuration is corrected.
