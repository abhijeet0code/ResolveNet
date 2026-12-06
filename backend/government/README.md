# ResolveNet Government Module

This module provides manual government-affiliation verification, department-scoped complaint routing, official responses, collaboration, and audit records.

## Who can apply and who can approve?

- Any signed-in, active ResolveNet account may submit an application. An applicant is not treated as a government official merely because they submit the form.
- Submission requires a signed authorisation document, applicant details, department details and a reason for requesting access. Each account can have only one pending application.
- Applications are rate-limited to three submissions per account per day and ten submissions per IP address per day. Invalid, unauthenticated and repeated pending requests are rejected. Submission is temporarily disabled if the single designated Super Admin account is not configured exactly.
- Only one designated administrator can review applications: the Django Super Admin whose account email exactly matches `GOVERNMENT_ADMIN_EMAIL`.
- The application fails closed if that setting is empty or more than one active Super Admin has the configured email.
- Other Super Admin accounts cannot approve/reject requests through the API or view/edit government records through Django Admin. The Django User Admin is read-only and does not allow account promotion through the web interface.

## Application form details

The form collects:
- Applicant's full name as written on the authorisation letter
- Department / government organisation (free text)
- ResolveNet account email (taken from the signed-in account)
- Official email address and contact number
- Designation
- Complete office address, district and state
- Jurisdiction (if different)
- Description of responsibilities and reason for requesting access
- Signed authorisation document from the department head

The document accepts PDF, JPG or PNG, maximum 5 MB. The server checks the file signature; the browser's filename and MIME type are not trusted. Do not request Aadhaar, PAN, personal identity numbers or unrelated sensitive documents.

## How the administrator receives and reviews a request

1. Set `GOVERNMENT_ADMIN_EMAIL` to the email address of the one designated Super Admin account. The Django Super Admin account must use this same email address.
2. Create a **private** Supabase Storage bucket named `verification-documents`.
3. Configure email delivery if inbox notifications are required. `GOVERNMENT_ADMIN_EMAIL` is the recipient, not the applicant's email. SMTP settings identify the sender service. `EMAIL_HOST` and `EMAIL_HOST_PASSWORD` are required for real delivery; the sender username defaults to the same `GOVERNMENT_ADMIN_EMAIL`, so you do not need to enter another email address. Port defaults to 587 and TLS defaults to enabled. `DEFAULT_FROM_EMAIL` is derived automatically.
4. If `EMAIL_HOST` and `EMAIL_HOST_PASSWORD` are set, Django automatically uses SMTP and sends the notification to the designated administrator. If they are absent, Django prints the notification in the backend terminal. You do not need to set `EMAIL_BACKEND`, `EMAIL_HOST_USER`, `EMAIL_PORT`, `EMAIL_USE_TLS`, or `DEFAULT_FROM_EMAIL` for the standard Gmail SMTP setup.
5. Sign in to ResolveNet with the designated Super Admin account and open **Dashboard → Government Workspace** (route: `/dashboard/government`).
6. Open the application, compare the applicant's details with the signed authorisation letter, and contact the issuing department through an independently verified official contact channel if necessary.
7. Select **Approve** or **Reject**. On approval, ResolveNet automatically creates or matches the department, creates the active membership and sets the applicant's profile role to Government Official. No second form or manual profile edit is required.

The database queue is the source of truth. If email delivery is unavailable, the request remains in the Super Admin workspace; email failure does not erase the application.

## Department visibility and complaint assignment

- A department is created or reactivated only when its first valid application is approved.
- Create Post and the department API show only active departments with at least one active membership belonging to an active account.
- The backend checks the same membership rule when a post is created or assigned, so a forged department ID cannot bypass the UI.
- A government official can access complaint inbox and status actions only for their active department memberships.

## Security controls

- Government APIs use the shared ResolveNet JWT authenticator; unauthenticated requests are rejected.
- Admin queue and decision endpoints require the designated Super Admin permission.
- Approval and rejection are transaction-protected, lock the request row, reject repeat decisions and create audit events.
- Uploaded documents are stored in a private bucket; only the designated admin API receives a 10-minute signed URL.
- The public profile API is read-only and omits email, phone, and other private account fields.
- Application submission is throttled and pending duplicate requests are blocked by both application checks and a database uniqueness constraint.
- Django Admin government records are read-only and restricted to the designated administrator.

## Environment variables

Required for administrator identity and notification destination:

```env
GOVERNMENT_ADMIN_EMAIL=the-same-email-used-by-your-superuser
```

If actual email notifications are required, also configure the sender service:

```env
EMAIL_HOST=smtp.gmail.com
EMAIL_HOST_PASSWORD=your-provider-app-password
```

For Gmail, use an App Password, not your normal Google password. Do not put the applicant's official email in `.env`; it is submitted on the form and stored on that application record.

## Setup

1. Create the private Supabase Storage bucket `verification-documents`.
2. Ensure your existing Django Super Admin account's email exactly matches `GOVERNMENT_ADMIN_EMAIL`.
3. Configure SMTP only if you want inbox notifications.
4. Run `python manage.py migrate`.
5. Run `python manage.py check` and `python manage.py test`.
