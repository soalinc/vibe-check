---
name: vibe-check
description: Audits a codebase for enterprise readiness and returns a plain-language scorecard with a readiness score out of 100 and a result of passed, improvements recommended, or failed across ten vectors (login, permissions, secrets, code safety, environments, backups, concurrency, elasticity, audit trail, ownership). Use this whenever someone asks whether an app, prototype, internal tool, or vibe-coded project is safe, secure, production-ready, scalable, or ready to share with colleagues or clients, or asks for a security review, readiness check, or "vibe check" of a repo, even if they don't use those exact words.
---

# Vibe check

Vibe check reviews a codebase and answers one question: is this app ready to be used by more people than the person who built it?

Apps built quickly with AI usually work. What they tend to miss is everything the builder never asked for: company sign-in, rules about who can see which records, keys kept out of the code, separate test and live versions, backups, a record of who did what, and a way to serve many people at once. The AI builds what it's asked for, and most builders only ask about the screens. This skill looks for exactly those gaps.

The reader is usually not an engineer. It is the person who built the app with AI, or an executive deciding whether to let it spread. Write the scorecard for them. Engineers get file and line evidence under each finding.

## Ground rules

These protect the user and keep the review credible.

- **Read only.** Don't edit files, install packages, run the app, run migrations, or connect to any database or service. The user asked for a review, not changes, and a review that alters what it reviews can't be trusted.
- **Never print a secret.** When you find a key, token, or password, report its type, file, and line, and mask the value (first four characters, then `…`). A scorecard gets forwarded; a leaked key in it would cause the very harm it warns about.
- **Evidence for every score.** Each finding cites a file and line, or names the file that should exist and doesn't. Take line numbers from the scanner output or `grep -n`, not from memory, because an engineer following a wrong reference stops trusting the rest. If you can't find evidence either way, say the vector couldn't be assessed rather than guessing.
- **State the limits.** This is a static review of the code and its configuration. It isn't a penetration test, it can't see how the live infrastructure is configured, and a good score isn't a security certification. The report says so in one plain sentence.

## Workflow

1. **Map the app.** List the repo's top level and read the manifest files (`package.json`, `requirements.txt`, `pyproject.toml`, `go.mod`, `Gemfile`, and similar), deployment files (`Dockerfile`, `vercel.json`, `netlify.toml`, `fly.toml`, `render.yaml`, Kubernetes or Terraform files, CI workflows), and database files (migrations, `supabase/`, `prisma/schema.prisma`, ORM models). Note the stack, where the frontend and backend live, which database and hosted services it uses, and who the app seems to be for.

2. **Run the scanner.** It collects deterministic signals quickly and consistently:
   ```bash
   python3 <skill-dir>/scripts/scan.py <repo-path> > /tmp/vibe-check-signals.json
   ```
   It only reads files and masks anything that looks like a secret. Treat its output as leads, not conclusions: open each flagged file and confirm the finding in context before scoring it. A match in a test fixture, an example file, or a comment is not a finding. If Python isn't available, do the same checks by reading and searching the code.

3. **Score each vector and record findings.** Read `references/vectors.md` for what to check in each of the ten vectors, the scoring checklist that turns each vector into a percentage, the readiness score, and the severity scale. Look beyond the scanner: permissions logic, how sessions are stored, and whether slow work happens inside a request all need reading the code, not pattern matching. Record each problem as a finding with a severity, and merge evidence that shares a root cause into one finding.

4. **Decide the result.** Use the rules in `references/vectors.md`: any critical finding means the app failed, and any high finding means improvements are recommended. One open door matters more than eight strong walls, so a single critical finding decides the result however well the rest scores.

5. **Record the scope.** Note the repository, the branch and commit (`git rev-parse --abbrev-ref HEAD` and `git rev-parse --short HEAD`, both read-only), and the date. The renderer adds the Vibe check version from the `VERSION` file next to this skill. If the user shares an earlier Vibe check report for the same app, compare against it and list what was fixed, what is still open, and what is new.

6. **Write the report.** Follow `references/report-template.md` exactly. Save it as `vibe-check-report.md` in the location the user asked for, or in the current working folder if they didn't say. Don't write it inside the repo being reviewed unless the user asks, since that would change what was reviewed.

7. **Render the branded version.** Turn the markdown into a single self-contained HTML file in the Soal Labs design, with fonts, logo, and the disclaimer built in:
   ```bash
   python3 <skill-dir>/scripts/render_report.py vibe-check-report.md vibe-check-report.html
   ```
   Give the user both files: the HTML to read, forward, or print to PDF from any browser, and the markdown to paste into a ticket or pull request. If Python isn't available, give the markdown alone and say the branded version needs Python. Don't add your own disclaimer text to the markdown; the renderer adds the standard one at the bottom.

## Calibration

The skill is only useful if people believe its results, so aim for accuracy in both directions.

- Don't cry wolf. A personal tool with no login that only its builder uses can pass if it touches no sensitive data. Score what the app needs for the use it's headed toward, and say which use you assumed.
- Don't wave things through. "It's only internal" doesn't make an exposed admin key acceptable.
- When the intended audience is unclear, assume it will be shared with a team, and state that assumed use in the report's "Assumed use" line so the reader knows what the result was judged against.
- Keep the language plain. Write "anyone with the link can read the client table," not "missing RLS policy on public schema." Put the technical term in the evidence line.
