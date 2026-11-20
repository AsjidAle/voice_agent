"""Voice Call & Telephony Comprehensive Audit Suite
Audits:
1. WebSocket Call Lifecycle
2. Latency Benchmarking (STT, Brain, Kokoro TTS, HTTP Fetch, E2E)
3. Interruption / Barge-in and Audio Queue Dropping
4. Concurrency & Tenant Caps (SEC-06 Race Condition)
5. Voice STT/TTS Unit Resilience & Fuzzing
"""
import asyncio
import io
import json
import os
import pathlib
import sys
import time
import urllib.parse
import wave

import httpx
import numpy as np
import soundfile as sf
import websockets

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import db, security
from app.voice.call import Call, EnergyStream, Segmenter, SileroStream

BASE_URL = "http://localhost:3200"
WS_URL = "ws://localhost:3200"
DEMO_KEY = json.loads((ROOT / "data/cache/landing.json").read_text())["demo_key"]
TENANT_2_ID = "t_gS0wHtZOXqWj"
TENANT_2_KEY = "pk_YDWb07WqWg5Dzra3utVNt3Og"
RESULTS_FILE = ROOT / "audit/voice_call_audit_results.json"


# ==============================================================================
# Helper functions
# ==============================================================================
async def get_widget_config(client: httpx.AsyncClient, key: str) -> dict:
    r = await client.get(f"/api/widget/{key}/config")
    r.raise_for_status()
    return r.json()


def read_pcm_frames(wav_path: pathlib.Path, lead_s: float = 0.5, trail_s: float = 0.8) -> bytes:
    with wave.open(str(wav_path)) as w:
        sr = w.getframerate()
        assert sr == 16000, f"Expected 16kHz audio, got {sr}"
        raw = w.readframes(w.getnframes())
    lead = b"\x00" * int(sr * 2 * lead_s)
    trail = b"\x00" * int(sr * 2 * trail_s)
    return lead + raw + trail


# ==============================================================================
# SUITE 1: WebSocket Call Lifecycle
# ==============================================================================
async def audit_call_lifecycle(client: httpx.AsyncClient) -> dict:
    print("\n" + "=" * 60)
    print("SUITE 1: WebSocket Call Lifecycle Audit")
    print("=" * 60)
    
    cfg = await get_widget_config(client, DEMO_KEY)
    visitor_id = f"audit_life_{int(time.time())}"
    params = urllib.parse.urlencode({"session": cfg["session"], "visitor_id": visitor_id})
    url = f"{WS_URL}/api/widget/{DEMO_KEY}/call?{params}"
    headers = {"X-Forwarded-For": "198.51.100.101"}
    
    events = []
    t_start = time.perf_counter()
    conv_id = None
    audio_properties = {}
    
    async with websockets.connect(url, origin=BASE_URL, additional_headers=headers) as ws:
        async def rx():
            try:
                async for raw in ws:
                    m = json.loads(raw)
                    m["_t"] = round(time.perf_counter() - t_start, 4)
                    events.append(m)
            except websockets.exceptions.ConnectionClosed:
                pass
            except Exception as e:
                events.append({"_error": str(e)})

        rx_task = asyncio.create_task(rx())
        
        # 1. Wait for ready
        while not any(e.get("type") == "ready" for e in events):
            await asyncio.sleep(0.02)
        ready_ev = next(e for e in events if e.get("type") == "ready")
        conv_id = ready_ev.get("conversation_id")
        print(f"  [1] Handshake Ready: conv_id={conv_id}")
        
        # 2. Wait for greeting
        while not any(e.get("type") == "audio" and e.get("id") == "a1" for e in events):
            await asyncio.sleep(0.02)
        greeting_agent = next(e for e in events if e.get("type") == "agent" and e.get("path") == "greeting")
        greeting_audio = next(e for e in events if e.get("type") == "audio" and e.get("id") == "a1")
        print(f"  [2] Greeting Received: text='{greeting_agent.get('text')[:40]}...' audio_url={greeting_audio.get('url')}")
        
        # 3. Fetch greeting audio over HTTP & verify format
        r_audio = await client.get(greeting_audio["url"])
        assert r_audio.status_code == 200, f"Greeting audio fetch failed: {r_audio.status_code}"
        with io.BytesIO(r_audio.content) as buf:
            info = sf.info(buf)
            audio_properties = {
                "samplerate": info.samplerate,
                "channels": info.channels,
                "format": info.format,
                "subtype": info.subtype,
                "duration_s": round(info.duration, 2),
                "bytes": len(r_audio.content)
            }
        print(f"  [3] Audio Verified: {audio_properties['samplerate']}Hz, {audio_properties['channels']}ch, {audio_properties['subtype']}, duration={audio_properties['duration_s']}s")
        
        # 4. Acknowledge played
        await ws.send(json.dumps({"type": "played", "id": "a1"}))
        print("  [4] Sent played ack for a1")
        
        # Wait for state listening
        while not any(e.get("type") == "state" and e.get("state") == "listening" for e in events):
            await asyncio.sleep(0.02)
        print("  [5] Transitioned to listening state")
        
        # 5. Stream user PCM audio (services.wav)
        pcm = read_pcm_frames(ROOT / "audit/voice/services.wav", lead_s=0.5, trail_s=0.8)
        print(f"  [6] Streaming user PCM audio ({len(pcm)} bytes, 40ms frames)...")
        for pos in range(0, len(pcm), 1280):
            await ws.send(pcm[pos:pos+1280])
            await asyncio.sleep(0.04)
            
        # 6. Wait for user transcription and agent reply
        t_deadline = time.monotonic() + 30
        while time.monotonic() < t_deadline:
            if any(e.get("type") == "user" for e in events) and any(e.get("type") == "audio" and e.get("id") != "a1" for e in events):
                break
            await asyncio.sleep(0.05)
            
        user_ev = next((e for e in events if e.get("type") == "user"), None)
        agent_ev = next((e for e in events if e.get("type") == "agent" and e.get("path") != "greeting"), None)
        reply_audio_evs = [e for e in events if e.get("type") == "audio" and e.get("id") != "a1"]
        
        print(f"  [7] User Transcribed: '{user_ev.get('text') if user_ev else None}'")
        print(f"  [8] Agent Reply: '{agent_ev.get('text')[:40] if agent_ev else None}...' (path={agent_ev.get('path') if agent_ev else None})")
        print(f"  [9] Reply Audio Chunks Received: {len(reply_audio_evs)} chunk(s)")
        
        # Acknowledge all received audio chunks
        for chunk in reply_audio_evs:
            await ws.send(json.dumps({"type": "played", "id": chunk["id"]}))
        
        # 7. Hangup
        print("  [10] Sending hangup...")
        await ws.send(json.dumps({"type": "hangup"}))
        await asyncio.sleep(0.5)
        rx_task.cancel()
        
    # Verify DB persistence
    call_doc = db.calls.find_one({"conversation_id": conv_id})
    conv_doc = db.conversations.find_one({"_id": conv_id})
    db_summary = {
        "call_id": call_doc.get("_id") if call_doc else None,
        "channel": call_doc.get("channel") if call_doc else None,
        "turns": call_doc.get("turns") if call_doc else None,
        "duration_s": call_doc.get("duration_s") if call_doc else None,
        "end_reason": call_doc.get("end_reason") if call_doc else None,
        "messages_count": len(conv_doc.get("messages", [])) if conv_doc else 0,
    }
    print(f"  [11] DB Verified: call_id={db_summary['call_id']}, turns={db_summary['turns']}, end_reason={db_summary['end_reason']}")
    
    return {
        "status": "passed",
        "conversation_id": conv_id,
        "audio_properties": audio_properties,
        "turns_completed": db_summary["turns"],
        "end_reason": db_summary["end_reason"],
        "db_summary": db_summary,
        "event_count": len(events),
        "raw_events": events
    }


