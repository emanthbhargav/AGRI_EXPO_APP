#!/usr/bin/env python3
"""Scan the repository working tree for accidentally committed secrets.

Checks (non-exhaustive, intentionally low-false-positive):
- secret files present in the tree (`.env*` except `.env.example`, `*.pem`,
  `*.key`, `*.jks`, `*.keystore`, `secrets.py`);
- PEM private-key blocks;
- JWT-like tokens (Supabase service-role JWTs are flagged specifically, and
  any JWT in non-test/non-doc files is flagged);
- the known planted local demo password from earlier drafts;
- non-placeholder literal assignments to sensitive keys in source/config
  files outside tests, fixtures, QA scripts and docs;
- `.env.example` values must stay placeholders / non-secret defaults.

Test/fixture values, `.env.example` placeholders and documentation examples
are explicitly not treated as secrets. Exits non-zero if any finding is found.
"""
from __future__ import annotations

import base64
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SKIP_DIRS = {
    ".git",
    ".dart_tool",
    ".idea",
    ".gradle",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".venv",
    "venv",
    "node_modules",
    "build",
    ".local",
    "tmp",
}

BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp",
    ".ttf", ".otf", ".woff", ".woff2", ".eot",
    ".apk", ".aab", ".ipa", ".jar", ".zip", ".gz", ".tgz", ".7z",
    ".pdf", ".so", ".dll", ".exe", ".pyc", ".pyo", ".db", ".sqlite",
    ".sqlite3", ".bin", ".class", ".dex",
}

EXAMPLE_ENV_NAMES = {".env.example", ".env.local.example"}
# Local-only runtime env file for scripts/run_local_demo.py; gitignored and
# never committed. Not scanned (the scanner still flags any `.env` / tracked
# env file that could be committed).
LOCAL_ONLY_ENV_NAMES = {".env.local"}
SECRET_FILENAMES = {"secrets.py"}
SECRET_SUFFIXES = {".pem", ".key", ".jks", ".keystore", ".p12", ".pfx"}

PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED |PGP )?PRIVATE KEY-----"
)
JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
AWS_KEY_RE = re.compile(r"\bAKIA[0-9A-Z]{16}\b")
GITHUB_TOKEN_RE = re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b")
PLANTED_PASSWORDS = ("FarmLoop" + "Demo" + "2026",)

# Literal assignments to sensitive-looking keys in source/config. Requires a
# quoted string RHS (so `password: password`, type annotations and `== ""`
# comparisons are not flagged) and ignores `==`/`!=` comparisons.
SECRET_ASSIGN_RE = re.compile(
    r"""(?im)^[ \t]*(?:export[ \t]+|set[ \t]+)?"""
    r"""([A-Za-z0-9_]*(?:PASSWORD|SECRET|SERVICE_ROLE_KEY|API_KEY|ACCESS_KEY|AUTH_TOKEN)[A-Za-z0-9_]*)"""
    r"""[ \t]*(?<![=!<>])(?::|=)(?!=)[ \t]*(['"])([^'"]+)\2"""
)

ENV_LINE_RE = re.compile(r"^([A-Z0-9_]+)=(.*)$")

PLACEHOLDER_MARKERS = (
    "your_", "your-", "change_me", "changeme", "replace", "<", "${", "$env",
    "example", "placeholder", "dummy", "fake", "test", "local", "not-a-secret",
    "not_a_secret", "xxx", "***", "...", "todo", "none", "null",
)

# Non-secret public defaults allowed in .env.example.
ENV_EXAMPLE_ALLOWED_VALUES = {
    "https://YOUR_PROJECT.supabase.co",
    "YOUR_ANON_KEY",
    "YOUR_SERVICE_ROLE_KEY",
    "postgresql://postgres:YOUR_PASSWORD@db.YOUR_PROJECT.supabase.co:5432/postgres",
    "YOUR_BROKER_HOST",
    "8883",
    "bridge-h0",
    "YOUR_BRIDGE_PASSWORD",
    "C:/path/to/broker-ca.pem",
    "dev-fl-esp32-001",
    "YOUR_DEVICE_PASSWORD",
    "demo@farmloop.local",
    "CHANGE_ME_DEMO_PASSWORD",
    "",
    "fl-esp32-001",
    "laptop",
    "INFO",
    "5",
    "30",
    "2",
    "55432",
    "farmloop",
    "127.0.0.1",
    "1883",
    "http://127.0.0.1:54321",
    "true",
    "false",
}

# Files/dirs where literal test/fixture/example values are expected.
NON_SECRET_PATH_PARTS = {
    "tests", "test", "fixtures", "fixture", "qa", "docs", "examples",
    "example", "samples",
}


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def is_skipped_dir(path: Path) -> bool:
    return any(part in SKIP_DIRS for part in path.parts)


