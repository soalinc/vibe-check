# Vibe check: deal-tracker

## Executive summary

**Result: Failed.** Don't share this app beyond the person who built it. Anyone who opens it can read, change, or delete every client and deal record, and the keys to the database are in the code. Rotate the exposed keys today, then work through the six critical findings before anyone else uses it.

**Readiness score: 5/100**

| Critical | High | Medium | Low |
|---|---|---|---|
| 6 | 4 | 4 | 1 |

## Scorecard

| Area | Score | In plain terms | Findings |
|---|---|---|---|
| Login | 0% | No real sign-in; the password sits in the page | VC-04 |
| Permissions | 0% | Anyone can read or change client and deal records | VC-01, VC-03 |
| Secrets | 0% | Admin key, AI key, and database password are in the code | VC-01, VC-02 |
| Code safety | 20% | Search can attack the database; notes can carry scripts | VC-05, VC-07 |
| Environments | 0% | One set of settings pointing at the live database | VC-13 |
| Backups and recovery | 25% | Structure is tracked, but one call deletes all deals | VC-06 |
| Concurrency | 10% | AI calls run one by one while the user waits | VC-09, VC-11, VC-12 |
| Elasticity | 0% | Uploads and summaries live on one server | VC-08 |
| Audit trail | 0% | No record of who did what; the AI key is logged | VC-10, VC-14 |
| Ownership | 10% | No README, tests, or pinned versions | VC-15 |

**Assumed use**
Shared with a deal team of 10–20 colleagues. It would still fail for personal use, because the keys and client data are exposed to anyone who finds the app.

| Scope | |
|---|---|
| Repository | deal-tracker |
| Version reviewed | master @ 8bd3440 |
| Date | 17 Dec 2026 |

## Findings

**Key risks**
- Every visitor's browser holds an admin key that bypasses all database protections, so anyone can read or delete everything (VC-01).
- There's no real login: the password is written into the page, and "admin" is a setting the browser grants itself (VC-04).
- One unprotected address deletes every deal, with no sign-in or confirmation (VC-06).

### VC-01 · Critical · The browser holds an admin key to the database

**What we found.** The app creates its database connection in browser code using the service-role key, which skips every access rule.
**Why it matters.** Anyone who opens the app can copy the key from their browser and read, change, or delete every table, including client contact details.
**Fix.** Browser code uses only the public key, and admin keys stay on the server. Use the public key in the browser, move privileged queries to server routes, and replace the exposed key.
**Ask your AI:** "In `lib/supabase.ts`, use the public anon key instead of the service role key, and move anything needing elevated access into server-only API routes. Explain what you changed."
**Evidence:** `lib/supabase.ts:6`, `.env.local:2` [service-role key exposed via `NEXT_PUBLIC_` prefix]

### VC-02 · Critical · Real keys and the database password are saved in the code

**What we found.** The settings file with the admin key, the AI provider key, and the database password is committed to the repository, and there is no rule to keep it out.
**Why it matters.** Anyone with a copy of the code, now or later, can use these credentials, run up AI costs, or connect straight to the database.
**Fix.** Secrets live in the hosting platform's settings; the repo holds only an example file with placeholders. Rotate all three credentials, remove the file from the repo, and add a `.gitignore`.
**Ask your AI:** "Remove `.env.local` from the repo, add a `.gitignore` excluding `.env*` files, and create `.env.example` with placeholders. List the keys I need to rotate."
**Evidence:** `.env.local:2–4` [service-role JWT `eyJh…`, AI key `sk-a…`, Postgres URL with password `post…`]

### VC-03 · Critical · Client and deal tables have no access rules

**What we found.** The `clients` and `deals` tables are created without access rules, and the `notes` table has a rule that lets anyone read every note.
**Why it matters.** Even after VC-01 is fixed, anyone with the public key, which ships in the browser, can read every client and deal.
**Fix.** Every table with company data has access rules turned on, limiting each user to the records they should see. Add a migration that turns on access rules for all three tables with policies tied to the signed-in user.
**Ask your AI:** "Write a migration that enables row level security on `clients`, `deals`, and `notes`, drops the `using (true)` policy, and limits each signed-in user to their assigned clients. Explain each policy in plain English."
**Evidence:** `supabase/migrations/001_init.sql:1`, `:8`, `:23` [RLS never enabled on `clients`, `deals`; permissive `select using (true)` on `notes`]

