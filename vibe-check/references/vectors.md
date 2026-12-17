# Vectors, scoring, and result

Ten vectors in four groups. Each vector is scored as a percentage from a short checklist, so the number is traceable rather than a judgment call.

**How to score a vector.** Mark each check in the scoring checklist below as met (1), partly met (0.5), or not met (0), with evidence. A check that doesn't apply to this app is n/a and leaves the calculation; say why. A check you can't confirm from the code (backups set in a hosting dashboard, for example) counts as partly met if the repo documents it and not met if nothing mentions it.

Vector score = points ÷ applicable checks × 100, rounded to the nearest whole number. If every check is n/a, the vector is n/a.

**Readiness score.** A weighted average of the vector scores out of 100, with the three Access vectors counted twice because a gap there exposes data directly. Leave n/a vectors out. The readiness score describes overall posture; the result (passed, improvements recommended, failed) comes from the findings, so an app can score 80 and still fail on one critical finding. When that happens, say so in the summary.

## Contents

- Access: Login, Permissions, Secrets
- Safety: Code safety, Environments, Backups and recovery
- Scale: Concurrency, Elasticity
- Operations: Audit trail, Ownership
- Scoring checklist
- Severity
- Result rules

---

## Access

### 1. Login: does it use company sign-in?

Look for: how users authenticate. Single sign-on (OIDC or SAML through an identity provider such as Okta, Entra ID, Google Workspace, Auth0, Clerk with SSO) scores high. A hosted auth service with email and password scores in the middle. Hand-rolled password storage, no login at all on an app that shows company data, or a shared password checked in the frontend scores low.

Also check: passwords hashed with a slow hash (bcrypt, argon2, scrypt) if stored at all; sessions or tokens that expire; auth enforced on the server, not only by hiding pages in the UI.

### 2. Permissions: can people only see what they should?

The most common serious failure in AI-built apps. Look for:
- **Database access rules.** With Supabase or any Postgres exposed through an auto-generated API, every table that holds user or company data needs row level security turned on (`alter table … enable row level security`) and policies that restrict rows to the right users. Tables created without it are readable by anyone with the public key, which ships in the browser. Also check views and `security definer` functions, which can bypass row rules. Firebase: check the rules file for `allow read, write: if true`.
- **Server-side checks.** API routes that read or change records should check that the signed-in user may access that specific record, not just that someone is signed in.
- **Admin access in the browser.** A service-role or admin key used in frontend code gives every visitor full access. This is a critical finding.

### 3. Secrets: are keys kept out of the code?

Look for: API keys, tokens, passwords, and connection strings written into source files; committed `.env` files (check `.gitignore`); secrets exposed to the browser through public env prefixes (`NEXT_PUBLIC_`, `VITE_`, `REACT_APP_`, `EXPO_PUBLIC_`) when the value is a server secret rather than a publishable key. A publishable key (Supabase anon key, Stripe publishable key, Firebase web config) in the frontend is expected and is not a finding by itself; it becomes one only when the data behind it isn't protected (vector 2).

Never print a secret's value. Report type, file, line, and a masked prefix.

## Safety

### 4. Code safety: does it guard against common attacks?

Look for: user input built into SQL strings instead of parameters; HTML inserted from user input (`dangerouslySetInnerHTML`, `innerHTML`, `v-html`) without sanitizing; `eval` or shell commands built from input; file uploads with no type or size checks; CORS set to allow any origin with credentials; missing input validation on API routes. If a lockfile exists, note whether dependencies look badly out of date, but don't run network audits.

### 5. Environments: are test and live kept separate?

Look for: separate configuration for development and production (env files per environment, separate projects or database URLs); production credentials reachable from development tooling; migrations that run against production from a laptop; CI that builds and checks before deploying versus pushing straight to production. An AI coding agent with a broadly scoped production token is how live databases get deleted.

### 6. Backups and recovery: could you undo a mistake?

