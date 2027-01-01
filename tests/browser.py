"""What the browser checks share: finding Chrome on this computer, and the earlier version of a file they compare with.
They need playwright (pip install playwright) and Chrome, or playwright's own browser (playwright install chromium)."""
import os
import subprocess

WINDOWS_CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def launch(pw, **options):
    """Chrome from CHROME_PATH, the usual place on Windows, playwright's own, or the one installed here."""
    from playwright.sync_api import Error
    for path in (os.environ.get("CHROME_PATH"), WINDOWS_CHROME):
        if path and os.path.exists(path):
            return pw.chromium.launch(executable_path=path, **options)
    try:
        return pw.chromium.launch(**options)
    except Error:
        return pw.chromium.launch(channel="chrome", **options)


def earlier(repo, commit, *paths):
    """The files as they were at `commit`, for the "before" screenshots, or None when this copy's history doesn't go
    back that far: the checks of today's version still run."""
    try:
        return [subprocess.check_output(["git", "show", f"{commit}:{p}"], cwd=repo, stderr=subprocess.DEVNULL) for p in paths]
    except (subprocess.CalledProcessError, FileNotFoundError):
        print(f"NOTE no commit {commit} here: the 'before' screenshots are skipped, today's version is still checked", flush=True)
        return None
