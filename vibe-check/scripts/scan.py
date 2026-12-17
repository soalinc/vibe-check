#!/usr/bin/env python3
"""Vibe check signal scanner.

Read-only. Walks a repository and prints JSON with leads for each vector:
stack inventory, and line-level signals with file, line and a masked excerpt.
Signals are leads, not verdicts: confirm each one by reading the file.

Usage: python3 scan.py <repo-path>
Standard library only. Never prints a secret value in full.
"""
import json
import os
import re
import sys

SKIP_DIRS = {
    ".git", "node_modules", "dist", "build", ".next", ".nuxt", "out", "coverage",
    ".venv", "venv", "env", "__pycache__", ".turbo", ".cache", "vendor", ".vercel",
    ".svelte-kit", "target", ".idea", ".vscode",
}
TEXT_EXT = {
    ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".py", ".rb",
    ".go", ".java", ".kt", ".php", ".cs", ".sql", ".json", ".yaml", ".yml", ".toml",
    ".env", ".sh", ".html", ".rules", ".prisma", ".tf", ".ini", ".cfg", ".md", "",
}
MAX_BYTES = 1_000_000
TEST_HINT = re.compile(r"(^|/)(tests?|__tests__|spec|fixtures?|examples?|mocks?)(/|$)|\.(test|spec)\.", re.I)
CLIENT_HINT = re.compile(r"(^|/)(src/(app|pages|components|routes)|app/|pages/|components/|public/|client/|frontend/|web/)", re.I)
SERVER_HINT = re.compile(r"(^|/)(api|server|backend|functions|supabase/functions|routes/api)(/|$)|\.server\.|route\.(t|j)s$|middleware\.", re.I)