Look for: database changes tracked as migration files in the repo rather than made by hand in a dashboard; destructive operations (drop, truncate, mass delete) guarded or absent from app code; any sign of a backup or point-in-time recovery setting in infrastructure config. Most of this lives outside the repo, so a 1 or 2 is common; say what couldn't be confirmed and what to check in the hosting dashboard.

## Scale

### 7. Concurrency: can it serve many people at the same time?

This lives in the code and can be checked well. Look for:
- **Work that blocks the server.** Synchronous file or network calls inside request handlers (`fs.readFileSync`, `execSync`, sync `requests` calls inside `async def`, `time.sleep` in a handler); heavy loops or CPU work on a Node event loop.
- **Slow work done during the request.** Generating PDFs, calling AI models, sending batches of email, or running imports while the user waits, with no background job queue.
- **Database habits.** A new database connection per request instead of a pool or pooler; a query inside a loop over rows (the N+1 pattern); filtering on columns with no index; loading whole tables with no pagination or limit.
- **External calls with no timeout or retry.** One slow service can then stall every request.

### 8. Elasticity: can it grow and shrink with demand?

Partly code, partly configuration. The skill can find readiness signals but can't prove how the live infrastructure behaves, so say so, and recommend a simple load test before a wide rollout for anything scored 2 or above.

Look for:
- **State that pins the app to one server.** Sessions, uploaded files, job state, or caches kept in memory or on local disk, so a second copy of the app wouldn't see them. In-memory session stores (`express-session` with no store, `MemoryStore`), `multer` disk storage with no shared storage, module-level dictionaries used as caches or queues. This is the most common reason these apps fail to scale, and it is very visible in code.
- **Deployment setup.** A container with a health check, a platform that runs multiple instances or autoscales (serverless functions, autoscaling config in `fly.toml`, Kubernetes HPA, Cloud Run, ECS), versus one fixed server.
- **Database limits.** A connection pooler in front of the database (PgBouncer, Supabase pooler, Prisma Accelerate, RDS Proxy) when the app runs many instances or serverless functions; no plan for when connections run out.
- **Development servers in production.** `flask run`, `app.run(debug=True)`, `next dev`, `nodemon`, or `uvicorn --reload` as the start command.

## Operations

### 9. Audit trail: is there a record of who did what?

Look for: structured logging of errors and key actions (sign-in, data changes, exports); an error tracking service; an audit table or log for changes to important records; personal data, tokens, or passwords written to logs (a finding). `console.log` scattered through the code is not an audit trail.

### 10. Ownership: could someone else maintain it?

Look for: a README that explains how to run and deploy it; tests, and whether CI runs them; a lockfile and pinned dependencies; types (TypeScript, type hints); a CODEOWNERS file or any named owner. Someone has to fix it when it breaks and the original builder has moved on.

---

## Scoring checklist

