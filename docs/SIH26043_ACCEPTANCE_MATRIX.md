# SIH26043 acceptance and regression matrix

Problem statement baseline: SIH26043 asks for a web/mobile civic challenge intake and collaboration portal connecting communities, higher-education institutions (HEIs), and industry. The expected modules include multimedia/geolocated submissions, AI-assisted categorization and prioritization, deduplication and routing, university teams and proposals, industry mentoring/funding/prototyping, lifecycle milestones and validation, dashboards, and stakeholder notifications.

This matrix is intentionally evidence-based. A route, model, or UI component is not considered production-accepted merely because it exists.

| Requirement area | Current repository evidence | Acceptance status |
|---|---|---|
| Citizen challenge intake | `posts.Post`, `PostMedia`, location fields, post APIs and frontend create-post flow | Implemented in code; full browser/device acceptance still required |
| Likes, comments, suggestions and solution discussion | `Like`, `Comment`, `Suggestion`, votes/reports and post APIs | Implemented in code; full role-based journey acceptance still required |
| Government department verification and assignment | Government application, department memberships, assignment inbox, status history and official responses | Implemented in code; five-attempt corrections added in this branch; CI pending |
| Organization verification for colleges, universities and industry | Organization verification, private evidence, memberships, organization forms and analytics | Implemented in code; five-attempt corrections added in this branch; CI pending |
| Admin review history and corrections | Government and organization queues now support `status=all`, attempt numbers, reviewer, decision notes and applicant history/prefill | Implemented in this branch; CI pending |
| Admin email alerts | Gmail SMTP settings, allowlisted reviewers and post-commit send helper; delivery tests added | Code implemented; live delivery remains unverified until valid Gmail App Password and SMTP access are configured |
| AI categorization and prioritization | No verified end-to-end acceptance evidence in the current test inventory | Partial / not accepted |
| Semantic deduplication of challenges | Semantic search infrastructure exists, but no complete duplicate-review/merge acceptance journey is evidenced | Partial / not accepted |
| Matching validated challenges to HEIs by faculty/research expertise | No complete capability-matching acceptance journey is evidenced | Not accepted |
| Multidisciplinary university teams, faculty mentors and proposal workflow | Organization and collaboration primitives exist; complete team/mentor/proposal lifecycle is not evidenced | Partial / not accepted |
| Industry mentoring, funding, prototyping and deployment partnerships | Organization and collaboration primitives exist; complete funding/mentoring/prototype lifecycle is not evidenced | Partial / not accepted |
| Project milestones, deliverables, solution validation and impact measurement | Government complaint status history exists; full project milestone and outcome-validation lifecycle is not evidenced | Partial / not accepted |
| District/domain/HEI/industry/social-impact analytics | Government dashboard and organization form analytics exist; full SIH-wide analytics are not evidenced | Partial / not accepted |
| End-to-end stakeholder notification and communication | Verification admin email alert is implemented; complete lifecycle notification centre/outbox/retry is not evidenced | Partial / not accepted |

## Security and performance regression gates

The repository workflow `.github/workflows/resolvenet-verification.yml` runs:
- Django configuration and production deployment checks.
- Bandit static security analysis for backend apps.
- `pip-audit` dependency vulnerability audit.
- Django migration consistency and PostgreSQL-backed backend tests.
- `npm audit`, frontend lint, and production build.

Existing backend tests include JWT authentication, role/permission boundaries, government verification, private document validation, government workspace scoping, organization form privacy, search validation, and API visibility checks. The new branch adds five-attempt government and organization workflows, review-history APIs, correction prefill, and email notification safeguards.

A green CI run is necessary but not sufficient for production acceptance. Browser-based cross-role journeys, load testing against a production-like dataset, SMTP delivery, Supabase storage policy verification, and deployed-environment smoke tests must also pass.