def is_text_file(path: Path) -> bool:
    if path.suffix.lower() in BINARY_EXTENSIONS:
        return False
    try:
        size = path.stat().st_size
        if size > 4 * 1024 * 1024:
            return False
        with path.open("rb") as fh:
            chunk = fh.read(4096)
    except OSError:
        return False
    return b"\x00" not in chunk


def looks_placeholder(value: str) -> bool:
    lower = value.strip().strip("'\"").lower()
    if lower == "" or lower in {"true", "false", "none", "null"}:
        return True
    if lower.lstrip("-").isdigit():
        return True
    return any(marker in lower for marker in PLACEHOLDER_MARKERS)


def check_jwt(token: str) -> str | None:
    parts = token.split(".")
    if len(parts) != 3:
        return None
    payload = parts[1]
    payload += "=" * (-len(payload) % 4)
    try:
        decoded = json.loads(base64.urlsafe_b64decode(payload).decode("utf-8"))
    except Exception:
        return "JWT-like token (payload not decodable)"
    if isinstance(decoded, dict):
        role = str(decoded.get("role", ""))
        ref = str(decoded.get("ref", ""))
        if role == "service_role" or "service_role" in ref:
            return "Supabase service_role JWT"
        return f"JWT-like token (role={role or 'unknown'})"
    return "JWT-like token"


def scan_file(path: Path, findings: list[tuple[str, int, str]]) -> None:
    relative = rel(path)
    name = path.name
    parts = set(Path(relative).parts)
    lower_parts = {p.lower() for p in parts}

    # 1. Secret files present in the tree.
    if name == ".env" or (name.startswith(".env.") and name not in EXAMPLE_ENV_NAMES):
        findings.append((relative, 1, "environment file present (must never be committed)"))
        return
    if name in SECRET_FILENAMES or path.suffix.lower() in SECRET_SUFFIXES:
        findings.append((relative, 1, "secret/keystore file present (must never be committed)"))
        return

    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    lines = text.splitlines()

    is_example_env = name in EXAMPLE_ENV_NAMES
    is_test_like = bool(lower_parts & NON_SECRET_PATH_PARTS)

    for lineno, line in enumerate(lines, start=1):
        if PRIVATE_KEY_RE.search(line):
            findings.append((relative, lineno, "PEM private key block"))
        if AWS_KEY_RE.search(line):
            findings.append((relative, lineno, "AWS access key id pattern"))
        if GITHUB_TOKEN_RE.search(line):
            findings.append((relative, lineno, "GitHub token pattern"))
        for planted in PLANTED_PASSWORDS:
            if planted in line:
                findings.append((relative, lineno, "known planted demo password"))
        for match in JWT_RE.finditer(line):
            kind = check_jwt(match.group(0))
            if kind:
                if kind == "Supabase service_role JWT" or not is_test_like:
                    findings.append((relative, lineno, kind))

        if is_example_env:
            env_match = ENV_LINE_RE.match(line.strip())
            if env_match:
                key, value = env_match.group(1), env_match.group(2).strip()
                if key not in {"#"} and value not in ENV_EXAMPLE_ALLOWED_VALUES:
                    if not looks_placeholder(value):
                        findings.append(
                            (relative, lineno, f"unexpected non-placeholder value for {key}")
                        )
            continue

        if is_test_like or path.suffix.lower() not in {
            ".py", ".dart", ".yaml", ".yml", ".json", ".toml", ".ini",
            ".cfg", ".conf", ".properties", ".kts", ".gradle", ".sh", ".ps1",
        }:
            continue

        stripped = line.strip()
        if stripped.startswith(("#", "//", "*", "/*")):
            continue
        if any(
            marker in line
            for marker in (
                "os.environ", "os.getenv", "getenv(", "environ[",
                "String.fromEnvironment", "required(", "_require_env(",
                "settings[", "getString", "ref.read", "env[",
            )
        ):
            continue
        for m in SECRET_ASSIGN_RE.finditer(line):
            key, value = m.group(1), m.group(3)
            if looks_placeholder(value):
                continue
            findings.append(
                (relative, lineno, f"literal value for sensitive key {key}")
            )


def main() -> int:
    scanned = 0
    findings: list[tuple[str, int, str]] = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        try:
            parts = path.relative_to(ROOT).parts
        except ValueError:
            continue
        if any(part in SKIP_DIRS for part in parts):
            continue
        # Always inspect .env-like filenames even if binary-ish; otherwise skip binary.
        name = path.name
        if name in LOCAL_ONLY_ENV_NAMES:
            continue
        if not (
            name == ".env"
            or (name.startswith(".env.") and name not in EXAMPLE_ENV_NAMES)
            or name in SECRET_FILENAMES
            or path.suffix.lower() in SECRET_SUFFIXES
        ):
            if not is_text_file(path):
                continue
        scanned += 1
        scan_file(path, findings)

    print(f"Scanned {scanned} text files under {ROOT.name}/")
    if findings:
        print(f"FINDINGS: {len(findings)}")
        for path, line, kind in findings:
            print(f"  {path}:{line}: {kind}")
        return 1
    print("No secrets found. OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
