---
name: dup-check
description: Diff-scoped check for duplicated lines or blocks and reusable repository helpers, components, or standard-library replacements. Use on /dup-check for the voice-agent repository.
---

# Duplication & Reuse Check (Diff-Scoped)

These instructions apply to this `voice_agent` repository only, not `onboarding-next`.

Read-only by default. Inspect only the relevant `git diff` and matched snippets; never dump the whole repository.
Trivial lines such as imports, braces, `return null`, and logging are not meaningful duplication. Flag meaningful
duplicates of at least 45 characters and missed reuse opportunities.

## 1. Deterministic duplicate scan

Run the zero-token scanner first:

```sh
python3 .claude/skills/dup-check/scan.py
python3 .claude/skills/dup-check/scan.py --staged
```

Use the second command only for staged changes. If `jscpd` is already installed, optionally run
`jscpd <changed-dir> --min-lines 5 --min-tokens 40` for block clones. Never install it silently.

The repository-wide checker supports the same scopes and adds CSS declaration-set checks:

```sh
python3 scripts/check_duplication.py --all
python3 scripts/check_duplication.py --unstaged
python3 scripts/check_duplication.py --staged --fail-on-duplicates
python3 scripts/check_duplication.py --commit HEAD --fail-on-duplicates
```

`tests/check_duplication.py` runs both `--unstaged` and `--staged` with
`--fail-on-duplicates`, so the normal test suite gates incoming changes. Use
`--all` as the repository-wide cleanup report; it is intentionally report-only
until the existing legacy findings are migrated.

CSS checks compare normalized selectors and declaration sets. JavaScript and HTML checks compare meaningful
three-line blocks of at least 45 characters. Comments, imports, braces, and trivial lines are ignored. A staged or
commit scan treats files changed in that scope as candidates and compares them with the rest of the repository.

## 2. Reuse and standard-library check

Check `.claude/rules/minimal-code.md` first when it exists. Follow this reuse ladder:

1. Python or JavaScript standard library.
2. Native platform or browser API.
3. A dependency already installed in the repository.
4. An existing repository helper, component, service, repository, or hook.

List likely reuse directories only one or two levels deep: `components/`, `lib/`, `utils/`, `services/`,
`repositories/`, and `hooks/`. Extract three to six domain keywords from the changed code, search with `rg -l`,
and read only the top candidate exports or signatures.

## 3. Avoid hasty abstractions

Keep coincidentally similar code in unrelated domains separate. Prioritize duplicated business rules, validation,
API and error handling, constants, hooks, and UI components. Do not recommend an abstraction solely because two lines
look alike.

## Output

Report exactly these sections:

1. **Exact/near-exact duplicates** — `new:file:line ↔ existing:file:line` and whether extraction or reuse is warranted.
2. **Existing modules/stdlib to reuse** — candidate names and the relevant export or signature.
3. **Leave separate** — similar code that should remain independent and why.
4. **Not checked** — files, generated code, dependencies, or checks intentionally excluded.

Do not modify code during this check unless the user separately requests an implementation change.
