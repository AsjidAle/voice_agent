---
name: commit
description: Atomic commits, safety checks, a structured Why/What/Impact blueprint, and machine/AI trailers. Use on /commit or "commit this".
---

# Commit Workflow

Follow this workflow in order. Never use `--no-verify`, push or open PRs without confirmation, merge to `main` or
`master`, force-push, or amend a pushed commit—even when asked.

## 1. Scope and branch

1. Confirm `git remote get-url origin` matches one of the five scoped repositories in `.claude/rules/commit-trailers.md`.
2. Check `git branch --show-current`. If the branch is `main` or `master`, stop and create a suitable `feat/`,
   `fix/`, or `chore/` branch first.

## 2. Commit timing and atomicity

- Commit one finished, verified logical unit, or commit before switching tasks.
- Do not create half-broken WIP commits.
- If staged changes mix unrelated work, stop and suggest splitting them with `git add -p` or explicit paths.

## 3. Checks

1. Inspect `git status --short` and `git diff --staged`. If the index is empty, ask what to stage; never use `git add -A`.
2. Block staged secrets and local files, including `.env*`, `*.pem`, `*.key`, credential JSON, API keys,
   `CLAUDE.local.md`, `.claude/settings.local.json`, and `.claude-local/`.
3. Flag high-risk paths such as auth, billing, migrations, environment/configuration, CI, lockfiles, and shared API contracts.
4. Run the repository's fastest relevant check, lint, typecheck, or test. Stop if it fails and record the honest result in `Verified:`.

## 4. Commit blueprint

Use an imperative title of at most 72 characters, with lowercase after the colon and no period:

`<type>(<scope>): <summary>`

Allowed types: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `perf`, `ci`.

Use this body, wrapping lines at approximately 72 characters:

```text
Why: <one line describing the problem or goal>
What:
- <2–5 concrete changes>
Impact: <routes/UI/API/worker/DB/config or "internal only">
Follow-up: <risk or deferred item, or "none">

Machine-Model: <model> (<arch>)
Machine-OS: <os-name-and-version>
AI-Assisted: yes|no
Verified: <command + result | manual | not run>
```

Do not add `Co-Authored-By: Claude` or sensitive identifiers such as serial numbers, UUIDs, hostnames, MAC addresses,
IP addresses, usernames, or chat text.

## 5. Collect machine information

Use the following shell logic when populating the trailers:

```sh
OS="$(uname -s)"; ARCH="$(uname -m)"
if [ "$OS" = "Darwin" ]; then
  M="$(sysctl -n hw.model 2>/dev/null || echo unknown)"
  O="$(sw_vers -productName 2>/dev/null) $(sw_vers -productVersion 2>/dev/null)"
elif [ "$OS" = "Linux" ]; then
  M="$(cat /sys/devices/virtual/dmi/id/product_name 2>/dev/null || echo unknown)"
  O="$(. /etc/os-release 2>/dev/null && echo "$PRETTY_NAME" || uname -sr)"
else
  M="$(powershell.exe -NoProfile -Command '(Get-CimInstance Win32_ComputerSystem).Model' 2>/dev/null | tr -d '\r' || echo unknown)"
  O="$OS $(uname -r)"
fi
printf 'Machine-Model: %s (%s)\nMachine-OS: %s\n' "$M" "$ARCH" "$O"
```

## 6. Confirm and commit

Before committing, show the staged files, check result, risk warnings, and exact commit message. After confirmation,
create the commit with:

```sh
git commit -F - <<'EOF'
<final message>
EOF
```

## 7. Log local tokens

If `.claude/skills/token-audit/log_commit.py` exists, run:

```sh
python3 .claude/skills/token-audit/log_commit.py "$(git rev-parse --short HEAD)" "<type>" "<scope>" "<summary>" "$(basename "$PWD")"
```

This may write only to the gitignored `.claude-local/token-usage.md`; abort if that path is not ignored.
