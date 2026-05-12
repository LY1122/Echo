# Echo — 45-Second Demo Video Script

**Target length:** 45 seconds (≤ 50s hard cap, ≥ 30s lower bound).
**Format:** screen recording with voiceover. Mobile-width browser
(`iPhone 14 Pro` viewport in DevTools) so the mobile-first UI looks right.
**Language:** English voiceover. UI starts in EN, briefly toggles to 中文.

> **Word budget:** native English at a relaxed pace ≈ 2.3 words/sec.
> 45s → ~100 words. Script below is 98 words.

---

## Pre-flight checklist (do once before recording)

1. `cd backend && source .venv/bin/activate && uvicorn echo.api.main:app --host 0.0.0.0 --port 8000` (leave running)
2. `cd frontend && npm run dev` (leave running)
3. Chrome → `http://localhost:3000` → DevTools → Toggle device toolbar → **iPhone 14 Pro**
4. Locale = **English**; on **Home** tab.
5. Open OBS / QuickTime / Loom; record the device-emulated browser window only (not full desktop).
6. Hide cursor when not interacting (OBS: "Hide cursor" plugin; or use a clean recording app).

---

## Scene-by-scene shot list

| # | Time | Duration | On-screen action | Voiceover (verbatim) |
|---|---|---|---|---|
| 1 | 0:00 – 0:05 | 5s | Open **Home tab** in EN. Hero photo of Maggie visible; profile card scrolls into frame. | *"This is Echo — an agentic memory companion for Maggie, a corgi who passed in March."* |
| 2 | 0:05 – 0:09 | 4s | Tap the **EN/中 toggle** in the header. Same page re-renders in Chinese. | *"English and Chinese from day one — same memory, two languages, more on the way."* |
| 3 | 0:09 – 0:13 | 4s | Toggle **back to EN**. Tap the **Ask** tab. Tap the chip **"Did Maggie like fruit?"** | *"Now let's ask the agent what she liked to eat."* |
| 4 | 0:13 – 0:22 | 9s | Watch the response render. Top-2 results: **strawberry** and **watermelon**, with photos. | *"The diary text never mentions strawberry or watermelon — but the vision agent saw them, and the multilingual embedding bridged the English query into the Chinese description. That's the multimodal moment."* |
| 5 | 0:22 – 0:32 | 10s | Tap the **Today** tab. Tap **"Generate today's memory"**. The narrative renders; provenance chips appear beneath. | *"Today's memory is a Plan-and-Execute Generation Agent — it plans an angle, retrieves grounded chunks, then writes a card. Every entity here is verified against the Context Graph."* |
| 6 | 0:32 – 0:42 | 10s | Tap the **Companion** tab. The scene loads (bedroom or lawn depending on the time). **Double-tap** the avatar — hearts float up, screen pulses softly. | *"And the Companion tab — a time-aware scene where the owner can simply visit. Double-tap to send a heart."* |
| 7 | 0:42 – 0:45 | 3s | End card: logo + URL. | *"Echo — let memory return softly."* |

---

## Voiceover script (paste-able, ~98 words / 45s)

> "This is Echo — an agentic memory companion for Maggie, a corgi who passed in March. English and Chinese from day one — same memory, two languages, more on the way. Now let's ask the agent what she liked to eat. The diary text never mentions strawberry or watermelon — but the vision agent saw them, and Gemini's multilingual embedding bridged the English query into the Chinese description. That's the multimodal moment. Today's memory is a Plan-and-Execute Generation Agent — it plans an angle, retrieves grounded chunks, then writes a card. Every entity here is verified against the Context Graph. And the Companion tab — a time-aware scene where the owner can simply visit. Double-tap to send a heart. Echo — let memory return softly."

---

## Recording tips

- **Pacing**: record voiceover separately *first*, then drive the screen to
  match. Editing voice-over-cuts to the script is easier than re-recording
  live narration.
- **Cut tightly**: trim "page-loading" frames — keep only the moments where
  something visible *happens*.
- **Caption the wow moment**: in post, overlay text at 0:14 — *"Diary text:
  'I sliced a piece...'"* — and at 0:19 — *"Vision saw: 西瓜 / watermelon"*.
  This makes the multimodal point land without needing the voiceover to do
  all the work.
- **Avoid pointer hunting**: pre-position the cursor near the next tap
  target before starting each scene.
- **Audio level**: keep voiceover at –12 dB to –6 dB peak; no background
  music (the prof said: *"clearly explain what is behind the demo"* —
  music distracts).

---

## What to say IF the prof asks a question after the demo

Have these one-liners ready (they all map back to slides 4–8):

| Question | One-liner answer |
|---|---|
| "Is this a chain or actually multi-agent?" | "Multi-agent. Five agents under a LangGraph state machine. They communicate through a shared `EchoState`, not direct calls — so each agent stays single-purpose." |
| "How do you prevent hallucinations?" | "Every Generation call gets a grounding whitelist from the Context Graph. The agent is prompted to use only those entities, and we scan the output post-hoc." |
| "Why not OpenAI embeddings?" | "We use multilingual Gemini embeddings — 3072 dimensions — so an English query can retrieve a Chinese vision description. That's how the strawberry demo works." |
| "How would you ship this in production?" | "Section 11 of the report — seven additive layers. First swap is Chroma → Postgres + pgvector, and NetworkX → Neo4j. Every infra dep is already behind an interface, so the agent code is unchanged." |
| "How do you evaluate it?" | "LLM-as-judge plus Precision@3 against a 5-case ground-truth set. The harness is in `backend/echo/evals/grounding_eval.py`; outputs land as dated JSON snapshots." |
| "What about context poisoning?" | "The Retrieval Agent asks Claude to flag chunks that contradict the profile, and de-weights them by 0.3× rather than dropping — with the reason logged. So nothing silently disappears from the user's history." |