### VC-04 · Critical · There's no real login

**What we found.** The login page compares what's typed to a password written into the page, then stores an "admin" flag in the browser that the rest of the app trusts.
**Why it matters.** Anyone can read the password in the page source or set the flag themselves, and the server never checks who is asking.
**Fix.** Sign-in with company accounts, checked by the server on every request. Replace the password check with the database platform's sign-in tied to company accounts, and check the session in every server route.
**Ask your AI:** "Replace the hard-coded password in `app/login/page.tsx` with Supabase Auth and company sign-in, check the session in every API route, and remove the `isAdmin` flag. Explain what you changed."
**Evidence:** `app/login/page.tsx:7–8`, `components/DealNotes.tsx:8` [client-side-only authorization]

### VC-05 · Critical · The search box can be used to attack the database

**What we found.** The search route puts whatever the user types directly into a database command.
**Why it matters.** A crafted search can read or change any table, bypassing every other protection.
**Fix.** User input is passed to the database as a separate value, never stitched into the command. Use a parameterized query.
**Ask your AI:** "In `app/api/search/route.ts`, use a parameterized query and create the database pool once outside the handler. Explain what you changed."
**Evidence:** `app/api/search/route.ts:6` [SQL injection via template literal]

### VC-06 · Critical · One unprotected address deletes every deal

**What we found.** A reset route deletes all deals and requires no sign-in or confirmation.
**Why it matters.** Anyone who finds the address, or an AI agent testing the app, can wipe the deal table in one request.
**Fix.** Destructive actions are limited to admins, confirmed, logged, and reversible. Delete the route, or restrict it to signed-in admins with a confirmation step and a backup taken first.
**Ask your AI:** "Delete `app/api/admin-reset/route.ts`, or limit it to signed-in admins with a typed confirmation and a log entry. Explain what you changed."
**Evidence:** `app/api/admin-reset/route.ts:3` [unauthenticated mass delete]

### VC-07 · High · Notes can carry malicious scripts

**What we found.** Note text is inserted into the page as raw HTML. Anyone who can write a note can make it run code in a colleague's browser when they open the deal.
**Fix.** User content is shown as text, or cleaned before it's shown as HTML. Render notes as plain text or sanitize them first.
**Ask your AI:** "In `components/DealNotes.tsx`, render notes as plain text instead of `dangerouslySetInnerHTML`, or sanitize them with DOMPurify. Explain what you changed."
**Evidence:** `components/DealNotes.tsx:11` [stored XSS]

### VC-08 · High · Uploads and summaries are kept on one server

**What we found.** Uploaded files are saved to the server's own disk, and summaries are cached in the server's memory. Files disappear on the next deploy, and once a second copy of the app runs, users will see missing files and inconsistent results.
**Fix.** Files go to shared storage, and shared state lives in a database or cache all copies can reach. Save uploads to the database platform's file storage and remove the in-memory cache.
**Ask your AI:** "Save uploads in `app/api/upload/route.ts` to Supabase Storage instead of `./uploads`, and remove the `cache` object in `app/api/summarize/route.ts`. Explain what you changed."
**Evidence:** `app/api/upload/route.ts:8`, `app/api/summarize/route.ts:6`

### VC-09 · High · AI summaries run one at a time while the user waits

**What we found.** The summarize route loops through deals, calling the database and the AI model one after another inside the request, with no time limit. A request for 20 deals can take minutes and time out, and a few users doing this at once will tie up the server.
**Fix.** Slow work runs in the background or in parallel with a limit, and every outside call has a timeout. Run the calls in parallel with a cap and a timeout, or move them to a background job.
**Ask your AI:** "In `app/api/summarize/route.ts`, run summaries five at a time with a 30-second timeout per AI call. Explain what you changed."
**Evidence:** `app/api/summarize/route.ts:12–14`

### VC-10 · High · The AI key is written to the logs

**What we found.** Each summary writes the AI provider key to the server log in plain text. Anyone with access to logs, including hosting support staff and log tools, can copy the key.
**Fix.** Logs never contain secrets or personal data. Remove the key from the log line and rotate the key.
**Ask your AI:** "Remove `ANTHROPIC_API_KEY` from the log line in `app/api/summarize/route.ts` and check for other secrets in logs. Explain what you changed."
**Evidence:** `app/api/summarize/route.ts:16`

