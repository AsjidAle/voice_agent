"""Live call audio (app/voice/call.py): a sentence that can't be voiced is skipped and the rest of the reply still
plays; a reply cut by a false barge-in (a blip too short to be a turn, no words, or only "mm-hmm" / "okay") carries
on from the sentence it cut, a limited number of times and only soon after; real speech, or a yes to the question
that was cut, is answered instead. A fake connection and fake speech: no models. One PASS/FAIL line per check."""
import asyncio
import os
import sys
import tempfile

import numpy as np

os.environ["MONGO_DB"] = "va_test_callaudio"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="va-callaudio-")
os.environ.update(VOICE_WARM="0", DEMO_ENABLED="0", LLM_URL="http://127.0.0.1:9/v1")
sys.path.insert(0, os.getcwd())

from app.http.controllers import call as live  # noqa: E402

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)   # noqa: E731


class FakeWS:
    def __init__(self):
        self.sent = []

    async def send_json(self, msg):
        self.sent.append(msg)


def new_call(broken=()):
    c = live.Call(FakeWS(), {"_id": "t_x", "name": "Reyoz", "region": "us", "voice": "af_heart"},
                  {"_id": "c_x", "messages": [], "state": {}})

    async def audio_url(text):
        if any(b in text for b in broken):
            raise ValueError(f"Nothing to synthesize, {text!r} produced no phonemes")
        return f"/media/t_x/{text}.wav"
    c.audio_url = audio_url
    c.asked = []

    async def brain(transcript):
        c.asked.append(transcript)
        return {"text": "Here's the answer.", "path": "bank", "actions": []}
    c.brain = brain
    return c


def spoken(c, since=0):
    return [m["url"].removeprefix("/media/t_x/").removesuffix(".wav") for m in c.ws.sent[since:] if m["type"] == "audio"]


async def reply_then_cut(c, parts, heard=1):
    """The agent says `parts`; the caller hears the first `heard`, then something cuts in."""
    turn = c.turn = live._Turn(0)
    c.speaking_turn = True
    await c.speak_parts(parts, turn)
    for aid in list(c.outstanding)[:heard]:
        c.played(aid)
    await c.barge_in()
    c.speaking_turn = False
    return len(c.ws.sent)


async def turn_saying(c, words, speech_ms=900):
    async def transcribe(_pcm):
        return words
    c.transcribe = transcribe
    await c.handle(np.zeros(1600, dtype=np.float32), speech_ms, 0.0)


