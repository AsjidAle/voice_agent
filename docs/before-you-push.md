# Before you push

Everything that reaches `main` is tested on the developer's machine first. GitHub Actions runs nothing on a push or
a pull request, and a deploy runs only the **quick checks** (a few seconds, nothing installed, no containers: the
Python compiles, the browser and shell scripts parse, the compose file is valid). The long ones (the test suites, a
real install of the packages, ffmpeg, a MongoDB container) are not run on GitHub: Actions minutes are billed per job,
rounded up to a whole minute, and they were most of every deploy's bill. A deploy is one short job, about a minute.

So the gate is local, and it is one command.

## The rule

```bash
docker start reyoz-qa-mongo                                   # a MongoDB for the tests (throwaway databases)
MONGO_URI=mongodb://localhost:27018 scripts/check.sh
docker stop reyoz-qa-mongo
```

Push only when it ends with **"All checks passed: safe to push."** If a step fails, fix it and run it again; never
push "to see if it passes on GitHub".

No `reyoz-qa-mongo` yet? `docker run -d --name reyoz-qa-mongo -p 27018:27017 mongo:7` makes it once.

## What `scripts/check.sh` checks

| Step | What it catches |
| --- | --- |
| The packages are the versions the server installs | Your `.venv` has drifted from `constraints.txt`, so a pass here wouldn't mean a pass on the server |
| The code compiles and the app starts up | Syntax errors, a broken import |
| Browser scripts parse | A syntax error in the widget, dashboard or platform admin scripts |
| Shell scripts parse | A broken deploy or server script |
| The server's compose file is valid | A deploy that can't start its containers |
| Test suites (`tests/run.py`) | Behaviour: every script in `tests/`, about 1,000 checks, about two minutes |

Changed what the assistant says on purpose? Re-record the reply baseline and read the difference before committing:
`.venv/bin/python tests/brain_replies.py record tests/brain_replies.jsonl`.

## Packages: tested versions only

`requirements.txt` says which packages the app needs; **`constraints.txt` says exactly which versions**, and those are
the versions the checks passed with. The server's image and your `.venv` both install with
`-c constraints.txt`, so what you tested is what runs. (On 4 Dec 2026 a deploy failed because a package released
that day broke every request; pinned versions stop a release from reaching production untested.)

- **Your machine:** `uv pip install --python .venv/bin/python -r requirements.txt -c constraints.txt`
- **A new package, or newer versions:** add it to `pyproject.toml` and `requirements.txt`, then run
  `scripts/update_constraints.sh`. It installs everything afresh in a throwaway environment, runs every check with it,
  and rewrites `constraints.txt` only if they all pass. Commit `constraints.txt` with your change.

## Push, then deploy

1. `scripts/check.sh` passes.
2. Commit, fetch `main` and make sure it's an ancestor of your commit, push.
3. Deploy: GitHub → Actions → **deploy** → Run workflow (or `gh workflow run deploy.yml -f ref=<sha> -f reason="..."
   -f confirm="deploy production"`). One job: it joins the private network, the server fetches the commit, builds,
   switches, and **goes back to the release before if the app isn't healthy**. Runbook:
   [deploy/hetzner/README.md](../deploy/hetzner/README.md).

## What still runs on GitHub

| Workflow | When | Cost |
| --- | --- | --- |
| `deploy` (the quick checks, then the server switches to the commit) | By hand only | One job, about a minute |
| `ci` (everything `scripts/check.sh` does, the long checks included) | By hand only: a second opinion on a clean machine | About three minutes; rarely needed |

Keeping it small: don't add `on: push` or `on: pull_request` to a workflow, don't re-run a failed deploy before reading
why it failed (a re-run is billed again), and deploy once per batch of changes, not once per commit.