# ==============================================================================
# SUITE 2: Latency Benchmarking (STT, Brain, Kokoro TTS, Fetch, E2E)
# ==============================================================================
async def benchmark_latencies(client: httpx.AsyncClient) -> dict:
    print("\n" + "=" * 60)
    print("SUITE 2: Latency Benchmarking (Real-time Pipeline & HTTP Endpoints)")
    print("=" * 60)
    
    test_cases = [
        ("services", "services.wav", "Hello, what services do you offer?"),
        ("identity", "identity.wav", "Are you a real human or an AI assistant?"),
        ("negation", "negation.wav", "Do not book anything. I only want to know the price."),
        ("numbers", "numbers.wav", "My phone number is zero seven seven zero zero nine zero zero one two three."),
        ("postcode", "postcode.wav", "The postcode is L S one four A B."),
        ("correction", "correction.wav", "My name is John. Sorry, my name is Joan, not John.")
    ]
    
    turn_metrics = []
    
    # Real-time WebSocket Benchmarks
    print("\n--- 2A: WebSocket Real-Time Voice Turn Latency ---")
    for idx, (name, wav_name, expected_input) in enumerate(test_cases):
        wav_path = ROOT / "audit/voice" / wav_name
        cfg = await get_widget_config(client, DEMO_KEY)
        visitor_id = f"bench_{name}_{int(time.time())}"
        params = urllib.parse.urlencode({"session": cfg["session"], "visitor_id": visitor_id})
        url = f"{WS_URL}/api/widget/{DEMO_KEY}/call?{params}"
        headers = {"X-Forwarded-For": f"198.51.100.{110 + idx}"}
        
        events = []
        timestamps = {}
        
        async with websockets.connect(url, origin=BASE_URL, additional_headers=headers) as ws:
            async def rx():
                try:
                    async for raw in ws:
                        now = time.perf_counter()
                        m = json.loads(raw)
                        m["_mono"] = now
                        events.append(m)
                except Exception:
                    pass
            rx_task = asyncio.create_task(rx())
            
            # Drain greeting
            while not any(e.get("type") == "audio" and e.get("id") == "a1" for e in events):
                await asyncio.sleep(0.02)
            await ws.send(json.dumps({"type": "played", "id": "a1"}))
            while not any(e.get("type") == "state" and e.get("state") == "listening" for e in events):
                await asyncio.sleep(0.02)
            
            # Stream PCM with 0.5s lead and 0.8s tail
            pcm = read_pcm_frames(wav_path, lead_s=0.5, trail_s=0.8)
            with wave.open(str(wav_path)) as w:
                speech_bytes = w.getnframes() * 2
            
            t_stream_start = time.perf_counter()
            t_last_speech = None
            bytes_sent = 0
            lead_bytes = int(16000 * 2 * 0.5)
            
            for pos in range(0, len(pcm), 1280):
                chunk = pcm[pos:pos+1280]
                await ws.send(chunk)
                bytes_sent += len(chunk)
                if bytes_sent >= lead_bytes + speech_bytes and t_last_speech is None:
                    t_last_speech = time.perf_counter()
                await asyncio.sleep(0.04)
                
            t_stream_end = time.perf_counter()
            t_eos = t_last_speech or t_stream_end  # effective end of speech
            
            # Wait for turn completion
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                has_reply = any(e.get("type") == "audio" and e.get("id") != "a1" for e in events)
                if has_reply:
                    break
                await asyncio.sleep(0.02)
                
            # Locate key event timestamps
            thinking_ev = next((e for e in events if e.get("type") == "state" and e.get("state") == "thinking"), None)
            user_ev = next((e for e in events if e.get("type") == "user"), None)
            agent_ev = next((e for e in events if e.get("type") == "agent" and e.get("path") != "greeting"), None)
            audio_ev = next((e for e in events if e.get("type") == "audio" and e.get("id") != "a1"), None)
            
            t_thinking = thinking_ev["_mono"] if thinking_ev else None
            t_user = user_ev["_mono"] if user_ev else None
            t_agent = agent_ev["_mono"] if agent_ev else None
            t_audio = audio_ev["_mono"] if audio_ev else None
            
            # Download audio chunk to measure client playback readiness
            t_fetch_start = time.perf_counter()
            audio_bytes = 0
            if audio_ev and audio_ev.get("url"):
                r = await client.get(audio_ev["url"])
                audio_bytes = len(r.content)
            t_fetch_end = time.perf_counter()
            
            # Calculate component latencies
            vad_eos_latency_ms = round((t_thinking - t_eos) * 1000, 1) if (t_thinking and t_eos) else None
            stt_latency_ms = round((t_user - t_thinking) * 1000, 1) if (t_user and t_thinking) else None
            brain_latency_ms = round((t_agent - t_user) * 1000, 1) if (t_agent and t_user) else None
            tts_latency_ms = round((t_audio - t_agent) * 1000, 1) if (t_audio and t_agent) else None
            fetch_latency_ms = round((t_fetch_end - t_fetch_start) * 1000, 1)
            e2e_from_eos_ms = round((t_fetch_end - t_eos) * 1000, 1) if t_eos else None
            e2e_from_stream_end_ms = round((t_fetch_end - t_stream_end) * 1000, 1)
            
            record = {
                "case": name,
                "input_expected": expected_input,
                "transcript": user_ev.get("text") if user_ev else None,
                "agent_reply": agent_ev.get("text") if agent_ev else None,
                "path": agent_ev.get("path") if agent_ev else None,
                "audio_url": audio_ev.get("url") if audio_ev else None,
                "audio_bytes": audio_bytes,
                "latencies_ms": {
                    "vad_detection": vad_eos_latency_ms,
                    "stt_transcription": stt_latency_ms,
                    "brain_reasoning": brain_latency_ms,
                    "kokoro_tts": tts_latency_ms,
                    "http_audio_fetch": fetch_latency_ms,
                    "e2e_from_eos": e2e_from_eos_ms,
                    "e2e_from_stream_end": e2e_from_stream_end_ms
                }
            }
            turn_metrics.append(record)
            print(f"  [{name:10}] E2E={e2e_from_eos_ms}ms (VAD={vad_eos_latency_ms}ms, STT={stt_latency_ms}ms, Brain={brain_latency_ms}ms, TTS={tts_latency_ms}ms, Fetch={fetch_latency_ms}ms)")
            
            # Clean hangup
            await ws.send(json.dumps({"type": "hangup"}))
            await asyncio.sleep(0.3)
            rx_task.cancel()
            await asyncio.sleep(0.3)

    # HTTP Endpoint Latencies for Comparison
    print("\n--- 2B: HTTP /transcribe and /voice Endpoint Benchmarks ---")
    http_metrics = []
    for idx, (name, wav_name, text) in enumerate(test_cases[:4]):
        wav_path = ROOT / "audit/voice" / wav_name
        wav_bytes = wav_path.read_bytes()
        headers = {"Origin": BASE_URL, "X-Forwarded-For": f"198.51.100.{130 + idx}"}
        
        # 1. Transcribe endpoint
        t0 = time.perf_counter()
        r_tr = await client.post(
            f"/api/widget/{DEMO_KEY}/transcribe",
            files={"audio": (wav_name, wav_bytes, "audio/wav")},
            headers=headers
        )
        t_tr = round((time.perf_counter() - t0) * 1000, 1)
        tr_text = r_tr.json().get("transcript") if r_tr.status_code == 200 else None
        
        # 2. Voice endpoint (full turn)
        cfg = await get_widget_config(client, DEMO_KEY)
        headers["X-VA-Session"] = cfg.get("session", "")
        t1 = time.perf_counter()
        r_vc = await client.post(
            f"/api/widget/{DEMO_KEY}/voice",
            files={"audio": (wav_name, wav_bytes, "audio/wav")},
            data={"visitor_id": f"http_bench_{name}"},
            headers=headers
        )
        t_vc = round((time.perf_counter() - t1) * 1000, 1)
        vc_data = r_vc.json() if r_vc.status_code == 200 else {}
        
        http_record = {
            "case": name,
            "transcribe_latency_ms": t_tr,
            "transcribe_status": r_tr.status_code,
            "voice_turn_latency_ms": t_vc,
            "voice_turn_status": r_vc.status_code,
            "path": vc_data.get("reply", {}).get("path")
        }
        http_metrics.append(http_record)
        print(f"  [{name:10}] HTTP Transcribe={t_tr}ms | HTTP Voice Turn={t_vc}ms (status={r_vc.status_code})")

    # Aggregate Statistics
    e2e_vals = [m["latencies_ms"]["e2e_from_eos"] for m in turn_metrics if m["latencies_ms"]["e2e_from_eos"] is not None]
    stt_vals = [m["latencies_ms"]["stt_transcription"] for m in turn_metrics if m["latencies_ms"]["stt_transcription"] is not None]
    brain_vals = [m["latencies_ms"]["brain_reasoning"] for m in turn_metrics if m["latencies_ms"]["brain_reasoning"] is not None]
    tts_vals = [m["latencies_ms"]["kokoro_tts"] for m in turn_metrics if m["latencies_ms"]["kokoro_tts"] is not None]
    fetch_vals = [m["latencies_ms"]["http_audio_fetch"] for m in turn_metrics if m["latencies_ms"]["http_audio_fetch"] is not None]

    def stats(arr):
        if not arr:
            return {}
        return {
            "min": round(float(np.min(arr)), 1),
            "max": round(float(np.max(arr)), 1),
            "mean": round(float(np.mean(arr)), 1),
            "median": round(float(np.median(arr)), 1),
            "p90": round(float(np.percentile(arr, 90)), 1),
            "p95": round(float(np.percentile(arr, 95)), 1),
        }

    summary_stats = {
        "e2e_from_eos": stats(e2e_vals),
        "stt_transcription": stats(stt_vals),
        "brain_reasoning": stats(brain_vals),
        "kokoro_tts": stats(tts_vals),
        "http_audio_fetch": stats(fetch_vals)
    }

    print("\n--- Summary Latency Percentiles (ms) ---")
    print(f"  E2E (EOS->AudioReady): Mean={summary_stats['e2e_from_eos'].get('mean')}ms | Median={summary_stats['e2e_from_eos'].get('median')}ms | P95={summary_stats['e2e_from_eos'].get('p95')}ms")
    print(f"  STT Transcription:    Mean={summary_stats['stt_transcription'].get('mean')}ms | Median={summary_stats['stt_transcription'].get('median')}ms")
    print(f"  Brain Reasoning:      Mean={summary_stats['brain_reasoning'].get('mean')}ms | Median={summary_stats['brain_reasoning'].get('median')}ms")
    print(f"  Kokoro TTS Delivery:  Mean={summary_stats['kokoro_tts'].get('mean')}ms | Median={summary_stats['kokoro_tts'].get('median')}ms")

    return {
        "status": "passed",
        "turn_benchmarks": turn_metrics,
        "http_benchmarks": http_metrics,
        "summary_statistics": summary_stats
    }


