# Verification email delivery configuration

ResolveNet sends a notification to both designated verification reviewers after a government or organization application has been committed to PostgreSQL.

Configure these variables in the **backend deployment environment** (never in the React/Vite environment):

```dotenv
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_HOST_USER=your-sending-account@gmail.com
EMAIL_HOST_PASSWORD=your-16-character-google-app-password
DEFAULT_FROM_EMAIL=your-sending-account@gmail.com
EMAIL_TIMEOUT=10
```

Use a Google App Password generated for the sending Google account with 2-Step Verification enabled. Do not use the account's normal Google password. Store the App Password only as a deployment secret; never commit it to Git or expose it through a `VITE_*` variable.

The recipient list is deliberately restricted to the two designated ResolveNet reviewer addresses configured in `government/permissions.py`. The backend uses SMTP only when both `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD` are present. Without credentials it falls back to Django's console backend, and the notification helper logs that the email was **not delivered** rather than reporting a false success.

After setting the secrets, deploy the backend and verify delivery by submitting a test verification application. Check both reviewer inboxes and spam folders, and inspect backend logs for SMTP authentication or connection failures. The admin dashboard queue remains the source of truth if email delivery is temporarily unavailable.

The repository cannot validate the live Google App Password or SMTP network access; that must be confirmed in the deployment environment.