async def main():
    # a piece that can't be voiced: skipped, the rest still spoken; tried again in plain words first
    c = new_call(broken=("🙂🙂",))
    await c.speak_parts(["We answer every call.", "🙂🙂", "And book visits."], live._Turn(0))
    ok(spoken(c) == ["We answer every call.", "And book visits."],
       f"a piece with no sound is skipped and the rest of the reply still plays ({spoken(c)})")
    c = new_call(broken=("★",))
    await c.speak_parts(["Five stars ★ from our customers."], live._Turn(0))
    ok(spoken(c) == ["Five stars from our customers."], f"one that fails is tried again in plain words ({spoken(c)})")

    # a blip cut in (too short to be a turn): the reply carries on from the sentence that was playing
    c = new_call()
    n = await reply_then_cut(c, ["One.", "Two.", "Three."], heard=1)
    stop = c.ws.sent[n - 2:n]
    ok(any(m.get("type") == "stop_audio" for m in c.ws.sent) and c.interrupted and c.interrupted[0] == ["Two.", "Three."],
       f"a barge-in stops the audio and keeps what wasn't heard yet ({c.interrupted and c.interrupted[0]})")
    c.utterances.put_nowait(None)                    # what on_audio queues for a blip
    worker = asyncio.ensure_future(c.worker())
    await asyncio.sleep(0.05)
    worker.cancel()
    ok(spoken(c, n) == ["Two.", "Three."] and c.interrupted is None,
       f"a blip after it: the rest is said, from the sentence it cut ({spoken(c, n)})")

    # no words, or only "mm-hmm" / "okay": carry on, nothing goes to the brain
    for said in ("", "Mm-hmm.", "Okay.", "Uh-huh", "right"):
        c = new_call()
        n = await reply_then_cut(c, ["We cover Leeds.", "And York.", "Anything else?"], heard=1)
        await turn_saying(c, said)
        ok(spoken(c, n) == ["And York.", "Anything else?"] and not c.asked and not any(m["type"] == "user" for m in c.ws.sent[n:]),
           f"{said or 'no words'!r} while it talked: it carries on ({spoken(c, n)}), not a new question")

    # real speech: answered, the cut reply dropped
    c = new_call()
    n = await reply_then_cut(c, ["We cover Leeds.", "And York."], heard=1)
    await turn_saying(c, "How much is a new roof?")
    ok(c.asked == ["How much is a new roof?"] and spoken(c, n) == ["Here's the answer."] and c.interrupted is None,
       f"a real question cuts in: that's answered instead ({spoken(c, n)})")

    # a yes to the question that was being asked is an answer, not "mm-hmm"
    c = new_call()
    n = await reply_then_cut(c, ["We can send someone tomorrow.", "Would you like that?"], heard=1)
    await turn_saying(c, "Yes.")
    ok(c.asked == ["Yes."], "a yes to the question it was asking is answered, not talked over")
    c = new_call()
    n = await reply_then_cut(c, ["We cover Leeds.", "And York."], heard=0)
    await turn_saying(c, "Yeah.")
    ok(not c.asked and spoken(c, n) == ["We cover Leeds.", "And York."], "a yeah to a statement: it carries on")

    # limits: not forever, and not long after
    c = new_call()
    await reply_then_cut(c, ["One.", "Two.", "Three."], heard=0)
    for _ in range(live.RESUME_MAX):
        assert await c.resume()
        for aid in list(c.outstanding)[:1]:
            c.played(aid)
        await c.barge_in()
    ok(c.interrupted is not None and not await c.resume(), f"at most {live.RESUME_MAX} times for one reply (an echo cutting in again and again)")
    c = new_call()
    await reply_then_cut(c, ["One.", "Two."], heard=0)
    parts, _at, resumes = c.interrupted
    c.interrupted = (parts, _at - live.RESUME_WITHIN_S - 1, resumes)
    ok(not await c.resume(), "not long after: a later pause isn't filled with an old reply")

    # the greeting is a turn too
    c = new_call()
    c.fixed = lambda name: ("Hi, thanks for calling Reyoz.", "/media/t_x/Hi, thanks for calling Reyoz..wav")
    await c.greet()
    await c.barge_in()
    ok(c.interrupted and c.interrupted[0] == ["Hi, thanks for calling Reyoz."], "a cut greeting can carry on as well")

    # the segmenter tells the call about a blip, and only about a blip
    seg = live.Segmenter(live.EnergyStream())
    win = np.zeros(live.WINDOW, dtype=np.float32)
    evs = [seg._window(win, 1.0, True) for _ in range(live.BARGE_MS // live.WINDOW_MS + 1)]
    evs += [seg._window(win, 0.0, False) for _ in range(live.END_SILENCE_MS // live.WINDOW_MS + 1)]
    kinds = [e[0] for e in evs if e]
    seg2 = live.Segmenter(live.EnergyStream())
    evs2 = [seg2._window(win, 1.0, False) for _ in range(30)] + [seg2._window(win, 0.0, False) for _ in range(30)]
    kinds2 = [e[0] for e in evs2 if e]
    ok(kinds == ["start", "blip"] and kinds2[0] == "start" and kinds2[-1] == "end" and "blip" not in kinds2,
       f"speech too short to be a turn ends in a blip, a real turn in an end ({kinds}, {kinds2})")

    # 5 Dec 2026: after three loud turns ("connect me to a human"), a softer "sure" in a quiet room was dropped as
    # background talk, and its fade didn't count as speech, so it was a blip: "Are you still there?"
    g = live.LevelGate()
    for _ in range(40):
        g.check(0.0025, 0.0, False, False)               # a quiet room
    for _ in range(60):
        g.check(0.1, 1.0, True, False)                   # the caller, loud
    for _ in range(40):
        g.check(0.0025, 0.0, False, False)
    ok(g.check(0.025, 0.95, False, False) == 0.95, f"a quieter answer in a quiet room is still the caller (bar {g.threshold(False):.4f})")
    tv = live.LevelGate()
    for _ in range(40):
        tv.check(0.012, 0.9, False, False)               # talk in the background
    for _ in range(60):
        tv.check(0.1, 1.0, True, False)
    for _ in range(40):
        tv.check(0.012, 0.9, False, False)
    ok(tv.check(0.025, 0.95, False, False) == 0.0, f"with talk in the background the bar stays up (bar {tv.threshold(False):.4f})")
    seg3 = live.Segmenter(live.EnergyStream())
    loud = [seg3._window(win, 1.0, False, 1.0) for _ in range(8)]           # ~250 ms of the word, loud
    fade = [seg3._window(win, 0.0, False, 0.95) for _ in range(4)]          # its fade: soft, above the room
    rest = [seg3._window(win, 0.0, False, 0.0) for _ in range(30)]
    kinds3 = [e[0] for e in loud + fade + rest if e and e[0] != "pause"]
    seg4 = live.Segmenter(live.EnergyStream())
    over = [seg4._window(win, 1.0, True, 1.0) for _ in range(live.BARGE_MS // live.WINDOW_MS + 1)]
    over += [seg4._window(win, 0.0, False, 0.95) for _ in range(6)] + [seg4._window(win, 0.0, False, 0.0) for _ in range(30)]
    kinds4 = [e[0] for e in over if e]
    ok(kinds3 == ["start", "end"] and kinds4 == ["start", "blip"],
       f"a quick 'sure' with its fade is a turn; over the agent's audio the fade doesn't count ({kinds3}, {kinds4})")


asyncio.run(main())
