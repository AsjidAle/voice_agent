"""Move platform settings between databases through config/platform.json (see app/platform_config.py).

    python scripts/platform_config.py export            # this database -> config/platform.json
    python scripts/platform_config.py import [--force]  # config/platform.json -> this database

Uses MONGO_URI / MONGO_DB from the environment, like the app.
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from app.utils import platform_config  # noqa: E402

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "export":
        out = platform_config.export()
        print(f"Wrote {platform_config.DEFAULT_PATH}")
        for name, sec in out["sections"].items():
            print(f"  {name}: " + (f"saved {sec['updated_at']}" if sec else "defaults"))
    elif cmd == "import":
        print(json.dumps(platform_config.apply(force="--force" in sys.argv), indent=2))
    else:
        sys.exit(__doc__)
