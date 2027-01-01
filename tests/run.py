"""Run every tests/check_*.py and fail if any check fails.

    .venv/bin/python tests/run.py            (from the repo root; needs a MongoDB at MONGO_URI, default localhost:27017)

Each script prints one PASS or FAIL line per check and works in its own throwaway database, which it drops at the end.
Nothing here touches the real data. botocore is needed for the file storage checks (they compare request signatures
with Amazon's own library): pip install botocore. Three
browser checks need playwright and Chrome (tests/browser.py). CI runs this in .github/workflows/ci.yml.
"""
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
failed, total = [], 0
for script in sorted((ROOT / "tests").glob("check_*.py")):
    t = time.time()
    r = subprocess.run([sys.executable, str(script)], cwd=ROOT, capture_output=True, text=True, timeout=600)
    lines = r.stdout.splitlines()
    passes = [x for x in lines if x.startswith("PASS")]
    fails = [x for x in lines if x.startswith("FAIL")]
    total += len(passes) + len(fails)
    ok = r.returncode == 0 and not fails and passes
    print(f"{'ok  ' if ok else 'FAIL'} {script.name}: {len(passes)} passed, {len(fails)} failed ({time.time() - t:.1f}s)")
    if not ok:
        failed.append(script.name)
        for x in fails:
            print("   ", x)
        if r.returncode != 0:
            print("    exit code", r.returncode)
            print("   ", "\n    ".join((r.stderr or r.stdout).strip().splitlines()[-15:]))
print(f"\n{total} checks in {len(list((ROOT / 'tests').glob('check_*.py')))} scripts: " + ("all passed" if not failed else f"FAILED in {', '.join(failed)}"))
sys.exit(1 if failed else 0)
