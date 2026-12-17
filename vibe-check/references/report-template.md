# Report template

The report follows the shape of a professional audit report: an executive summary that stands on its own, a severity-ordered list of findings where each finding is complete in one place, an action plan someone can track, and an explicit scope. Keep it to three or four pages. Plain language throughout; technical terms go in the evidence lines.

Use this structure exactly.

```markdown
# Vibe check: <app name>

## Executive summary

**Result: <Passed | Improvements recommended | Failed>.** <Two to four sentences: the overall conclusion, why the result landed where it did, and what should happen next.>

**Readiness score: <0–100>/100**

| Critical | High | Medium | Low |
|---|---|---|---|
| <n> | <n> | <n> | <n> |

## Scorecard

| Area | Score | In plain terms | Findings |
|---|---|---|---|
| Login | <0–100%, or n/a> | <one short line> | <IDs or "none"> |
| Permissions | | | |
| Secrets | | | |
| Code safety | | | |
| Environments | | | |
| Backups and recovery | | | |
| Concurrency | | | |
| Elasticity | | | |
| Audit trail | | | |
| Ownership | | | |

**Assumed use**
<One or two sentences: who the app was judged for, e.g. "Shared with a deal team of 10–20 colleagues." Then how the result would change for a different use.>

| Scope | |
|---|---|
| Repository | <name or path> |
| Version reviewed | <branch and commit hash from `git rev-parse --short HEAD`, or "not a git repository"> |
| Date | <date of the review> |

## Findings

**Key risks**
- <The two or three findings that matter most, in plain language, each with its ID: "Anyone can read every client record (VC-01).">

<Every finding as a card, most severe first. Critical findings use all five rows below. High, medium, and low findings merge "What we found" and "Why it matters" into one "What we found" row of two sentences, which keeps the report readable:>

### VC-01 · <Critical | High | Medium | Low> · <Short title in plain language>

**What we found.** <The condition: what the code does today, in one or two sentences.>
**Why it matters.** <The effect: what could go wrong and who would be affected. Critical findings only.>
**Fix.** <What good looks like and the specific change, in one or two sentences: "Browser code should only ever hold the public key. Move privileged queries to server routes and replace the exposed key.">
**Ask your AI:** "<a prompt the builder can paste into their AI coding tool>"
**Evidence:** `path/file.ts:42`, `path/other.sql:8` <technical term in brackets where useful, e.g. [missing row level security]>

<If there are no findings at all, write "No findings." under the heading.>

## Action plan

| ID | Fix | Severity | Effort |
|---|---|---|---|
| VC-01 | <short action> | Critical | <S, M, or L> |

Critical items should be fixed before the app is shared with anyone; high items before it's shared with a team.

## Scope, method, and limits

<Two or three sentences: what was reviewed (which folders and files), what was excluded (for example vendored code, test fixtures), and how (the signal scan plus a read of the code by Claude).>

This is a static review of the code and its configuration. It isn't a penetration test, it can't see how your live hosting and database are configured, and a good score isn't a security certification. Treat it as an input to your own risk decisions. <One or two specific things to confirm outside the code.>

<Only if the user provided an earlier Vibe check report for this app:>
**Changes since the last review (<date of the earlier report>):** <table of earlier finding IDs with status: fixed, still open, or changed severity, plus any new findings.>
```

## Writing guidance

- **One home per finding.** Everything about a finding sits under its ID: what was found (the condition), why it matters (the effect), the fix with the standard it should meet (the criteria and the corrective action), the prompt, and the evidence. The scorecard and action plan refer to the ID; they don't restate the finding.
- **Merge related evidence.** If the same root cause shows up in three files, that is one finding with three evidence references, not three findings.
- **"Ask your AI" prompts** must work when pasted as-is by a non-engineer. Keep them under about 35 words: name the file and the outcome, and ask the AI to explain what it changed. Example: "Turn on row level security for the `clients` table in `supabase/migrations/001_init.sql` and add a policy so each signed-in user can only read rows where `owner_id` matches their user id. Explain what you changed."
- **Effort:** S is under an hour of AI-assisted work, M is up to a day, and L needs design decisions or an engineer.
- **Mask secrets** in evidence: first four characters, then "…".
- **Length:** keep each line in a finding to one or two sentences. Each finding starts on a fresh page in print if it won't fit in the space left, so short cards keep the report compact. If an app has more than about fifteen findings, merge low findings that share a root cause rather than dropping any.
- **Branded version:** after saving the markdown, render it with `python3 <skill-dir>/scripts/render_report.py vibe-check-report.md vibe-check-report.html` and give the user both files. The renderer depends on this exact structure (the `**Result:**` and `**Readiness score:**` lines, the scope table, the `### VC-NN · Severity · Title` headings, and the bold row labels), so keep to it.
