"""Run config/conversation_checks.json against a business (dry run: nothing is saved, nobody is notified).

    python scripts/conversation_checks.py [tenant_id] [--channel voice|chat]

Exit code 1 if any check fails. Add a check whenever a real conversation goes wrong.
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.models import db
from app.utils import llm  # noqa: E402
from app.services.brain.respond import new_conversation, respond  # noqa: E402


def run(tenant, default_channel="chat"):
    data = json.loads((ROOT / "config" / "conversation_checks.json").read_text(encoding="utf-8"))
    ai = llm.available()
    results = []
    for check in data["checks"]:
        if check.get("needs_ai") and not ai:
            results.append((check["name"], None, ["skipped: the local AI isn't running"]))
            continue
        ch = check.get("channel") or default_channel
        conv = new_conversation(tenant, "voice" if ch in ("voice", "phone") else "chat", "checks")
        conv["messages"] = []
        problems, prev = [], None
        for turn in check["turns"]:
            before = len(conv["messages"])
            r = respond(tenant, conv, turn["say"], ch, dry_run=True)   # records the turn itself, exactly as in production
            text, path = r.get("text", ""), r.get("path")
            added = len(conv["messages"]) - before
            low = text.lower()
            why = []
            if added != (2 if text else 1):
                why.append(f"history grew by {added} messages, expected {2 if text else 1}")
            if path in turn.get("not_path", []):
                why.append(f"went to {path}")
            if turn.get("path") and path not in turn["path"]:
                why.append(f"went to {path}, expected {'/'.join(turn['path'])}")
            if turn.get("says") and not any(s.lower() in low for s in turn["says"]):
                why.append(f"should mention one of {turn['says']}")
            bad = [s for s in turn.get("never", []) if s.lower() in low]
            if bad:
                why.append(f"must not say {bad}")
            if turn.get("not_same_as_previous") and text == prev:
                why.append("repeated the previous reply word for word")
            if why:
                problems.append(f"“{turn['say']}” -> “{text}” [{path}]: " + "; ".join(why))
            prev = text
        results.append((check["name"], not problems, problems))
    return results


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    channel = sys.argv[sys.argv.index("--channel") + 1] if "--channel" in sys.argv else "chat"
    args = [a for a in args if a != channel]
    tenant = db.tenants.find_one({"_id": args[0] if args else "t_reyoz_demo"})
    if not tenant:
        sys.exit("No such business")
    failed = 0
    for name, ok, notes in run(tenant, channel):
        print(("PASS " if ok else "SKIP " if ok is None else "FAIL ") + name)
        for n in notes if ok is not True else []:
            print("     " + n)
        failed += ok is False
    print(f"\n{failed} failed")
    sys.exit(1 if failed else 0)