| Vector | Checks |
|---|---|
| **Login** | 1. Company data is only shown after sign-in, enforced by the server. 2. Sign-in uses company single sign-on or a hosted identity provider, not hand-rolled passwords. 3. No passwords in code, and any stored passwords use a slow hash. 4. Sessions or tokens expire and cookies are secure. 5. Every API route checks the session on the server. |
| **Permissions** | 1. Every table or collection holding company data has access rules on, or the database isn't reachable from the browser. 2. No wide-open rules (`using (true)`, `if true`). 3. The server checks the user may access the specific record, not just that someone is signed in. 4. No admin or service-role key in browser code. 5. The app connects to the database with a limited role, not an owner or admin account. |
| **Secrets** | 1. No secrets written into source files. 2. No environment files committed, and `.gitignore` covers them. 3. No server secrets behind public prefixes (`NEXT_PUBLIC_`, `VITE_`, and so on). 4. Secrets are never written to logs. 5. Required settings are documented with placeholders (for example `.env.example`). |
| **Code safety** | 1. Database queries are parameterized. 2. User content is never inserted as raw HTML without sanitizing. 3. User input is never executed as code or shell commands. 4. API inputs are validated. 5. Abuse and supply-chain protections exist: rate limits, sensible CORS, and dependency scanning (partly met if only some). |
| **Environments** | 1. Test and live have separate settings and databases. 2. Production credentials aren't used from development machines or agents. 3. Production runs a production server, not a dev server. 4. Automated checks run before code is deployed. 5. The deploy process is automated or written down. |
| **Backups and recovery** | 1. Database changes are tracked as migrations. 2. Destructive operations are absent from app code or guarded by role and confirmation. 3. Backups or point-in-time recovery are configured or documented. 4. Important data changes can be traced or undone (audit record, soft delete, or history). |
| **Concurrency** | 1. No blocking calls inside request handlers. 2. Slow work (AI calls, PDFs, imports) runs in the background or in bounded parallel. 3. Database connections come from a shared pool, opened once. 4. Queries are bounded: pagination, limits, and indexes on filtered columns. 5. Outside calls have timeouts, and retries where safe. |
| **Elasticity** | 1. Sessions aren't stored in one server's memory. 2. Uploaded files go to shared storage, not local disk. 3. No other state pins the app to one server, and the platform can run several copies. 4. There's a health check and a production start command. 5. Database connections go through a pooler, or there's a plan for connection limits. |
| **Audit trail** | 1. Structured logging of key actions. 2. Error tracking. 3. A lasting record of who changed important data. 4. No secrets or unnecessary personal data in logs. |
| **Ownership** | 1. A README explains how to run and deploy it. 2. Tests exist and run automatically. 3. Dependencies are locked and pinned. 4. A named owner (CODEOWNERS, README, or similar). 5. Typed code or linting. |

## Severity

Every finding gets a severity from how likely it is to be exploited or to fail, and how bad the result would be. These definitions follow the usual likelihood-and-impact approach used in security assessments, written for this kind of app.

| Severity | Definition | Examples |
|---|---|---|
| **Critical** | Sensitive data could be exposed, changed, or destroyed, or the app taken over, by someone with no special access or skill. | An admin or service-role key, or any server secret, reachable from the browser or committed to the repo. A table holding personal, client, or financial data that anyone with the public key can read or change. No authentication on an app or API that exposes company or client data. User input executed as code or built directly into SQL on a route that touches real data. A production credential that can delete the live database, with no separation from development. |
| **High** | Serious harm, but it needs some access or condition first; or the app will break for the people it's meant for. | Authorization checked only in the UI for some routes. Weak session handling. Sessions or uploads kept in one server's memory or disk on an app meant for a team. Slow AI or PDF work inside requests on an app meant for many users. Secrets written to logs. |
| **Medium** | Weakens protection or reliability; harm needs another failure to happen first. | No input validation on a route that already checks permissions. A new database connection per request. No timeouts on external calls. No error tracking. |
| **Low** | Hygiene or best practice; no direct path to harm. | No README or tests. Unpinned dependencies. A development start command on an app that isn't deployed yet. |

Adjust for the assumed use: a gap that is high for an app shared across the company can be low for a tool only its builder uses. Say so in the finding when you adjust.

An Access vector scored below 50 should come with at least one high or critical finding; if it doesn't, recheck the score.

## Result rules

The result comes from the findings, as in a standard audit report:

1. Any critical finding → **Failed**.
2. Otherwise, any high finding → **Improvements recommended**.
3. Otherwise → **Passed**.

The vector scores describe the app's overall posture; they don't decide the result.

What each result means for the reader:

- **Passed:** fine for the assumed use. Keep the listed improvements on the list.
- **Improvements recommended:** fix the high findings before sharing it with a team. Usually days of work, not weeks.
- **Failed:** don't deploy it beyond the builder. Bring in an engineer or the platform team; some fixes need architecture, not patches.

Write the result in sentence case exactly as above. Then say how it would change for a different use: for example, "Passed for personal use; improvements recommended if shared with the deal team."