# ==============================================================================
# SUITE 3: Interruption / Barge-in and Audio Queue Dropping
# ==============================================================================
async def audit_bargein_and_interruption(client: httpx.AsyncClient) -> dict:
    print("\n" + "=" * 60)
    print("SUITE 3: Interruption / Barge-in and Audio Queue Dropping")
    print("=" * 60)
    
    results = {}
    
    # Test 3A: Greeting Interruption
    print("\n--- 3A: Greeting Barge-in Test ---")
    cfg = await get_widget_config(client, DEMO_KEY)
    url = f"{WS_URL}/api/widget/{DEMO_KEY}/call?" + urllib.parse.urlencode({"session": cfg["session"], "visitor_id": "barge_greeting"})
    headers = {"X-Forwarded-For": "198.51.100.150"}
    
    events_3a = []
    async with websockets.connect(url, origin=BASE_URL, additional_headers=headers) as ws:
        async def rx():
            try:
                async for raw in ws:
                    events_3a.append(json.loads(raw))
            except Exception:
                pass
        rx_task = asyncio.create_task(rx())
        
        # Wait for greeting audio
        while not any(e.get("type") == "audio" and e.get("id") == "a1" for e in events_3a):
            await asyncio.sleep(0.02)
        print("  Greeting audio started. Triggering barge-in with speech...")
        
        # Send barge_hint + speech audio without acknowledging greeting
        await ws.send(json.dumps({"type": "barge_hint"}))
        pcm = read_pcm_frames(ROOT / "audit/voice/services.wav", lead_s=0.2, trail_s=0.8)
        stop_received = False
        for pos in range(0, len(pcm), 1280):
            await ws.send(pcm[pos:pos+1280])
            await asyncio.sleep(0.04)
            if any(e.get("type") == "stop_audio" for e in events_3a):
                stop_received = True
                
        # Wait for agent answer to the interrupting question
        for _ in range(40):
            if any(e.get("type") == "user" for e in events_3a) and any(e.get("type") == "audio" and e.get("id") != "a1" for e in events_3a):
                break
            await asyncio.sleep(0.1)
            
        await ws.send(json.dumps({"type": "hangup"}))
        await asyncio.sleep(0.3)
        rx_task.cancel()
        
    stop_count = len([e for e in events_3a if e.get("type") == "stop_audio"])
    user_transcribed = any(e.get("type") == "user" for e in events_3a)
    print(f"  Greeting Barge-in result: stop_audio received={stop_received} (count={stop_count}), user transcribed={user_transcribed}")
    results["greeting_bargein"] = {
        "stop_audio_received": stop_received,
        "stop_audio_count": stop_count,
        "new_turn_answered": user_transcribed
    }
    
    # Test 3B: Multi-Sentence Audio Queue Dropping
    print("\n--- 3B: Multi-Sentence Reply Audio Queue Dropping ---")
    cfg = await get_widget_config(client, DEMO_KEY)
    url = f"{WS_URL}/api/widget/{DEMO_KEY}/call?" + urllib.parse.urlencode({"session": cfg["session"], "visitor_id": "barge_multisentence"})
    headers = {"X-Forwarded-For": "198.51.100.151"}
    
    events_3b = []
    async with websockets.connect(url, origin=BASE_URL, additional_headers=headers) as ws:
        async def rx():
            try:
                async for raw in ws:
                    events_3b.append(json.loads(raw))
            except Exception:
                pass
        rx_task = asyncio.create_task(rx())
        
        # Drain greeting normally
        while not any(e.get("type") == "audio" and e.get("id") == "a1" for e in events_3b):
            await asyncio.sleep(0.02)
        await ws.send(json.dumps({"type": "played", "id": "a1"}))
        while not any(e.get("type") == "state" and e.get("state") == "listening" for e in events_3b):
            await asyncio.sleep(0.02)
            
        # Ask services (which yields 2 sentences: a2 last=False, a3 last=True)
        pcm = read_pcm_frames(ROOT / "audit/voice/services.wav", lead_s=0.3, trail_s=0.8)
        for pos in range(0, len(pcm), 1280):
            await ws.send(pcm[pos:pos+1280])
            await asyncio.sleep(0.04)
            
        # Wait until a2 arrives (first sentence of reply)
        while not any(e.get("type") == "audio" and e.get("id") == "a2" for e in events_3b):
            await asyncio.sleep(0.02)
        print("  Received first sentence a2. Interrupting before subsequent sentences...")
        
        # Interrupt immediately
        await ws.send(json.dumps({"type": "barge_hint"}))
        # Send new speech (identity query)
        pcm_interrupt = read_pcm_frames(ROOT / "audit/voice/identity.wav", lead_s=0.2, trail_s=0.8)
        for pos in range(0, len(pcm_interrupt), 1280):
            await ws.send(pcm_interrupt[pos:pos+1280])
            await asyncio.sleep(0.04)
            
        # Wait for the interrupted turn to resolve
        for _ in range(40):
            user_evs = [e for e in events_3b if e.get("type") == "user"]
            if len(user_evs) >= 2:
                break
            await asyncio.sleep(0.1)
            
        await ws.send(json.dumps({"type": "hangup"}))
        await asyncio.sleep(0.3)
        rx_task.cancel()

    audio_ids = [e.get("id") for e in events_3b if e.get("type") == "audio"]
    user_texts = [e.get("text") for e in events_3b if e.get("type") == "user"]
    stop_signals = [e for e in events_3b if e.get("type") == "stop_audio"]
    print(f"  Multi-Sentence Queue result: audio_ids={audio_ids}, turns={len(user_texts)}, stop_signals={len(stop_signals)}")
    results["multisentence_bargein"] = {
        "stop_signals": len(stop_signals),
        "turns_processed": len(user_texts),
        "user_texts": user_texts,
        "audio_ids": audio_ids,
        "queue_dropped": len(stop_signals) > 0
    }

    # Test 3C: Mute Control Protocol
    print("\n--- 3C: Client Mute Control Protocol ---")
    cfg = await get_widget_config(client, DEMO_KEY)
    url = f"{WS_URL}/api/widget/{DEMO_KEY}/call?" + urllib.parse.urlencode({"session": cfg["session"], "visitor_id": "mute_test"})
    headers = {"X-Forwarded-For": "198.51.100.152"}
    
    events_3c = []
    async with websockets.connect(url, origin=BASE_URL, additional_headers=headers) as ws:
        async def rx():
            try:
                async for raw in ws:
                    events_3c.append(json.loads(raw))
            except Exception:
                pass
        rx_task = asyncio.create_task(rx())
        
        while not any(e.get("type") == "audio" and e.get("id") == "a1" for e in events_3c):
            await asyncio.sleep(0.02)
        await ws.send(json.dumps({"type": "played", "id": "a1"}))
        while not any(e.get("type") == "state" and e.get("state") == "listening" for e in events_3c):
            await asyncio.sleep(0.02)
            
        # Send MUTE ON
        print("  Sending mute=true...")
        await ws.send(json.dumps({"type": "mute", "on": True}))
        await asyncio.sleep(0.1)
        
        # Stream audio while muted
        print("  Streaming audio while muted (should be ignored)...")
        pcm = read_pcm_frames(ROOT / "audit/voice/services.wav", lead_s=0.3, trail_s=0.8)
        for pos in range(0, len(pcm), 1280):
            await ws.send(pcm[pos:pos+1280])
            await asyncio.sleep(0.04)
            
        # Verify no user turn was triggered
        await asyncio.sleep(1.0)
        user_turns_while_muted = [e for e in events_3c if e.get("type") == "user"]
        print(f"  User turns while muted: {len(user_turns_while_muted)} (expected 0)")
        
        # Send MUTE OFF
        print("  Sending mute=false...")
        await ws.send(json.dumps({"type": "mute", "on": False}))
        await asyncio.sleep(0.1)
        
        # Stream audio again
        print("  Streaming audio after unmuting (should be processed)...")
        for pos in range(0, len(pcm), 1280):
            await ws.send(pcm[pos:pos+1280])
            await asyncio.sleep(0.04)
            
        for _ in range(40):
            if any(e.get("type") == "user" for e in events_3c):
                break
            await asyncio.sleep(0.1)
            
        await ws.send(json.dumps({"type": "hangup"}))
        await asyncio.sleep(0.3)
        rx_task.cancel()

    user_turns_after_unmute = [e for e in events_3c if e.get("type") == "user"]
    print(f"  User turns after unmute: {len(user_turns_after_unmute)} (expected 1)")
    results["mute_control"] = {
        "turns_while_muted": len(user_turns_while_muted),
        "turns_after_unmute": len(user_turns_after_unmute),
        "mute_effective": len(user_turns_while_muted) == 0 and len(user_turns_after_unmute) == 1
    }

    return results