SECRET_VALUE = re.compile(r"(['\"`])([A-Za-z0-9_\-\.\/\+=:]{16,})\1")
SECRET_PATTERNS = [
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("private_key_block", re.compile(r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("stripe_live_secret", re.compile(r"sk_live_[0-9A-Za-z]{10,}")),
    ("ai_provider_key", re.compile(r"\bsk-(ant-|proj-)?[A-Za-z0-9_\-]{20,}")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("slack_token", re.compile(r"\bxox[abposr]-[A-Za-z0-9\-]{10,}")),
    ("connection_string_with_password", re.compile(r"\b(postgres(ql)?|mysql|mongodb(\+srv)?|redis)://[^\s:'\"]+:[^\s@'\"]{4,}@")),
    ("hardcoded_secret_assignment", re.compile(
        r"(?i)\b(api[_-]?key|secret|token|passw(or)?d|service[_-]?role[_-]?key|private[_-]?key)\w*\s*[:=]\s*['\"`][^'\"`\s]{12,}['\"`]")),
]
PLACEHOLDER = re.compile(r"(?i)(your[_-]|xxx|changeme|example|placeholder|<|\$\{|process\.env|os\.environ|getenv|dummy|test[_-]?key)")
PUBLIC_SECRET_ENV = re.compile(r"\b(NEXT_PUBLIC_|VITE_|REACT_APP_|EXPO_PUBLIC_|PUBLIC_)\w*(SECRET|SERVICE_ROLE|PRIVATE|PASSWORD|ADMIN)\w*")
SERVICE_ROLE = re.compile(r"(?i)service[_-]?role")

LINE_RULES = [
    # vector, rule, regex, where ("any" | "app" = skip tests)
    ("permissions", "permissive_policy_true", re.compile(r"(?i)\b(using|with\s+check)\s*\(\s*true\s*\)"), "any"),
    ("permissions", "security_definer_function", re.compile(r"(?i)security\s+definer"), "any"),
    ("permissions", "firebase_rules_open", re.compile(r"allow\s+(read|write|read,\s*write)\s*:\s*if\s+true"), "any"),
    ("permissions", "rls_disabled", re.compile(r"(?i)disable\s+row\s+level\s+security"), "any"),
    ("login", "plain_password_compare", re.compile(r"(?i)password\s*(===|==)\s*['\"`\w]"), "app"),
    ("login", "client_side_only_gate", re.compile(r"(?i)(localStorage|sessionStorage)\.(getItem|setItem)\(\s*['\"](is)?(auth|logged|admin|token|user)", ), "app"),
    ("code_safety", "sql_built_from_strings", re.compile(r"(?i)(query|execute|raw|unsafe)\w*\(\s*(f['\"]|[`'\"][^`'\"]*(select|insert|update|delete)[^`'\"]*(\$\{|['\"]\s*\+))"), "app"),
    ("code_safety", "sql_template_literal", re.compile(r"(?i)(query|execute|raw|unsafe)\w*\(\s*`[^`]*(select|insert|update|delete)[^`]*\$\{"), "app"),
    ("code_safety", "python_sql_format", re.compile(r"(?i)execute\(\s*['\"][^'\"]*(select|insert|update|delete)[^'\"]*['\"]\s*(%|\.format\()"), "app"),
    ("code_safety", "raw_html_injection", re.compile(r"dangerouslySetInnerHTML|\.innerHTML\s*=|v-html=|\{@html"), "app"),
    ("code_safety", "dynamic_code_execution", re.compile(r"\beval\(|new Function\(|subprocess\.\w+\([^)]*shell\s*=\s*True|os\.system\(|child_process|\bexec\(\s*`"), "app"),
    ("code_safety", "cors_any_origin", re.compile(r"(?i)(origin\s*:\s*['\"]\*['\"]|Access-Control-Allow-Origin['\"]?\s*[:,]\s*['\"]\*|allow_origins\s*=\s*\[\s*['\"]\*)"), "app"),
    ("backups", "destructive_statement", re.compile(r"(?i)(\bdrop\s+table|\btruncate\s+table|deleteMany\(\s*\{?\s*\}?\s*\)|\.delete\(\)\s*\.(neq|gte|not)\(|\bdrop\s+database)"), "app"),
    ("concurrency", "blocking_call", re.compile(r"\b(readFileSync|writeFileSync|execSync|spawnSync)\b|\btime\.sleep\("), "app"),
    ("concurrency", "sync_http_in_python", re.compile(r"\brequests\.(get|post|put|delete|patch)\("), "app"),
    ("concurrency", "unbounded_query", re.compile(r"(?i)\.(findMany|findAll)\(\s*\)|select\s+\*\s+from\s+\w+\s*['\"`;]"), "app"),
    ("concurrency", "ai_or_pdf_call_inline", re.compile(r"(?i)(messages\.create|chat\.completions\.create|responses\.create|generateText\(|streamText\(|puppeteer\.launch|pdfkit|html-pdf|reportlab)"), "app"),
    ("elasticity", "in_memory_sessions", re.compile(r"MemoryStore|express-session|session\(\s*\{|SESSION_TYPE\s*=\s*['\"]filesystem"), "app"),
    ("elasticity", "local_disk_uploads", re.compile(r"diskStorage\(|multer\(\s*\{\s*dest|UPLOAD_FOLDER|fs\.writeFile\("), "app"),
    ("elasticity", "dev_server_in_production", re.compile(r"app\.run\([^)]*debug\s*=\s*True|\"start\"\s*:\s*\"(next dev|nodemon|vite)\b|uvicorn[^\n]*--reload|flask run"), "any"),
    ("elasticity", "module_level_cache", re.compile(r"^(const|let|var)\s+\w*(cache|store|sessions|queue|jobs)\w*\s*(:\s*[^=]+)?=\s*(new Map\(|\{\}|\[\])|^\w*(cache|sessions|jobs|queue)\w*\s*(:\s*\w+)?\s*=\s*(\{\}|\[\]|dict\(\))", re.I), "app"),
    ("audit", "sensitive_value_logged", re.compile(r"(?i)(console\.(log|info|debug)|logger?\.\w+|print)\([^)]*(password|token|secret|ssn|api_?key)"), "app"),
]

DEP_GROUPS = {
    "auth": ["next-auth", "@auth/", "@clerk/", "passport", "firebase/auth", "@auth0/", "@okta/", "@azure/msal", "supabase.auth", "lucia", "better-auth", "django.contrib.auth", "flask_login", "flask-login", "authlib", "devise", "workos", "oidc", "saml"],
    "sso": ["@okta/", "@azure/msal", "saml", "oidc", "workos", "auth0", "entra", "google-auth-library", "openid"],
    "password_hash": ["bcrypt", "argon2", "scrypt", "passlib"],
    "validation": ["zod", "yup", "joi", "pydantic", "marshmallow", "class-validator", "valibot"],
    "sanitize": ["dompurify", "sanitize-html", "bleach", "xss"],
    "logging": ["winston", "pino", "bunyan", "structlog", "loguru", "@sentry/", "sentry-sdk", "datadog", "logtail", "opentelemetry"],
    "queue": ["bull", "bullmq", "celery", "rq", "inngest", "@trigger.dev", "sqs", "pg-boss", "agenda", "dramatiq", "temporal"],
    "pooler": ["pgbouncer", "pooler.supabase", ":6543", "prisma accelerate", "@prisma/extension-accelerate", "rds-proxy", "connection_limit", "pool_size", "new Pool("],
    "shared_session_store": ["connect-redis", "connect-pg-simple", "rate-limit-redis", "ioredis", "redis", "@upstash/", "memcached"],
    "rate_limit": ["express-rate-limit", "rate-limiter-flexible", "@upstash/ratelimit", "slowapi", "django-ratelimit", "ratelimit"],
    "timeouts": ["AbortSignal.timeout", "timeout:", "timeout=", "p-retry", "tenacity", "axios-retry"],
    "object_storage": ["@aws-sdk/client-s3", "boto3", "supabase.storage", "@google-cloud/storage", "@vercel/blob", "uploadthing"],
}

def mask(text):
    text = SECRET_VALUE.sub(lambda m: m.group(1) + m.group(2)[:4] + "…" + m.group(1), text)
    for _, pat in SECRET_PATTERNS[:7]:
        text = pat.sub(lambda m: m.group(0)[:4] + "…", text)
    return text[:200]

ALL_NAMES = set()

def walk(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            path = os.path.join(dirpath, name)
            ALL_NAMES.add(os.path.relpath(path, root).replace(os.sep, "/"))
            ext = os.path.splitext(name)[1].lower()
            if ext not in TEXT_EXT and not name.startswith(".env") and name not in ("Dockerfile", "Procfile", "CODEOWNERS"):
                continue
            try:
                if os.path.getsize(path) > MAX_BYTES:
                    continue
                with open(path, "r", encoding="utf-8", errors="ignore") as fh:
                    yield os.path.relpath(path, root).replace(os.sep, "/"), fh.read()
            except OSError:
                continue

def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        sys.exit("usage: scan.py <repo-path>")
    root = os.path.abspath(sys.argv[1])
    signals, files = [], {}
    tables, rls_tables = {}, set()
    for rel, text in walk(root):
        files[rel] = text
    blob = "\n".join(t for r, t in files.items() if not r.endswith((".md",)))

    gitignore = files.get(".gitignore", "")
    for rel, text in files.items():
        is_test = bool(TEST_HINT.search(rel))
        is_md = rel.endswith(".md")
        base = rel.rsplit("/", 1)[-1]
        if base.startswith(".env") and not re.search(r"example|sample|template", base, re.I):
            signals.append({"vector": "secrets", "rule": "env_file_in_repo", "file": rel, "line": None,
                            "excerpt": "env file present; .gitignore covers .env: %s" % bool(re.search(r"^\.env", gitignore, re.M))})
        if is_md:
            continue
        lines = text.splitlines()
        for i, line in enumerate(lines, 1):
            if len(line) > 2000:
                continue
            for rule, pat in SECRET_PATTERNS:
                m = pat.search(line)
                if m and not PLACEHOLDER.search(m.group(0)):
                    signals.append({"vector": "secrets", "rule": rule, "file": rel, "line": i, "excerpt": mask(line.strip()), "in_test": is_test,
                                    "client_side_path": bool(CLIENT_HINT.search(rel)) and not SERVER_HINT.search(rel)})
                    break
            if PUBLIC_SECRET_ENV.search(line):
                signals.append({"vector": "secrets", "rule": "server_secret_with_public_prefix", "file": rel, "line": i, "excerpt": mask(line.strip())})
            if SERVICE_ROLE.search(line) and CLIENT_HINT.search(rel) and not SERVER_HINT.search(rel) and not is_test:
                signals.append({"vector": "permissions", "rule": "service_role_in_client_path", "file": rel, "line": i, "excerpt": mask(line.strip())})
            for vector, rule, pat, where in LINE_RULES:
                if where == "app" and is_test:
                    continue
                if pat.search(line):
                    signals.append({"vector": vector, "rule": rule, "file": rel, "line": i, "excerpt": mask(line.strip())})
        if SERVER_HINT.search(rel) and not is_test:
            for i, line in enumerate(lines, 1):
                if re.search(r"new (Pool|Client)\(|createConnection\(|psycopg2?\.connect\(|create_engine\(", line) and line[:1] in (" ", "\t"):
                    signals.append({"vector": "concurrency", "rule": "db_connection_inside_handler", "file": rel, "line": i, "excerpt": mask(line.strip())})
        if rel.endswith(".sql"):
            for m in re.finditer(r"(?i)create\s+table\s+(if\s+not\s+exists\s+)?([\w\.\"]+)", text):
                name = m.group(2).replace('"', "").split(".")[-1].lower()
                tables[name] = "%s:%d" % (rel, text[:m.start()].count("\n") + 1)
            for m in re.finditer(r"(?i)alter\s+table\s+(only\s+)?([\w\.\"]+)\s+enable\s+row\s+level\s+security", text):
                rls_tables.add(m.group(2).replace('"', "").split(".")[-1].lower())

    for name, where in sorted(tables.items()):
        if name not in rls_tables:
            f, ln = where.rsplit(":", 1)
            signals.append({"vector": "permissions", "rule": "table_without_rls_in_migrations", "file": f, "line": int(ln),
                            "excerpt": "table %s is created but row level security is never enabled in the SQL files" % name})

    names = set(files) | ALL_NAMES
    has = lambda pred: any(pred(n) for n in names)
    deps_text = blob.lower()
    inventory = {
        "files_scanned": len(files),
        "manifests": sorted(n for n in names if n.rsplit("/", 1)[-1] in ("package.json", "requirements.txt", "pyproject.toml", "go.mod", "Gemfile", "pom.xml", "composer.json")),
        "lockfile": has(lambda n: n.rsplit("/", 1)[-1] in ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "poetry.lock", "Pipfile.lock", "uv.lock", "Gemfile.lock", "go.sum")),
        "readme": has(lambda n: re.match(r"(?i)readme", n.rsplit("/", 1)[-1]) is not None),
        "tests": has(lambda n: bool(TEST_HINT.search(n)) and not n.endswith(".md")),
        "ci": has(lambda n: n.startswith(".github/workflows/") or n in (".gitlab-ci.yml", "azure-pipelines.yml", "bitbucket-pipelines.yml")),
        "codeowners": has(lambda n: n.endswith("CODEOWNERS")),
        "typescript": has(lambda n: n.endswith("tsconfig.json")),
        "dockerfile": has(lambda n: n.rsplit("/", 1)[-1] == "Dockerfile"),
        "docker_healthcheck": "healthcheck" in deps_text,
        "deploy_config": sorted(n for n in names if re.search(r"(vercel\.json|netlify\.toml|fly\.toml|render\.yaml|app\.yaml|Procfile|serverless\.ya?ml|\.tf$|k8s/|helm/|cloudbuild)", n)),
        "autoscaling_hint": bool(re.search(r"horizontalpodautoscaler|min_machines_running|auto_?scal|max_?instances|minscale|maxscale", deps_text)),
        "migrations": sorted({n.rsplit("/", 1)[0] for n in names if re.search(r"(migrations?/|supabase/migrations/|prisma/migrations/|alembic/versions/)", n)}),
        "gitignore_covers_env": bool(re.search(r"^\.env", gitignore, re.M)),
        "sql_tables_found": len(tables),
        "sql_tables_with_rls": len(rls_tables & set(tables)),
        "libraries_detected": {g: sorted({k for k in keys if k.lower() in deps_text}) for g, keys in DEP_GROUPS.items()},
    }
    counts = {}
    for s in signals:
        counts[s["vector"]] = counts.get(s["vector"], 0) + 1
    out = {"repo": os.path.basename(root), "inventory": inventory, "signal_counts": counts,
           "signals": signals[:400], "truncated": len(signals) > 400,
           "note": "Leads only. Confirm each in context; test fixtures, examples and comments are not findings."}
    json.dump(out, sys.stdout, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    main()
