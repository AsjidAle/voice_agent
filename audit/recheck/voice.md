# Voice recheck — fd1ce6f

Performed 2026-11-20. Original audit evidence preserved. No product files changed; no external phone call or notification. The local smoke tests created three audit visitor call/conversation records and consumed a small amount of local call allowance.

| Finding | Status | Evidence |
|---|---|---|
| V01 malformed controls | Fixed for tested inputs | Five invalid JSON shapes repeated four times: no exception; 20 bad frames trigger protocol_error. Real localhost socket sent 20 `[]` frames, closed in 0.017 sec with code 1000; next connection immediately returned ready. |
| V02 unbounded audio work | Partially fixed | Queue maxsize now 3; pacing test terminates flood. Speculative STT tasks still escape tracking across utterance endings. |
| V03 capacity/minute budgets | Partially fixed | Shared DB compare-and-set leases and browser max_s added. Active elapsed time is incorrectly made available for another reservation. |
| V04 phone segmenter state | Source fix confirmed | PhoneCall.receiver now assigns self.segmenter. Real telephony not tested, so full acoustic/transport parity remains unverified. |
| S05 private speech | Partially fixed, privacy defect remains | Private paths, expiring signatures and retention added. Personal sentence still saved into deterministic public cache inside save_private. |

## Remaining defects

### S05: private audio generation can still create a public copy

`app/voice/tts.py:247–262` receives no lead context. Its sentence loop calls `is_personal(s)` without a lead and falls back to `_sentence_samples`, which writes the public cache. Isolated current-code reproduction: `is_personal('Hello Alice.', {'name':'Alice'})` returns true, then `save_private(..., 'Hello Alice.')` produces both a signed private URL and a public sentence file. Synthesis was replaced with a tiny silent WAV and directories were temporary; no customer recording was accessed.

Fix: every sentence of a response classified as personal should stay private, or pass full sensitivity/lead metadata through sentence synthesis. Do not rely on a regex to infer privacy after classification. Also short names under three characters and personal job/free-text details are not comprehensively recognized by `is_personal`. Signed URLs currently act as bearer links; possession permits replay for 30 minutes regardless of visitor identity. Decide explicitly whether that meets the intended access policy. Existing pre-fix public personalized recordings also require retention/migration review.

### V03: reservation subtracts remaining time instead of total uncharged reservation

`app/security.py:286–287`: promised = sum(ends_by - now). `call_minutes_left` only includes seconds recorded after calls end. In isolated deterministic reproduction with a 60-second balance, an existing 60-second lease started 31 seconds ago has 29 seconds remaining; reserve_call grants a second 31-second lease. Aggregate reservation reaches 91 seconds against 60 available. This is independent of simultaneous-update CAS protection.

Fix: reserve the full uncharged allocation until settlement, or continuously charge elapsed seconds with an atomic ledger and subtract only truly unspent reservation. Release and usage settlement should be one atomic operation; the current release-then-charge window also frees allowance before usage is booked. Include two-worker tests and failed-worker settlement.

### V02: unfinished speculative STT is detached at utterance end

`app/voice/call.py:547–551`: one pending task check only covers `self.early`. The end event resets it to None; if the transcript no longer covers the utterance (`ev[3]` false), the task is abandoned without cancellation. Three controlled pause/end cycles with mocked slow transcription create three simultaneously pending speculative jobs. No inference/flood was performed. Queue size 3 and real-time byte pacing reduce exposure, but do not bound abandoned jobs while inference is slow. The same issue can recur after the finished-turn queue is full.

Fix: maintain a separate per-call speculative task registry/semaphore; cancel superseded work and await cancellation on cleanup. Remember that cancelling an await may not stop the underlying thread; bounded executor admission is also needed.

## Runtime voice regression

A real WebSocket call streamed the existing synthesized `services.wav` as 16 kHz PCM at 40 ms intervals, with silent warmup/tail. Transcript: “Hello, what services do you offer?” Response accurately listed the demo roofing services, path=fact. Greeting audio and response audio fetched successfully. Timeline from connection start: ready 0.080 s; greeting audio URL 1.382 s; user transcript 6.081 s; answer 7.458 s; first answer audio URL 7.459 s. This is a functional smoke test, not a latency benchmark: other audit work may contend for resources, and audio playback acknowledgements were immediate. It does not establish real microphone, echo cancellation, barge-in, hearing quality, mobile compatibility or Twilio behavior.

## Evidence / reproducibility

- `audit/recheck/voice/probes.py` and `probes.json`: isolated malformed controls, queue/pacing, speculative tasks, reservation arithmetic and public sentence-copy reproductions.
- `audit/recheck/voice/ws_test.py` and `ws-results.json`: real-time synthetic input through live local socket, STT, brain and audio fetch.
- `audit/recheck/voice/control_ws.py` and `control-ws.json`: actual malformed socket closure and successful follow-on connection.

No all-clear: close S05/V03 and bound speculative STT before treating these audit findings as resolved. V01 and V04 changes are substantial improvements within the tested scope.