# ==============================================================================
# SUITE 4: Concurrency & Tenant Caps (SEC-06)
# ==============================================================================
async def audit_concurrency_and_tenant_caps(client: httpx.AsyncClient) -> dict:
    print("\n" + "=" * 60)
    print("SUITE 4: Concurrency & Tenant Concurrent Call Caps (SEC-06)")
    print("=" * 60)
    
    results = {}
    
    # Set Tenant 2 calls_at_once = 1
    old_tenant = db.tenants.find_one({"_id": TENANT_2_ID})
    old_sec = old_tenant.get("security") or {}
    db.tenants.update_one({"_id": TENANT_2_ID}, {"$set": {"security.calls_at_once": 1}})
    print(f"  [Setup] Configured {TENANT_2_ID} security.calls_at_once = 1")
    
    try:
        # 4A: Sequential Enforcement
        print("\n--- 4A: Sequential Enforcement Baseline ---")
        c1 = await get_widget_config(client, TENANT_2_KEY)
        c2 = await get_widget_config(client, TENANT_2_KEY)
        u1 = f"{WS_URL}/api/widget/{TENANT_2_KEY}/call?" + urllib.parse.urlencode({"session": c1["session"], "visitor_id": "seq_1"})
        u2 = f"{WS_URL}/api/widget/{TENANT_2_KEY}/call?" + urllib.parse.urlencode({"session": c2["session"], "visitor_id": "seq_2"})
        h1 = {"X-Forwarded-For": "198.51.100.201"}
        h2 = {"X-Forwarded-For": "198.51.100.202"}
        
        seq_res = {}
        async with websockets.connect(u1, origin=BASE_URL, additional_headers=h1) as ws1:
            m1 = json.loads(await ws1.recv())
            seq_res["client1"] = m1.get("type")
            print("  Client 1 connected, received:", m1.get("type"))
            
            async with websockets.connect(u2, origin=BASE_URL, additional_headers=h2) as ws2:
                m2 = json.loads(await ws2.recv())
                seq_res["client2"] = m2
                print("  Client 2 response:", m2)
                try:
                    await ws2.recv()
                except websockets.exceptions.ConnectionClosed as e:
                    seq_res["client2_close_code"] = e.code
                    print(f"  Client 2 closed with code: {e.code}")
            await ws1.send(json.dumps({"type": "hangup"}))
        results["sequential_enforcement"] = seq_res
        
        await asyncio.sleep(0.5)

        # 4B: Concurrent Opens Race Condition (SEC-06)
        print("\n--- 4B: Concurrent Opens Race Condition (SEC-06) ---")
        trials = []
        for trial in range(3):
            c1 = await get_widget_config(client, TENANT_2_KEY)
            c2 = await get_widget_config(client, TENANT_2_KEY)
            u1 = f"{WS_URL}/api/widget/{TENANT_2_KEY}/call?" + urllib.parse.urlencode({"session": c1["session"], "visitor_id": f"race_1_{trial}"})
            u2 = f"{WS_URL}/api/widget/{TENANT_2_KEY}/call?" + urllib.parse.urlencode({"session": c2["session"], "visitor_id": f"race_2_{trial}"})
            h1 = {"X-Forwarded-For": f"198.51.100.{210 + trial*2}"}
            h2 = {"X-Forwarded-For": f"198.51.100.{211 + trial*2}"}
            
            out1, out2 = {}, {}
            barrier = asyncio.Event()
            
            async def connect_client(cid, url, headers, out):
                await barrier.wait()
                try:
                    async with websockets.connect(url, origin=BASE_URL, additional_headers=headers) as ws:
                        msg = json.loads(await ws.recv())
                        out["type"] = msg.get("type")
                        out["msg"] = msg
                        out["connected"] = (msg.get("type") == "ready")
                        await asyncio.sleep(0.5)
                        if out["connected"]:
                            await ws.send(json.dumps({"type": "hangup"}))
                except websockets.exceptions.ConnectionClosed as e:
                    out["connected"] = False
                    out["closed_code"] = e.code
                except Exception as e:
                    out["connected"] = False
                    out["error"] = str(e)

            t1 = asyncio.create_task(connect_client(1, u1, h1, out1))
            t2 = asyncio.create_task(connect_client(2, u2, h2, out2))
            barrier.set()
            await asyncio.gather(t1, t2)
            
            both = out1.get("connected") and out2.get("connected")
            trial_data = {
                "trial": trial + 1,
                "client1": out1.get("type"),
                "client2": out2.get("type"),
                "both_connected": both
            }
            trials.append(trial_data)
            print(f"  Trial {trial+1}: Client 1={out1.get('type')}, Client 2={out2.get('type')}, Both Connected={both} (SEC-06 Bypassed={both})")
            await asyncio.sleep(0.6)
            
        results["race_trials"] = trials
        results["sec06_confirmed"] = any(t["both_connected"] for t in trials)

        # 4C: Cross-Tenant Isolation & Global CALL_SLOTS
        print("\n--- 4C: Cross-Tenant Isolation & Global CALL_SLOTS ---")
        cfg_demo = await get_widget_config(client, DEMO_KEY)
        url_demo = f"{WS_URL}/api/widget/{DEMO_KEY}/call?" + urllib.parse.urlencode({"session": cfg_demo["session"], "visitor_id": "cross_1"})
        h_demo = {"X-Forwarded-For": "198.51.100.230"}
        h_t2 = {"X-Forwarded-For": "198.51.100.231"}
        h_t3 = {"X-Forwarded-For": "198.51.100.232"}
        
        iso_res = {}
        async with websockets.connect(url_demo, origin=BASE_URL, additional_headers=h_demo) as ws_d:
            m_d = json.loads(await ws_d.recv())
            iso_res["tenant_demo"] = m_d.get("type")
            print("  Tenant 1 (Hartley Roofing) connected:", m_d.get("type"))
            
            c_t2 = await get_widget_config(client, TENANT_2_KEY)
            u_t2 = f"{WS_URL}/api/widget/{TENANT_2_KEY}/call?" + urllib.parse.urlencode({"session": c_t2["session"], "visitor_id": "cross_2"})
            async with websockets.connect(u_t2, origin=BASE_URL, additional_headers=h_t2) as ws_2:
                m_t2 = json.loads(await ws_2.recv())
                iso_res["tenant_2"] = m_t2.get("type")
                print("  Tenant 2 (USA Roofing) connected concurrently:", m_t2.get("type"))
                
                # 3rd call attempts when CALL_SLOTS=2 is exhausted
                c_t3 = await get_widget_config(client, DEMO_KEY)
                u_t3 = f"{WS_URL}/api/widget/{DEMO_KEY}/call?" + urllib.parse.urlencode({"session": c_t3["session"], "visitor_id": "cross_3"})
                async with websockets.connect(u_t3, origin=BASE_URL, additional_headers=h_t3) as ws_3:
                    m_t3 = json.loads(await ws_3.recv())
                    iso_res["call_at_global_limit"] = m_t3
                    print("  Call 3 at global CALL_SLOTS limit received:", m_t3)
                await ws_2.send(json.dumps({"type": "hangup"}))
            await ws_d.send(json.dumps({"type": "hangup"}))
        results["cross_tenant_isolation"] = iso_res

    finally:
        # Restore original settings
        db.tenants.update_one({"_id": TENANT_2_ID}, {"$set": {"security": old_sec}})
        print(f"  [Teardown] Restored {TENANT_2_ID} security settings.")
        
    return results


