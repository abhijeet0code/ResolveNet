# Organization verification and anonymous feedback forms

## Verification review

Organization applications are reviewed only by the configured ResolveNet Super Admin accounts. The review screen provides short-lived links to the private supporting documents and official registry reference links. UGC, AICTE, MCA and GST links are manual cross-checks; this repository does not claim an automated registry decision. Several Indian registries use CAPTCHA or do not publish a supported public verification API. Do not approve an application based only on a website, uploaded PDF or an email-domain match.

For colleges and universities, compare the legal name, affiliation/recognition reference, campus address, programmes and authority to award the claimed qualification. For industries, compare the registered legal name, CIN/LLPIN/GSTIN, active status and principal address. Record the basis for approval in the review note.

## Anonymous response privacy

Anonymous response records intentionally contain only a form reference, answer JSON and submission timestamp. They do not contain a ResolveNet user ID, respondent email column, IP address, user agent, cookie or fingerprint. If a form explicitly asks an optional email question, the email is stored as an answer and is identifying information. The form builder marks email questions optional and warns respondents.

Public analytics are aggregate-only, require at least 10 responses, suppress answer buckets with fewer than 3 responses, and never expose free-text or email answers. Raw answer details are available only to active verified representatives of the form's organization. Do not add respondent identity fields to `AnonymousFormResponse` or expose submission timestamps in response APIs.

Submission requests are rate-limited by IP using Django's cache throttle. Configure a shared, bounded cache backend in production so rate limits are consistent across workers. Rate limiting may process the request IP transiently; the application does not persist it in the response record.

## Response retention

Each form has a configurable retention period (30–3650 days). Expired records are deleted by:

```bash
python manage.py purge_expired_form_responses
```

Schedule this command daily using the deployment platform's scheduler/cron. The retention setting does not delete records until this command is scheduled and executed. Backups and external storage policies must have their own retention schedule.

## Form editing and limits

- Forms can be scoped to a department, branch or unit within a verified organization.
- Draft forms can be edited freely.
- Published forms can have their title, description, visibility and response settings updated.
- Once a form has responses, its question structure is locked to preserve the meaning and mapping of already-submitted answers. Create a new form version when questions need to change.
- Conditional questions may depend only on an earlier question. The backend validates conditions and rejects answers to questions that should be hidden.
- Maximum response limits are enforced while holding a row lock; the final accepted response closes the form.

## External registry integrations

No registry API credentials or stable, supported APIs were supplied for UGC, AICTE, MCA or GST. The admin review UI links to official registries for manual verification. Automated checks must not be added by scraping CAPTCHA-protected portals. If official API access is later obtained, implement each provider behind a server-side adapter, keep credentials in environment secrets, record the source and check timestamp, and retain human Super Admin approval as the final decision.
