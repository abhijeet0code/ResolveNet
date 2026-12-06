# ResolveNet Government Module

This module provides manual government-affiliation verification, department-scoped complaint routing, official responses, collaboration, and audit records.

## Who can apply and who can approve?

- Any signed-in, active ResolveNet account may submit a government application. The applicant may or may not already be a government official; submission does not grant official status.
- Applicants must provide their identity and department details and upload a signed authorisation letter.
- Anonymous users cannot submit applications. Each account can have only one pending application.
- Applications are rate-limited to three submissions per account per day and ten per IP address per day.
- Exactly one active Django Super Admin account is permitted to review applications. The API checks that the requester is an active Django superuser/staff account AND that exactly one active superuser/staff account exists in the database.
- If a second active superuser is created, the verification controls fail closed for everyone until the extra account is disabled or demoted. The Django User Admin is read-only and cannot create or promote accounts.
- No administrator email, government email, SMTP host, or SMTP password is required in the environment file.

## Application form details

The form collects:
- Applicant's full name as shown on the authorisation letter
- Department / government organisation (free text)
- ResolveNet account email (taken from the signed-in account)
- Official email address and contact number
- Designation
- Complete office address, district and state
- Jurisdiction (if different)
- Description of responsibilities and reason for requesting access
- Signed authorisation document from the department head

The document accepts PDF, JPG or PNG, maximum 5 MB. The server checks the file signature; the browser's filename and MIME type are not trusted. Do not request Aadhaar, PAN, personal identity numbers or unrelated sensitive documents.

## How the Super Admin receives and reviews a request

1. Create a private Supabase Storage bucket named verification-documents.
2. Make sure your own Django account is the only active account with is_superuser=True and is_staff=True. Create it once using python manage.py createsuperuser.
3. Run python manage.py migrate.
4. Sign in to ResolveNet using that account and open Dashboard → Government Workspace at /dashboard/government.
5. Every submitted application appears in the protected Pending Verification queue. No email setup is needed; the database queue is the notification inbox.
6. Open the applicant's private authorisation document and compare the name, designation, department, official email, phone, office address and jurisdiction. If needed, independently contact the department using a phone number or address published on its official website; do not rely only on contact details supplied in the application.
7. Click Approve or Reject. On approval, ResolveNet automatically creates or matches the department, activates the applicant's department membership, sets their profile role to Government Official, and grants access to their Government Workspace. No second form, email entry or manual profile edit is required.

## Department visibility and complaint assignment

- A department is created or reactivated only when its first valid application is approved.
- Create Post and the department API show only active departments with at least one active membership belonging to an active account.
- The backend checks the same membership rule when a post is assigned, so a forged department ID cannot bypass the UI.
- A government official can access complaint inbox and status actions only for their active department memberships.

## Security controls

- Government APIs use the shared ResolveNet JWT authenticator; unauthenticated requests are rejected.
- The admin queue, approval/rejection API, and Django Admin records require the single active Super Admin.
- If more than one active superuser/staff account exists, administrator access fails closed.
- Approval/rejection locks the request row, rejects repeat decisions, and records an audit event.
- Uploaded documents are stored in a private Supabase bucket; only the Super Admin queue API returns a 10-minute signed URL.
- The public profile API is read-only and omits email, phone and other private account fields.
- Application submission is throttled and duplicate pending requests are blocked by both application checks and a database uniqueness constraint.
- Applicants cannot set their own role or create department memberships through the public API.

## Environment variables

No government-verification-specific email variables are required. Keep the existing database, Django secret, and Supabase environment variables that the application already needs. Do not add a government official's email or the Super Admin's email to the environment file.

## Setup and validation

1. Create the private Supabase Storage bucket verification-documents.
2. Confirm your account is the only active Django superuser/staff account.
3. Run python manage.py migrate.
4. Run python manage.py check and python manage.py test.
5. Run npm run build in the frontend directory.