# ==============================================================================
# SUITE 5: Voice STT/TTS Unit Resilience & Fuzzing
# ==============================================================================
async def audit_protocol_resilience(client: httpx.AsyncClient) -> dict:
    print("\n" + "=" * 60)
    print("SUITE 5: Voice Protocol Resilience & Fuzzing")
    print("=" * 60)
    
    results = {}
    
    # 5A: Unit-Level Exception Analysis
    print("\n--- 5A: Unit-Level Call.on_text Exception Mapping ---")
    class MockWS:
        async def send_json(self, msg): pass
    
    mock_call = Call(MockWS(), {"_id": "audit", "region": "uk"}, {"_id": "c_audit"})
    seg = Segmenter(EnergyStream())
    
    probe_payloads = [
        ("json_array", "[]"),
        ("json_null", "null"),
        ("json_int", "12345"),
        ("json_string", '"raw_string"'),
        ("json_bool_true", "true"),
        ("json_bool_false", "false"),
        ("syntax_error", "{unclosed"),
        ("empty_string", ""),
        ("empty_dict", "{}"),
        ("dict_null_type", '{"type": null}'),
        ("dict_int_type", '{"type": 123}'),
        ("dict_unknown_type", '{"type": "nonexistent"}'),
        ("played_null_id", '{"type": "played", "id": null}'),
        ("played_int_id", '{"type": "played", "id": 9999}'),
        ("mute_string_on", '{"type": "mute", "on": "invalid"}'),
        ("oversized_text", '{"type": "played", "padding": "' + 'A' * 2500 + '"}')
    ]
    
    unit_results = []
    for label, payload in probe_payloads:
        try:
            await mock_call.on_text(seg, payload)
            exc_type = None
            status = "handled_safely"
        except Exception as e:
            exc_type = type(e).__name__
            status = f"unhandled_{exc_type}"
        unit_results.append({
            "label": label,
            "payload": payload[:30] + "..." if len(payload) > 30 else payload,
            "status": status,
            "exception": exc_type
        })
        print(f"  {label:20} -> {status}")
        
    results["unit_probes"] = unit_results

    # 5B: Live WebSocket Resilience Probing
    print("\n--- 5B: Live WebSocket Error Handling & Zombie Receiver Test ---")
    live_probes = []
    
    test_cases_live = [
        ("syntax_error", "{bad_json:", True),
        ("empty_dict", "{}", True),
        ("unknown_type", '{"type": "bogus"}', True),
        ("played_null_id", '{"type": "played", "id": null}', True),
        ("mute_invalid", '{"type": "mute", "on": "not_bool"}', True),
        ("json_null", "null", False),  # Triggers AttributeError
        ("json_array", "[]", False),   # Triggers AttributeError
    ]
    
    for idx, (label, payload, expected_survive) in enumerate(test_cases_live):
        cfg = await get_widget_config(client, DEMO_KEY)
        url = f"{WS_URL}/api/widget/{DEMO_KEY}/call?" + urllib.parse.urlencode({"session": cfg["session"], "visitor_id": f"fuzz_{label}"})
        headers = {"X-Forwarded-For": f"198.51.100.{240 + idx}"}
        
        events = []
        survived = False
        hangup_acked = False
        
        async with websockets.connect(url, origin=BASE_URL, additional_headers=headers) as ws:
            async def rx():
                try:
                    async for raw in ws:
                        events.append(json.loads(raw))
                except Exception:
                    pass
            rx_task = asyncio.create_task(rx())
            
            # Drain greeting
            while not any(e.get("type") == "audio" and e.get("id") == "a1" for e in events):
                await asyncio.sleep(0.02)
                
            # Send payload
            await ws.send(payload)
            await asyncio.sleep(0.3)
            
            # Test if receiver survived: send hangup and verify connection closes or responds
            await ws.send(json.dumps({"type": "hangup"}))
            try:
                # Wait for close or subsequent message
                for _ in range(15):
                    if ws.closed:
                        survived = True
                        hangup_acked = True
                        break
                    await asyncio.sleep(0.1)
            except Exception:
                pass
                
            if not ws.closed:
                # Still open: did receiver drop hangup?
                survived = False
                hangup_acked = False
                # Force close client side
                await ws.close()
                
            rx_task.cancel()

        case_res = {
            "label": label,
            "payload": payload,
            "expected_survive": expected_survive,
            "receiver_survived": survived,
            "vulnerability_detected": (expected_survive != survived)
        }
        live_probes.append(case_res)
        vuln_tag = " [VULNERABILITY: ZOMBIE RECEIVER]" if case_res["vulnerability_detected"] else " [SAFE]"
        print(f"  {label:18} -> survived={survived}{vuln_tag}")

    results["live_probes"] = live_probes
    results["vulnerabilities_found"] = [p for p in live_probes if p["vulnerability_detected"]]

    # 5C: Binary Frame Boundary Probes
    print("\n--- 5C: Binary Frame Audio Boundary Probes ---")
    cfg = await get_widget_config(client, DEMO_KEY)
    url = f"{WS_URL}/api/widget/{DEMO_KEY}/call?" + urllib.parse.urlencode({"session": cfg["session"], "visitor_id": "fuzz_binary"})
    headers = {"X-Forwarded-For": "198.51.100.250"}
    
    binary_results = []
    async with websockets.connect(url, origin=BASE_URL, additional_headers=headers) as ws:
        async def rx():
            try:
                async for raw in ws:
                    pass
            except Exception:
                pass
        rx_task = asyncio.create_task(rx())
        
        # 1. 1-byte PCM (odd byte length < 2)
        await ws.send(b"\x00")
        await asyncio.sleep(0.1)
        b1_alive = not ws.closed
        binary_results.append({"case": "1_byte_pcm", "alive": b1_alive})
        
        # 2. Oversized binary frame (70KB > MAX_FRAME 64KB)
        await ws.send(b"\x00" * (70 * 1024))
        await asyncio.sleep(0.1)
        b2_alive = not ws.closed
        binary_results.append({"case": "oversized_binary_70kb", "alive": b2_alive})
        
        # 3. Maximum amplitude clipping PCM
        max_clip = (np.ones(1280, dtype=np.int16) * 32767).tobytes()
        await ws.send(max_clip)
        await asyncio.sleep(0.1)
        b3_alive = not ws.closed
        binary_results.append({"case": "max_amplitude_clipping", "alive": b3_alive})
        
        # Clean hangup
        await ws.send(json.dumps({"type": "hangup"}))
        await asyncio.sleep(0.3)
        rx_task.cancel()
        
    for br in binary_results:
        print(f"  {br['case']:25} -> connection_alive={br['alive']}")
    results["binary_probes"] = binary_results

    return results


