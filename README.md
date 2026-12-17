# Vibe check

A Claude skill that reviews a codebase and tells you, in plain language, whether an app is ready to be used by more people than the person who built it.

AI coding tools are very good at building what you ask for. Most people building an internal tool ask about the screens and the workflow, so that's what they get: a working front end and a database. What usually goes missing is everything nobody asked for, such as company sign-in, rules about who can see which records, keys kept out of the code, separate test and live versions, backups, and a way to serve many people at once. Vibe check looks for exactly those gaps.

It's written for the person who built the app and for the executive deciding whether to let it spread. Engineers get file and line references in an appendix.

## What it checks

Ten vectors in four groups. Each is scored as a percentage from a short checklist, and the vectors combine into a readiness score out of 100, with the access vectors weighted double.

| Group | Vector | The question |
|---|---|---|
| Access | Login | Does it use company sign-in? |
| Access | Permissions | Can people only see what they should? |
| Access | Secrets | Are keys kept out of the code? |
| Safety | Code safety | Does it guard against common attacks? |
| Safety | Environments | Are test and live kept separate? |
| Safety | Backups and recovery | Could you undo a mistake? |
| Scale | Concurrency | Can it serve many people at the same time? |
| Scale | Elasticity | Can it grow and shrink with demand? |
| Operations | Audit trail | Is there a record of who did what? |
| Operations | Ownership | Could someone else maintain it? |

## What you get

Two files: a branded HTML report you can read in any browser, forward, or print to PDF, and the same report in markdown for tickets and pull requests. The report is shaped like a professional audit report:

- **Executive summary.** A result of passed, improvements recommended, or failed, with the reasoning, a count of findings by severity, the key risks, and the scope: which repository, which commit, which date, and the use it was judged against.
- **Readiness score and scorecard.** An overall score out of 100, plus each vector's percentage with one plain line and links to the findings behind it.
- **Findings, most severe first.** Each one is a card that holds everything in one place: what was found, why it matters, what good looks like, the fix, a prompt you can paste into your AI coding tool, and the file and line evidence.
- **Action plan.** Every fix in priority order with its severity and effort.
- **Scope, method, and limits.** Run it again after fixing things and share the earlier report, and it lists what's been fixed, what's still open, and what's new.

Severity runs from critical to low, judged by how likely a problem is to be exploited and how bad the result would be. Any critical finding means the app fails; any high finding means improvements are recommended.

See `examples/` for two sample reports, one that failed and one that passed. Both were run on small fictional apps built for testing.

## Install

**Claude apps:** download `vibe-check.skill` from the releases on this page and upload it where you manage skills.

**Claude Code:** copy the `vibe-check` folder into `~/.claude/skills/`.

## Use

Point Claude at a repository and ask, for example:

- "Run a vibe check on this repo."
- "Is this app safe to share with my team?"
- "Before I roll this out to the deal team, is it enterprise ready?"

## How it works and what it won't do

Vibe check is read-only. It never edits your code, installs packages, runs the app, or connects to a database. A small Python script (standard library only) collects signals such as keys in the code or tables without access rules, and Claude confirms each one by reading the code in context before scoring it. Secrets are always masked in the report.

It's a static review, not a penetration test. It can't see how your live hosting and database are configured, and a good score isn't a security certification. Treat it as a first check that tells you what to fix and when to bring in an engineer.

## About

Built by [Soal Labs](https://soallabs.com), a data and AI firm working with private capital.

Every report states at the bottom that it was generated automatically by Vibe check. It isn't an assessment, audit, or certification by Soal Labs, and it comes with no warranty.

## License

The code and instructions are released under the MIT License. The Geist fonts are under the SIL Open Font License. The Soal Labs name, logo, and other brand assets in `vibe-check/assets/brand/` are trademarks of Soal Labs and aren't covered by the MIT License; if you fork Vibe check, remove or replace them before distributing reports under another name.
