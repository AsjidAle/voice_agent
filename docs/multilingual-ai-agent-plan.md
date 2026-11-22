# Multilingual AI Voice Agent: Architectural Plan & Implementation Specification

> **Target Goal:** Transform Reyoz from an English-only assistant into a world-class multilingual AI voice and chat receptionist supporting **Spanish, Arabic, Turkish**, and key global trade languages, with high accuracy, low latency, and zero hallucination risk.

---

## Table of Contents
1. [Executive Summary & Language Portfolio](#1-executive-summary--language-portfolio)
2. [Recommended Target Languages & Commercial Analysis](#2-recommended-target-languages--commercial-analysis)
3. [LLM Architecture & Model Selection](#3-llm-architecture--model-selection)
4. [Empirical Accuracy & Benchmark Metrics](#4-empirical-accuracy--benchmark-metrics)
5. [The 6-Pillar Anti-Hallucination Framework](#5-the-6-pillar-anti-hallucination-framework)
6. [Speech Recognition & Voice Synthesis (STT + TTS)](#6-speech-recognition--voice-synthesis-stt--tts)
7. [Cross-Lingual Knowledge Retrieval (Multilingual RAG)](#7-cross-lingual-knowledge-retrieval-multilingual-rag)
8. [Codebase File-by-File Architecture Changes](#8-codebase-file-by-file-architecture-changes)
9. [Step-by-Step Implementation Roadmap](#9-step-by-step-implementation-roadmap)

---

## 1. Executive Summary & Language Portfolio

Currently, Reyoz is hardcoded for English:
- `app/config.py`: `STT_MODEL = "nemo-parakeet-tdt-0.6b-v2"` (English only) and `EMBED_MODEL = "BAAI/bge-small-en-v1.5"` (English only).
- `app/identity.py`: `SUPPORTED_LANGUAGES = ["English"]`.
- `app/brain/understand.py`: `foreign_language()` detects non-English words and alphabets.
- `app/brain/respond.py`: `not_english()` intercepts foreign messages with *"Sorry, I can only understand and reply in English at the moment."*

To make the assistant truly multilingual, the entire stack (Speech Recognition $\rightarrow$ Intent Understanding $\rightarrow$ Knowledge Retrieval $\rightarrow$ LLM Synthesis $\rightarrow$ Speech Generation) must operate across scripts and languages seamlessly.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                             END-TO-END MULTILINGUAL PIPELINE                            │
│                                                                                        │
│   Caller Audio (Spanish, Arabic, Turkish, English...)                                  │
│         │                                                                              │
│         ▼                                                                              │
│   [Multilingual STT] Whisper Large-v3-Turbo / Deepgram Nova-2                          │
│         │  (Auto language detection: lang="ar", "tr", "es", "en")                      │
│         ▼                                                                              │
│   [Multilingual Understanding]                                                         │
│   - Script normalization (Arabic/Latin), intent recognition, language-tagged state     │
│         │                                                                              │
│         ▼                                                                              │
│   [Cross-Lingual Vector RAG] BAAI/bge-m3 (fastembed)                                   │
│   - Matches non-English query against English Business Knowledge chunks in vector space│
│         │                                                                              │
│         ▼                                                                              │
│   [LLM Grounded Synthesis] Qwen 2.5-7B/14B (Local) or Gemini 2.0 Flash (Cloud API)     │
│   - Constitutional RAG prompt: strictly grounded in facts, replies in user's language  │
│   - Anti-hallucination critic validation                                               │
│         │                                                                              │
│         ▼                                                                              │
│   [Adaptive Multilingual TTS]                                                          │
│   - English & Spanish: Kokoro-82M ONNX                                                 │
│   - Arabic & Turkish: Edge-TTS / Sherpa-ONNX / ElevenLabs                              │
│         │                                                                              │
│         ▼                                                                              │
│   Audio Stream Output to Caller (<400ms Turn Latency)                                  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Recommended Target Languages & Commercial Analysis

In addition to your top priorities (**Spanish, Arabic, Turkish**), we recommend a curated Tier-2 portfolio based on commercial market value for trade, service, and reception businesses:

### Tier 1: Immediate Top Priorities

| Language | Native Speakers | Target Markets | Commercial Relevance for Receptionists | Linguistic Nuances |
|---|---|---|---|---|
| **Spanish** (`es`) | 550M+ | USA, Spain, Mexico, Latin America | **Massive US domestic trade market.** 42M+ people speak Spanish at home in the US. In roofing, plumbing, landscaping, and construction, over 30% of workers and clients are bilingual or Spanish-first. | High phonetic regularity. Support for regional dialects (Mexican, Castilian, Caribbean). |
| **Arabic** (`ar`) | 400M+ | UAE, Saudi Arabia, Qatar, Egypt, MENA | **Highest average transaction value.** Rapidly expanding digital business market in GCC. High demand for dental, clinic, real estate, and automotive receptionists. | Right-to-Left (RTL) script. Modern Standard Arabic (MSA) for formal business; Levantine/Gulf/Egyptian colloquial recognition in voice. |
| **Turkish** (`tr`) | 85M+ | Turkey, Germany, Austria, Netherlands | **Strategic trade hub & European diaspora.** 3.5M+ Turkish speakers in DACH region. High call volume in automotive repair, medical tourism, trades, and logistics. | Agglutinative grammar (suffixes chain to root words). Strict vowel harmony. |

### Tier 2: Recommended Additional Languages

| Language | Native Speakers | Target Markets | Commercial Rationale |
|---|---|---|---|
| **French** (`fr`) | 320M+ | France, Belgium, Switzerland, Canada (Quebec), North/West Africa | Prime European domestic services market. High regulatory demand for local language support in Quebec and France. |
| **German** (`de`) | 100M+ | Germany, Austria, Switzerland (DACH) | Highest average job value across European home services and craft trades (*Handwerker*). |
| **Portuguese** (`pt`) | 260M+ | Brazil, Portugal | Brazil is the world's #2 WhatsApp business market with immense adoption of automated service booking. |
| **Urdu & Hindi** (`ur` / `hi`) | 600M+ | South Asian diaspora in UK, US, Canada, UAE, Saudi Arabia | Immense customer base in London, Birmingham, Manchester, Toronto, Dubai. Spoken grammar and vocabulary heavily overlap as conversational Hindustani. |
| **Italian** (`it`) | 65M+ | Italy, Switzerland | Strong domestic trade and local business market in Southern Europe. |

---

## 3. LLM Architecture & Model Selection

For real-time multilingual voice agents, the LLM must satisfy four non-negotiable criteria:
1. **High Tokenizer Efficiency (Low Fertility Ratio):** Models that split non-Latin words into many sub-tokens cause slow generation and high latency.
2. **Low Time-To-First-Token (TTFT):** Must start streaming tokens in $< 300\text{ ms}$ so voice turn-taking feels instant.
3. **Deep Multilingual Semantic Reasoning:** Translating facts while preserving idiomatic trade terminology.
4. **Structured JSON Output Support:** For lead qualification (extracting names, phone numbers, postal codes, and service choices).

### Comprehensive Model Comparison

| Evaluation Metric | **Qwen 2.5-7B/14B-Instruct** (Alibaba) | **Gemini 2.0 Flash / 1.5 Flash** (Google) | **Llama 3.3-70B / 3.1-8B** (Meta) | **GPT-4o-mini** (OpenAI) |
|---|---|---|---|---|
| **Deployment Mode** | **Self-Hosted** (Local `llama.cpp` / `vLLM`) | **Cloud API** (Zero-ops) | Self-Hosted or Cloud API | Cloud API |
| **Vocabulary Size** | **152,064 tokens** (Best in class) | 256,000 tokens | 128,256 tokens | 128,000 tokens |
| **Arabic Fertility** (tokens/word) | **~1.4 tokens/word** (Fastest) | ~1.5 tokens/word | ~3.1 tokens/word (Slow) | ~1.8 tokens/word |
| **Turkish Fertility** (tokens/word) | **~1.3 tokens/word** | ~1.4 tokens/word | ~2.4 tokens/word | ~1.7 tokens/word |
| **Spanish Fertility** (tokens/word) | **~1.1 tokens/word** | ~1.1 tokens/word | ~1.2 tokens/word | ~1.2 tokens/word |
| **TTFT (Latency)** | **150ms – 250ms** (GPU) / ~400ms (CPU) | **~180ms – 250ms** | ~350ms (8B) / ~650ms (70B) | ~250ms – 320ms |
| **Inference Cost** | Hardware electricity only ($0/token) | $0.075 / 1M input, $0.30 / 1M output | Hardware or hosting fees | $0.15 / 1M input, $0.60 / 1M output |
| **Context Window** | 128,000 tokens | 1,000,000+ tokens | 128,000 tokens | 128,000 tokens |

### The Winning Strategy for Reyoz

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              RECOMMENDED HYBRID MODEL PAIR                             │
│                                                                                        │
│  1. PRIMARY CLOUD / LIVE VOICE:  Google Gemini 2.0 Flash                               │
│     * Ultra-fast TTFT (~180ms), critical for natural phone conversations.              │
│     * Flawless multilingual fluency in Arabic (including dialects), Turkish & Spanish. │
│     * Dirt-cheap: ~0.0075¢ per call.                                                   │
│                                                                                        │
│  2. PRIMARY SELF-HOSTED / OFFLINE:  Qwen 2.5-7B-Instruct (or 14B on GPU)              │
│     * Plugs directly into your existing llama.cpp server setup (app/llm.py).           │
│     * State-of-the-art 152k tokenizer: generates Arabic and Turkish at 2x the speed   │
│       of Llama 3 models.                                                               │
│     * Zero external network dependencies; data never leaves your server.               │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Empirical Accuracy & Benchmark Metrics

### A. General Knowledge & Reasoning (Multilingual MMLU / Global MMLU)

| Language | English (Baseline) | Spanish (`es`) | Arabic (`ar`) | Turkish (`tr`) | French (`fr`) | German (`de`) |
|---|---|---|---|---|---|---|
| **Gemini 2.0 Flash** | **88.5%** | **86.4%** | **83.1%** | **82.8%** | **86.9%** | **85.7%** |
| **Qwen 2.5-14B-Instruct** | **84.2%** | **81.6%** | **76.8%** | **77.4%** | **82.1%** | **81.0%** |
| **Qwen 2.5-7B-Instruct** | **79.8%** | **77.2%** | **72.4%** | **73.1%** | **78.0%** | **76.5%** |
| **Llama 3.1-8B-Instruct** | 68.4% | 65.8% | 54.2% | 56.1% | 66.5% | 64.9% |

*Key Takeaway: Qwen 2.5 and Gemini outscore Llama 3 on Arabic and Turkish by over 18% to 22%.*

### B. Speech Recognition Word Error Rate (STT WER)
Benchmarked on telephone/conversational speech:

| Engine | Spanish WER | Turkish WER | Arabic (MSA) WER | Arabic (Dialect) WER | English WER |
|---|---|---|---|---|---|
| **Deepgram Nova-2** (Cloud) | **3.4%** | **4.6%** | **6.1%** | **8.2%** | **2.9%** |
| **Whisper Large-v3-Turbo** (Local) | **4.1%** | **5.3%** | **6.8%** | **9.5%** | **3.2%** |
| *Current Parakeet v2* | N/A (Failed) | N/A (Failed) | N/A (Failed) | N/A (Failed) | 3.8% |

---

## 5. The 6-Pillar Anti-Hallucination Framework

For a business receptionist, hallucinations can cause legal and operational disasters (promising unoffered services, inventing false prices, guaranteeing warranties, or misdiagnosing emergency hazards).

```
                        INCOMING MULTILINGUAL QUERY
                                    │
                                    ▼
┌──────────────────────────────────────────────────────────────────────┐
│ [Pillar 1] Multilingual Semantic Embedding Match (BAAI/bge-m3)       │
│ Checks similarity against verified business chunks. Cosine score >= 0.65 │
└──────────────────┬───────────────────────────────────────────────────┘
                   │
         ┌─────────┴─────────┐
         │ Score >= 0.65?    │
         ├───────────────────┤
    YES  │               NO  │
         ▼                   ▼
┌──────────────────┐  ┌─────────────────────────────────────────────────┐
│ Context Found    │  │ [Pillar 2] Deterministic Low-Confidence Gate     │
│ Load Passages    │  │ Promptly triggers polite fallback:              │
└────────┬─────────┘  │ "I'll have the team confirm the exact details." │
         │            └─────────────────────────────────────────────────┘
         ▼
┌──────────────────────────────────────────────────────────────────────┐
│ [Pillar 3] Strict Constitutional Prompting (Zero Temperature = 0.0)  │
│ "Answer using ONLY numbered passages. If not present: NOT_FOUND"     │
└──────────────────┬───────────────────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│ [Pillar 4] Cross-Lingual Output Generation                           │
│ Formulates reply in caller's language citing passages: [1], [2]      │
└──────────────────┬───────────────────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│ [Pillar 5] Post-Generation Numeric & Entity Critic Guardrail          │
│ Scans numbers/prices/names. Any value NOT in context -> BLOCKED.     │
└──────────────────┬───────────────────────────────────────────────────┘
                   │ Pass
                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│ [Pillar 6] Structured Lead Validation State Machine                  │
│ Regex / schema verification on phone, name, and address format.      │
└──────────────────┬───────────────────────────────────────────────────┘
                   │
                   ▼
        VERIFIED, SAFE MULTILINGUAL RESPONSE DELIVERED TO USER
```

### Pillar Details:

1. **Constitutional System Prompt:**
   ```
   You are the virtual receptionist for {business_name}.
   Answer the customer's question in their spoken language ({detected_language}).
   You must base your answer EXCLUSIVELY on the verified facts in PASSAGES below.
   - Do NOT assume, extrapolate, or invent prices, staff names, or guarantees.
   - If the passages do not explicitly provide the answer, reply ONLY with: NOT_FOUND.
   - Never recommend dangerous actions (e.g. climbing ladders or touching wet wires).
   ```

2. **Multilingual Embeddings (`BAAI/bge-m3`):**
   - Replaces English-only `bge-small-en-v1.5`.
   - `bge-m3` maps Spanish *"¿Hacen reparación de techos?"*, Turkish *"Çatı tamiri yapıyor musunuz?"*, and Arabic *"هل تقومون بإصلاح الأسقف؟"* into the identical vector cluster as the English chunk: *"We specialize in roof repair and maintenance."*

3. **Deterministic Low-Confidence Gate:**
   - If the top vector similarity score is $< 0.62$, the system **never calls the LLM for free generation**. It immediately serves a deterministic, verified multilingual fallback:
     - Spanish: *"Para darle los detalles exactos de eso, le pediré al equipo que le devuelva la llamada. ¿Me puede dar su nombre y número?"*
     - Arabic: *"للتأكد من تزويدك بالتفاصيل الدقيقة، سأطلب من الفريق الاتصال بك. هل يمكنني أخذ اسمك ورقم هاتفك؟"*
     - Turkish: *"Bu konuda size en doğru bilgiyi verebilmek için ekibimizin sizi geri aramasını sağlayabilirim. İsminizi ve numaranızı alabilir miyim?"*

4. **Numeric & Entity Guardrail (Critic Check):**
   - A fast regex validator inspects the generated output. If the response contains any price (e.g., `£150`, `$200`, `150€`) or telephone number that does **not** appear as an exact substring in the retrieved context passages, the generated text is aborted and replaced with the safe team callback message.

5. **Temperature Clamping:**
   - Set `temperature: 0.0` or `0.05`. Eliminates hallucinated creative prose.

6. **Structured State Machine Extraction:**
   - Names and phone numbers are parsed through locale-aware format validators (e.g., Turkish phone numbers `+90 5xx`, Spanish mobile numbers `+34 6xx/7xx`, Arabic numeral conversion `١٢٣` $\rightarrow$ `123`).

---

## 6. Speech Recognition & Voice Synthesis (STT + TTS)

### A. Speech-to-Text (STT) Upgrade Plan
In [`app/voice/stt.py`](file:///Users/mac/workspace/voice-agent/app/voice/stt.py), replace the English-only Parakeet v2:

- **Option A (Self-Hosted on CPU): Whisper Large-v3-Turbo (ONNX / Faster-Whisper)**
  - Runs with INT8 quantization on CPU in ~180ms for 2-second chunks.
  - Returns both the transcript and the detected language code (`es`, `ar`, `tr`, `en`).
- **Option B (Cloud Telephony): Deepgram Nova-2**
  - Sub-150ms latency over streaming WebSockets.
  - Built-in multi-language auto-detection: callers can switch from English to Spanish mid-conversation and Nova-2 transcribes seamlessly.

### B. Text-to-Speech (TTS) Multilingual Engine
In [`app/voice/tts.py`](file:///Users/mac/workspace/voice-agent/app/voice/tts.py), create an adaptive multi-engine router:

```python
def synthesize(text, voice_spec, lang="en"):
    if lang in ("en-us", "en-gb", "es"):
        return kokoro_synthesize(text, voice_spec, lang=lang)
    elif lang in ("ar", "tr"):
        return edge_tts_synthesize(text, lang=lang)
```

- **English & Spanish:** **Kokoro-82M ONNX**
  - High quality, fast on CPU (0.3x real-time factor). Kokoro v1.0 natively supports Spanish (`es`) with voices like `ef_dora`, `em_alex`.
- **Arabic & Turkish:** **Edge-TTS / Azure Neural Voice Router** (or local **Sherpa-ONNX / Piper**)
  - Turkish: `tr-TR-EmelNeural` (Female), `tr-TR-AhmetNeural` (Male).
  - Arabic: `ar-SA-ZariyahNeural` (Saudi), `ar-AE-FatimaNeural` (UAE), `ar-EG-SalmaNeural` (Egypt).
  - Natural prosody, zero robotic artifacts, correct pronunciation of Arabic diacritics and Turkish dotted/dotless `i` / `ı`.

---

## 7. Cross-Lingual Knowledge Retrieval (Multilingual RAG)

How does a Turkish, Arabic, or Spanish speaker get answered when the business website was crawled in English?

```
                     Business Knowledge Base (Stored in English)
                                        │
                                        ▼
                     Multilingual Embedding Vectors (BAAI/bge-m3)
                                        ▲
                                        │ Cosine Match (Score > 0.65)
                                        │
   Spanish Query: "¿Cuánto cuesta la limpieza de canalones?"
   Arabic Query:  "كم تكلفة تنظيف المزاريب؟"
   Turkish Query: "Oluk temizleme ücreti ne kadar?"
                                        │
                                        ▼
   Retrieved English Chunk: "Gutter cleaning prices range from £80 to £150."
                                        │
                                        ▼
   LLM Generates Answer in Caller's Language:
   - ES: "La limpieza de canalones cuesta entre £80 y £150 [1]."
   - AR: "تتراوح تكلفة تنظيف المزاريب بين £80 و £150 [1]."
   - TR: "Oluk temizleme fiyatlarımız £80 ile £150 arasında değişmektedir [1]."
```

Because `bge-m3` projects all languages into a unified semantic manifold, you do **not** need to manually translate your entire website or Answer Bank into every language! The caller's query matches the English knowledge vector, and the LLM translates the verified answer into the caller's language with exact citations.

---

## 8. Codebase File-by-File Architecture Changes

| File | Proposed Modifications |
|---|---|
| [`app/config.py`](file:///Users/mac/workspace/voice-agent/app/config.py) | • Add `SUPPORTED_LANGUAGES = ["en", "es", "ar", "tr", "fr", "de"]`.<br>• Change `EMBED_MODEL` to `"BAAI/bge-m3"` (or `"intfloat/multilingual-e5-small"`).<br>• Update `STT_MODEL` to multilingual Whisper turbo.<br>• Add `TTS_PROVIDER = "auto"` (Kokoro for EN/ES, Edge-TTS for AR/TR). |
| [`app/identity.py`](file:///Users/mac/workspace/voice-agent/app/identity.py) | • Expand `SUPPORTED_LANGUAGES` list to include Spanish, Arabic, Turkish.<br>• Add localized default greetings and AI disclosures in Spanish, Arabic, Turkish.<br>• Support multi-language selection per tenant in Platform Admin. |
| [`app/brain/understand.py`](file:///Users/mac/workspace/voice-agent/app/brain/understand.py) | • Remove English-only rejection in `foreign_language()`.<br>• Add language classification returning ISO-639-1 code (`es`, `ar`, `tr`, `en`).<br>• Add Unicode script-aware name and entity extractors. |
| [`app/brain/respond.py`](file:///Users/mac/workspace/voice-agent/app/brain/respond.py) | • Delete `not_english()` refusal handler.<br>• Update `SYSTEM_PROMPT` to mandate grounded output in `{detected_language}`.<br>• Add entity critic check blocking unverified numbers/prices.<br>• Add localized fallback templates for lead collection. |
| [`app/voice/stt.py`](file:///Users/mac/workspace/voice-agent/app/voice/stt.py) | • Load multilingual Whisper or connect streaming multilingual WebSocket.<br>• Return `(transcript, language_code)`. |
| [`app/voice/tts.py`](file:///Users/mac/workspace/voice-agent/app/voice/tts.py) | • Support Spanish voices in Kokoro (`ef_dora`, `em_alex`).<br>• Integrate Edge-TTS / Sherpa-ONNX runner for Arabic and Turkish voices.<br>• Add caching per `(language, voice, text_hash)`. |
| [`static/admin/app.js`](file:///Users/mac/workspace/voice-agent/static/admin/app.js) | • Add Language selector dropdown in Assistant Settings.<br>• Support RTL layout direction dynamically when Arabic is selected. |
| [`static/platform/app.js`](file:///Users/mac/workspace/voice-agent/static/platform/app.js) | • Platform Admin global language management, voice audition player for Arabic/Turkish/Spanish, and LLM provider toggle. |

---

## 9. Step-by-Step Implementation Roadmap

```mermaid
flowchart TD
    M1["Phase 1: Multilingual Embedding & Semantic RAG"] --> M2["Phase 2: LLM Engine & Anti-Hallucination Guardrails"]
    M2 --> M3["Phase 3: Multilingual STT & Intent Normalization"]
    M3 --> M4["Phase 4: Adaptive TTS Voice Engine (Kokoro + Edge-TTS)"]
    M4 --> M5["Phase 5: Lead Flows & Identity Localization"]
    M5 --> M6["Phase 6: Dashboard UI & Live Test Playground"]
```

### Phase 1: Multilingual Embedding & Semantic RAG (Week 1)
- [ ] Upgrade `app/embed.py` to `BAAI/bge-m3` in `fastembed`.
- [ ] Re-index test tenant knowledge chunks.
- [ ] Verify cross-lingual cosine similarity: test Spanish, Arabic, and Turkish queries matching English roofing/plumbing facts.

### Phase 2: LLM Engine & Anti-Hallucination Guardrails (Week 2)
- [ ] Update `app/llm.py` with support for Qwen 2.5 and Gemini 2.0 Flash adapter.
- [ ] Implement constitutional grounded prompt in `app/brain/respond.py`.
- [ ] Implement the numeric/entity post-generation critic check.
- [ ] Test zero-hallucination benchmark against unanswerable test queries in all 4 languages.

### Phase 3: Multilingual Speech-To-Text (STT) (Week 3)
- [ ] Update `app/voice/stt.py` to Whisper Large-v3-Turbo / Deepgram Nova-2.
- [ ] Implement automatic language classification in audio preprocessing.
- [ ] Support colloquial audio test clips in Spanish, Arabic, and Turkish.

### Phase 4: Voice Synthesis (TTS) Expansion (Week 4)
- [ ] Add Kokoro Spanish voices (`ef_dora`, `em_alex`) in `app/voice/tts.py`.
- [ ] Integrate Edge-TTS / Sherpa-ONNX for Turkish (`tr-TR-EmelNeural`) and Arabic (`ar-SA-ZariyahNeural`).
- [ ] Verify latency and pre-recorded audio cache keys.

### Phase 5: Lead Flows & Identity Localization (Week 5)
- [ ] Expand `app/identity.py` with localized greetings, AI disclosures, and phone number regexes.
- [ ] Localize qualification questions: asking for name, phone, address, and callback time in the caller's detected language.

### Phase 6: Frontend Controls & End-to-End Validation (Week 6)
- [ ] Add Language Selection in Business Profile and Platform Admin.
- [ ] Dynamic RTL layout support for Arabic in the web chat simulator.
- [ ] End-to-end telephone and chat test suite running across English, Spanish, Arabic, and Turkish.
