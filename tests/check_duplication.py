"""Gate unstaged and staged CSS/JavaScript/HTML changes against existing code."""

import subprocess
import sys


ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
checker = ROOT / "scripts" / "check_duplication.py"
exit_code = 0
for scope in ("--unstaged", "--staged"):
    result = subprocess.run([sys.executable, str(checker), scope, "--fail-on-duplicates"], cwd=ROOT, text=True)
    exit_code = max(exit_code, result.returncode)
sys.exit(exit_code)
