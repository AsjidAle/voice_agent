---
name: dead-code
description: Read-only hunt for unused files, exports, dead branches, commented-out code, and unused dependencies while respecting framework entrypoints. Use on /dead-code for the voice-agent repository.
---

# Dead Code Hunter

These instructions apply to this `voice_agent` repository only, not `onboarding-next`.

Start with a read-only, continuously numbered report. Never delete anything silently. Delete only explicitly approved
finding numbers, then rerun the relevant typecheck, lint, and tests. Never install tools silently.

## 1. Safelist before flagging

Verify these entrypoints and dynamic resources before reporting them as unused:

- Next.js App Router files: `page`, `layout`, `loading`, `error`, `global-error`, `not-found`, `route`, `middleware`,
  `template`, `default`, `sitemap`, `robots`, `manifest`, `opengraph-image`, and `icon`.
- Expo or React Native routes and `.ios`, `.android`, and `.web` assets.
- Deno or Node handlers, cron, webhook, and seed scripts; dynamic maps such as `providers[name]`.
- Python `__init__.py`, CLI, Gradio, and FastAPI entrypoints such as `app.py`, `api.py`, `worker.py`, and `generate.py`.
- Exported API types, migrations, public assets, generated files, and deployment resources.

Do not assume this repository uses Next.js or Expo. Apply only the framework rules relevant to the actual files found.

## 2. Static tools first

Use a tool only if it is already installed. Do not install tools as part of the check. Run applicable tools before manual
analysis, such as:

- `tsc --noEmit`
- `eslint`
- `knip`
- `ruff check --select F401,F841`
- `vulture`

Record unavailable tools under **Not Checked** rather than treating their absence as a finding.

## 3. Five finding categories

Inspect for:

1. Orphaned files.
2. Unused exports or symbols.
3. Unreachable branches or dead feature flags.
4. Commented-out code blocks. Keep short explanatory comments when they document a real constraint.
5. Suspected unused dependencies. Verify scripts, configuration, peer dependencies, CI, Dockerfiles, and runtime loading before flagging one.

## 4. Whole-tree verification

Before flagging a symbol or file, search the whole repository with `git grep -n`, including code, tests, configuration,
`package.json` or `deno.json`, CI, Dockerfiles, docs, and dynamic strings. Check both declaration and possible string-based
references. For a file, run `git log -n 1 -- <file>` so fresh work is not mistaken for dead code.

Inspect only relevant snippets, not the entire repository. Prefer evidence from callers, tests, entrypoints, build
configuration, and runtime registration over name-based guesses.

## Output

Report continuously numbered findings split into:

### High Confidence

Include the category, exact path and line, evidence of non-use, checked references, risk, and the smallest safe deletion.

### Needs Manual Check

Include the category, exact path and line, what was checked, why dynamic or framework behavior prevents certainty, and
what the maintainer must confirm.

### Not Checked

List unavailable tools, generated or vendored areas excluded, dynamic loading that could not be resolved, and tests not run.

Do not modify files during the hunt. If the user approves finding numbers for deletion, delete only those findings and
rerun the relevant verification commands.
