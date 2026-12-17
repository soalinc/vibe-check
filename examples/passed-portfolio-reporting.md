# Vibe check: portfolio-reporting

## Executive summary

**Result: Passed.** This app is ready for company-wide internal use. It signs people in with company accounts, checks fund access on every request, and is set up to run on several servers at once. The findings below are improvements to schedule, not reasons to hold the rollout.

**Readiness score: 89/100**

| Critical | High | Medium | Low |
|---|---|---|---|
| 0 | 0 | 2 | 3 |

## Scorecard

| Area | Score | In plain terms | Findings |
|---|---|---|---|
| Login | 88% | Company single sign-on, checked on the server | none |
| Permissions | 90% | Each request checks fund access; no second line of defense | VC-03 |
| Secrets | 100% | No keys in the code; settings come from the environment | none |
| Code safety | 90% | Safe queries, input checks, and rate limits; no dependency scanning | VC-04 |
| Environments | 80% | Tests run on every change; deploy steps aren't in the repo | VC-05 |
| Backups and recovery | 75% | Changes tracked as migrations; backups documented, not verifiable | none |
| Concurrency | 90% | Slow work is queued with timeouts; one connection inefficiency | VC-02 |
| Elasticity | 100% | Shared sessions, two or more servers, health checks, pooler | none |
| Audit trail | 88% | Structured logs and error tracking; audit table unused | VC-01 |
| Ownership | 80% | README, named owner, pinned versions, CI; one test | VC-03 |

**Assumed use**
Used across the portfolio operations team and other internal teams. If it were opened to clients or other outside parties, treat the result as improvements recommended until an external security review is done.

| Scope | |
|---|---|
| Repository | portfolio-reporting |
| Version reviewed | master @ 1d18548 |
| Date | 17 Dec 2026 |

## Findings

**Key risks**
- The audit table exists but nothing is written to it yet, so there is no lasting record of who requested which report (VC-01).
- Permissions are protected by a single check in the code, with only one test covering it (VC-03).

### VC-01 · Medium · The audit table is never written to

**What we found.** An audit table exists in the database, but nothing records report requests or data changes in it. There's no lasting record of who requested what.
**Fix.** Write a row to the audit table for each report request and data change.
**Ask your AI:** "In `app/routes/reports.py`, write a row to the `audit_log` table (actor, action, fund_id, timestamp) whenever a report is requested, inside the same database session. Explain what you changed."
**Evidence:** `alembic/versions/0001_init.py:7`, `app/routes/reports.py:28–29`

### VC-02 · Medium · Each report request opens a new job-queue connection

**What we found.** Every report request opens a fresh connection to the job queue. Under load this adds delay and can exhaust connections.
**Fix.** Create the queue connection once when the app starts and reuse it.
**Ask your AI:** "In `app/jobs/queue.py`, create the arq Redis pool once at app startup and reuse it in `enqueue_report` instead of calling `create_pool` on every request. Explain what you changed."
**Evidence:** `app/jobs/queue.py:6`

### VC-03 · Low · Fund access rests on one check with one test

**What we found.** Every fund route depends on a single access check, and only one test covers it. A future route could forget the check without anyone noticing.
**Fix.** Add tests for every fund route, including signed-out and no-access users.
**Ask your AI:** "Add pytest tests for `require_fund_access` covering a user with access, a user without access, and a signed-out user, for every route under `/funds/{fund_id}`. Explain what each test checks."
**Evidence:** `app/auth.py:20–22`, `tests/test_reports.py:1–3`

### VC-04 · Low · No automatic scanning for vulnerable packages

**What we found.** Nothing checks the app's packages for known vulnerabilities. A risky dependency could ship unnoticed.
**Fix.** Add dependency scanning to the automated checks.
**Ask your AI:** "Add a step to `.github/workflows/ci.yml` that runs `pip-audit` and fails the build on high-severity findings. Explain what you changed."
**Evidence:** `.github/workflows/ci.yml` [no dependency scanning step]

### VC-05 · Low · Production deploys depend on manual steps

**What we found.** The README describes deploying, but the steps aren't automated in the repo. A release depends on someone remembering them correctly.
**Fix.** Automate staging deploys and add a manual promote-to-production workflow.
**Ask your AI:** "Add a GitHub Actions workflow that deploys `main` to the Fly staging app and a manually triggered workflow that promotes to production. Explain what you changed."
**Evidence:** `README.md` [deploy notes only]

## Action plan

| ID | Fix | Severity | Effort |
|---|---|---|---|
| VC-01 | Write report requests and changes to the audit table | Medium | S |
| VC-02 | Reuse one job-queue connection | Medium | S |
| VC-03 | Add access tests for every fund route | Low | S |
| VC-04 | Add dependency scanning to CI | Low | S |
| VC-05 | Put deploy steps in CI workflows | Low | M |


## Scope, method, and limits

All application code, configuration, migrations, tests, and the CI workflow were reviewed. The review combined an automated signal scan with a read of the routes, authentication, database setup, and deployment files.

This is a static review of the code and its configuration. It isn't a penetration test, it can't see how your live hosting and database are configured, and a good score isn't a security certification. Treat it as an input to your own risk decisions. Confirm in the database provider's dashboard that the daily backups and 7-day point-in-time recovery described in the README are on, and run a simple load test before a firm-wide rollout.
