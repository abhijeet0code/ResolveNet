# ResolveNet Government Module

This module provides manual government-affiliation verification, department-scoped complaint routing, official responses, collaboration, and audit records.

## Who can apply and who can approve?

- Any signed-in, active ResolveNet account may submit a government application. The applicant may or may not already be a government official; submitting an application does not grant official status.
- Anonymous users cannot submit applications. Each account may have only one pending application.
- Applications are rate-limited to three submissions per account per day and ten per IP address per day.
- Exactly one active Django Super Admin account is allowed to review applications. The API requires the requester to be an active Django superuser/staff account and checks that exactly one active superuser/staff account exists in the database.
- If there are zero or multiple active superusers, new applications are temporarily rejected and all review access fails closed until exactly one account remains. Django User Admin is read-only and cannot create or promote accounts through the web interface.
- No administrator email, government official email, SMTP host, or SMTP password is required for government verification. Optional SMTP settings are retained only for existing department complaint-alert emails; leave them unset if you do not need those alerts.

## Application form details

The form collects the applicant's full name, ResolveNet account email (automatically taken from the signed-in account), department name, official email, contact number, designation, office address, district, state, jurisdiction, responsibilities, reason for access, and signed authorisation document from the department head.

The document accepts PDF, JPG or PNG, maximum 5 MB. The server checks the file signature. Do not request Aadhaar, PAN, personal identity numbers or unrelated sensitive documents.

## How you receive and approve a request

1. Create a private Supabase Storage bucket named verification-documents.
2. Make sure your own Django account is the only active account with is_superuser=True and is_staff=True. Create it once using python manage.py createsuperuser.
3. Run python manage.py migrate.
4. Sign in to ResolveNet with that account and open Dashboard → Government Workspace at /dashboard/government.
5. Every application appears in the protected Pending Verification queue. This dashboard queue is your notification inbox; no email setup is needed.
6. Open the applicant's private authorisation document. Compare the person's name, designation, department, official email, phone, office address and jurisdiction. Independently verify the department's contact details through its official website if needed.
7. Click Approve or Reject. Approval automatically creates or matches the department, activates the applicant's membership, changes the profile role to Government Official and enables the Government Workspace. No second form, email entry or manual profile edit is required.

## Department visibility and complaint assignment

- A department is created or reactivated only when its first application is approved.
- Create Post and the department API show only active departments with at least one active membership belonging to an active account.
- The backend enforces the same rule; sending a forged department ID cannot bypass the UI.
- Government inbox and status updates are scoped to the official's active department memberships.

## Security controls

- Government APIs use the shared ResolveNet JWT authenticator; unauthenticated requests are rejected.
- The admin queue, approve/reject API, and Django Admin government records require the single active Super Admin.
- If more than one active superuser/staff account exists, review access fails closed.
- Approval/rejection locks the request row, rejects repeat decisions, and records an audit event.
- Documents are stored in a private Supabase bucket; only the Super Admin queue API returns a 10-minute signed URL.
- Public profiles are read-only and omit email and phone.
- Applicants cannot set their own role or create department memberships through the public API.

## Environment variables

No government-verification-specific email variables are needed. Keep the existing application settings for Django, PostgreSQL and Supabase. Do not put the applicant's official email or the administrator's email in the environment file. Optional EMAIL_HOST, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, EMAIL_PORT and EMAIL_USE_TLS settings are only for existing complaint-assignment email alerts; they are not used to identify the Super Admin or review government applications.

## Setup

1. Create the private Supabase Storage bucket verification-documents.
2. Confirm your account is the only active Django superuser/staff account.
3. Run python manage.py migrate.
4. Run python manage.py check and python manage.py test.
5. Run npm run build in Frontend.
