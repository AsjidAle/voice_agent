"""The approved replies: what the assistant says, turn by turn, to about 500 openings and 80 whole conversations, by chat
and by voice (tests/brain_replies.jsonl). tests/check_brain_replies.py fails when a reply changes.

    .venv/bin/python tests/brain_replies.py record tests/brain_replies.jsonl     (then read the git diff)
    .venv/bin/python tests/brain_replies.py diff                                 (what would change, without writing it)

The conversations come from the approved file itself: every row's id is "<group>: <conversation> [<channel> <turn>]" and
its "say" is what the visitor said. To add one, append rows with just "id" and "say", then record. The business is the
platform's demo roofer, in a throwaway database, with the clock stopped (NOW) and the local AI off, so the same words
always get the same reply. Used by check_brain_replies.py, check_decisions.py and check_site_answers.py.
"""
import datetime as _dt
import hashlib
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLDEN = os.path.join(ROOT, "tests", "brain_replies.jsonl")
DB_NAME = "va_brain_replies"
NOW = _dt.datetime(2026, 11, 24, 10, 30, tzinfo=_dt.timezone.utc)        # a Tuesday morning, in office hours
NO_ANSWER_PROMISE = "within the hour"
_ID = re.compile(r"^(?P<conv>.*) \[(?P<channel>chat|voice|phone) (?P<turn>\d+)\]$", re.S)

os.environ["MONGO_DB"] = DB_NAME
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-brain-replies-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1")
sys.path.insert(0, ROOT)


class _AnyDatetime(type(_dt.datetime)):
    def __instancecheck__(cls, obj):
        return isinstance(obj, _dt.datetime)


class _Stopped(_dt.datetime, metaclass=_AnyDatetime):
    """datetime with the clock stopped at NOW; everything else is the real one."""
    @classmethod
    def now(cls, tz=None):
        return NOW.astimezone(tz) if tz else NOW.replace(tzinfo=None)


def _stop_the_clock():
    from app.models import db
    db.now = lambda: NOW
    for name, module in list(sys.modules.items()):
        if name.startswith("app.") and getattr(module, "datetime", None) is _dt.datetime:
            module.datetime = _Stopped


def setup():
    """The demo roofer in an empty throwaway database. -> (db module, tenant)"""
    import app.main  # noqa: F401 - everything imported, so every module's clock can be stopped
    from app.models import db
    from app.services import demo

    db._client.drop_database(DB_NAME)
    _stop_the_clock()
    return db, demo.ensure()


def load(path):
    """-> {row id: row}, in file order."""
    with open(path, encoding="utf-8") as f:
        return {r["id"]: r for r in map(json.loads, filter(str.strip, f))}


def compare(before, after, fields):
    """-> [(row id, field, before, after)] for every difference; a row only one side has differs in its "id"."""
    out = []
    for key in dict.fromkeys([*before, *after]):
        a, b = before.get(key), after.get(key)
        if a is None or b is None:
            out.append((key, "id", a and key, b and key))
            continue
        out += [(key, f, a.get(f), b.get(f)) for f in fields if a.get(f) != b.get(f)]
    return out


def conversations(rows):
    """Rows -> [(conversation, channel, [what the visitor said])], in order."""
    out = {}
    for row in rows:
        m = _ID.match(row["id"])
        out.setdefault((m["conv"], m["channel"]), []).append(row["say"])
    return [(conv, channel, says) for (conv, channel), says in out.items()]


def _plain(value):
    """Ids made up on the spot are written as <id>, so they don't differ from run to run."""
    if isinstance(value, dict):
        return {k: "<id>" if isinstance(v, str) and (k == "id" or k.endswith("_id")) else _plain(v) for k, v in value.items()}
    return [_plain(v) for v in value] if isinstance(value, list) else value


def _state_mark(state):
    return hashlib.sha1(json.dumps(_plain(state), sort_keys=True, default=str).encode()).hexdigest()[:12]


def _answer_keys(db, tenant):
    return {a["_id"]: a.get("template_key") for a in db.answer_bank.find({"tenant_id": tenant["_id"]}, {"template_key": 1})}


def _row(row_id, say, reply, conv, keys):
    last = conv["messages"][-1] if conv.get("messages") else {}
    decision = last.get("decision") or {}
    answer = reply.get("answer_id")
    row = {"id": row_id, "say": say, "text": reply.get("text") or "", "path": reply.get("path"),
           "actions": _plain(reply.get("actions") or []), "answer": f"answer:{keys.get(answer) or '?'}" if answer else None,
           "sources": len(reply.get("sources") or []), "layer": last.get("layer"), "move": decision.get("move"),
           "stage": (conv.get("stage") or {}).get("now"), "state": _state_mark(conv.get("state") or {})}
    if decision.get("gap"):
        row["gap"] = decision["gap"]
    return row


def record(path, trace=False):
    """Replay every conversation and write what was said to `path`. -> (rows, steps that answered, when trace)"""
    with open(GOLDEN, encoding="utf-8") as f:
        corpus = conversations(map(json.loads, filter(str.strip, f)))
    db, tenant = setup()
    from app.services.brain.respond import new_conversation, respond, resume_after_no_answer

    booking_on = {**tenant, "calendar": {"enabled": True, "hours": "Mon-Fri 8am-5pm"}}
    keys, rows, called = _answer_keys(db, tenant), [], set()
    for name, channel, says in corpus:
        business = booking_on if name.startswith("booking:") else tenant
        conv = new_conversation(business, channel, "brain-replies")
        if channel == "phone":                       # the line said when nobody on the team picked up
            text = resume_after_no_answer(business, conv, NO_ANSWER_PROMISE)
            rows.append(_row(f"{name} [{channel} 1]", "", {"text": text, "path": conv["messages"][-1]["path"]}, conv, keys))
            continue
        for n, say in enumerate(says, 1):
            reply = respond(business, conv, say, channel, dry_run=True)
            rows.append(_row(f"{name} [{channel} {n}]", say, reply, conv, keys))
            if trace:
                called.add((conv["messages"][-1].get("decision") or {}).get("step"))
    db._client.drop_database(DB_NAME)
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows)
    return rows, called


def main(argv):
    if argv[:1] == ["record"] and len(argv) == 2:
        rows, _ = record(argv[1])
        print(f"{len(rows)} turns recorded in {argv[1]}")
    elif argv == ["diff"]:
        now = os.path.join(tempfile.mkdtemp(prefix="va-brain-diff-"), "now.jsonl")
        record(now)
        after = load(now)
        fields = ("path", "layer", "stage", "move", "gap", "text", "actions", "answer", "sources", "state")
        diffs = compare(load(GOLDEN), after, fields)
        for key, field, a, b in diffs:
            print(f"{key} — {field}:\n   - {a!r}\n   + {b!r}")
        print(f"{len(diffs)} differences in {len({d[0] for d in diffs})} of {len(after)} turns")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