### VC-11 · Medium · Every search opens a new database connection

**What we found.** The search route creates a fresh connection pool on every request. Under load the database runs out of connections and searches start failing.
**Fix.** Connections should come from one shared pool, created once. Move the pool outside the handler.
**Ask your AI:** "In `app/api/search/route.ts`, create the `pg` Pool once at module level and reuse it in the handler. Explain what you changed."
**Evidence:** `app/api/search/route.ts:5` [connection per request]

### VC-12 · Medium · Each summary request reads a file in a way that blocks the server

**What we found.** The summarize route reads its prompt template from disk with a blocking call on every request. While it reads, the server can't serve anyone else.
**Fix.** Read the template once when the app starts, or use the non-blocking version.
**Ask your AI:** "In `app/api/summarize/route.ts`, load `prompts/summary.txt` once at startup instead of calling `readFileSync` in the handler. Explain what you changed."
**Evidence:** `app/api/summarize/route.ts:10` [`readFileSync` in request handler]

### VC-13 · Medium · Test and live aren't separated, and the app runs in development mode

**What we found.** There's one settings file, and it points at the live database; the start command runs the development server. Every experiment touches real data, and the app runs slower and less safely than it should.
**Fix.** Keep separate settings and databases for test and live, and start the app with the production server.
**Ask your AI:** "Change the `start` script in `package.json` to `next start`, and set up separate test and production environment settings with a test database. Explain what you changed."
**Evidence:** `.env.local:4`, `package.json:4` [single environment; `next dev` as start command]

### VC-14 · Medium · No logging or error tracking

**What we found.** Nothing records errors or key actions, apart from scattered console output. Problems go unnoticed until a user reports them.
**Fix.** Add an error tracker and structured logs for sign-ins, data changes, and exports.
**Ask your AI:** "Add error tracking (for example Sentry) and structured logging for sign-ins, data changes, and exports to this Next.js app. Explain what you changed."
**Evidence:** none found [no logging library or error tracking configured]

### VC-15 · Low · No README, tests, or locked dependencies

**What we found.** There's no README, no tests, and no lockfile, and versions are loose ranges. Someone else would struggle to run or safely change the app.
**Fix.** Add a README with run and deploy steps, commit a lockfile, and add basic tests for the API routes.
**Ask your AI:** "Add a README explaining how to run and deploy this app, generate and commit a lockfile, and add basic tests for each API route. Explain what you changed."
**Evidence:** `package.json:5` [no README, tests, or lockfile]

## Action plan

| ID | Fix | Severity | Effort |
|---|---|---|---|
| VC-02 | Rotate keys, remove settings file, add `.gitignore` | Critical | S |
| VC-01 | Take the admin key out of the browser | Critical | M |
| VC-03 | Turn on access rules for all tables | Critical | M |
| VC-04 | Add company sign-in, checked on the server | Critical | M |
| VC-05 | Parameterize the search query | Critical | S |
| VC-06 | Remove or lock down the reset route | Critical | S |
| VC-07 | Render notes as text | High | S |
| VC-08 | Move uploads to shared storage; drop the cache | High | M |
| VC-09 | Parallelize summaries with limits and timeouts | High | M |
| VC-10 | Stop logging the AI key | High | S |
| VC-11 | Share one database connection pool | Medium | S |
| VC-12 | Load the prompt template once at startup | Medium | S |
| VC-13 | Separate test and live; use the production server | Medium | M |
| VC-14 | Add error tracking and structured logs | Medium | S |
| VC-15 | Add a README, lockfile, and basic tests | Low | M |

Critical items should be fixed before the app is shared with anyone; high items before it's shared with a team.

## Scope, method, and limits

All application code, configuration, and SQL in the repository were reviewed; there were no vendored or generated folders to exclude. The review combined an automated signal scan with a read of each flagged file and every API route.

This is a static review of the code and its configuration. It isn't a penetration test, it can't see how your live hosting and database are configured, and a good score isn't a security certification. Treat it as an input to your own risk decisions. Because live keys were found in the code, check your Supabase and AI provider dashboards for unexpected activity, and confirm that daily backups are switched on.