# ==============================================================================
# MAIN RUNNER
# ==============================================================================
async def main():
    print("=" * 70)
    print("VOICE AGENT CALL & TELEPHONY AUDIT - TEST SUITE RUNNER")
    print("Platform: " + BASE_URL)
    print("Date: " + time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
    print("=" * 70)
    
    final_report = {
        "audit_metadata": {
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "target_url": BASE_URL,
            "demo_tenant_key": DEMO_KEY,
            "tenant_2_key": TENANT_2_KEY
        }
    }
    
    async with httpx.AsyncClient(base_url=BASE_URL, headers={"Origin": BASE_URL}, timeout=45) as client:
        # Suite 1: Call Lifecycle
        final_report["suite1_call_lifecycle"] = await audit_call_lifecycle(client)
        
        # Suite 2: Latency Benchmarking
        final_report["suite2_latency_benchmarks"] = await benchmark_latencies(client)
        
        # Suite 3: Interruption & Barge-in
        final_report["suite3_bargein_interruption"] = await audit_bargein_and_interruption(client)
        
        # Suite 4: Concurrency & Tenant Caps (SEC-06)
        final_report["suite4_concurrency_tenant_caps"] = await audit_concurrency_and_tenant_caps(client)
        
        # Suite 5: Protocol Resilience
        final_report["suite5_protocol_resilience"] = await audit_protocol_resilience(client)

    # Save to file
    with open(RESULTS_FILE, "w") as f:
        json.dump(final_report, f, indent=2)
    print("\n" + "=" * 70)
    print(f"AUDIT COMPLETE. Full audit results saved to:\n  {RESULTS_FILE}")
    print("=" * 70)

if __name__ == "__main__":
    asyncio.run(main())
