# Demo Script (recorded video, ~5 min)

## Pre-record checklist

- [ ] `.env` filled with Anthropic / Google / OpenAI keys
- [ ] `python -m scripts.bootstrap_seed` succeeded → 15 diaries ingested
- [ ] `uvicorn echo.api.main:app --port 8000` running
- [ ] `npm run dev` running on `http://localhost:3000`
- [ ] Two browser tabs ready: webapp + a tab pointed at `http://localhost:8000/api/graph/html`
- [ ] Terminal visible alongside the webapp (for the structlog output during ingest)

## Scene 1 — Home (30s)

1. Open `http://localhost:3000` on a phone-sized viewport.
2. Read the profile card: name / personality / favorite places / marks.
3. Voice-over:
   > "This is Pawever — a memorial companion for grieving pet owners. The home
   > screen shows everything Echo currently knows about Maggie. The architecture
   > behind this is a 5-agent system orchestrated by LangGraph."

## Scene 2 — Diary tab → Memory Agent (60s)

1. Tap *Diary* → *新一条*.
2. Type: "今天 Maggie 在阳台上趴着看了很久楼下的鸽子。她没叫，只是看。"
   Set date = today.
3. Submit. Switch to terminal — point out the structlog lines:
   - `chunked n=1`
   - `extracted_entities places=1 activities=1 emotions=...`
   - `chroma_upserted count=1`
   - `graph_persisted nodes=... edges=...`
4. Voice-over:
   > "The Memory Agent runs a sequential tool-use pipeline: vision describe,
   > compose, chunk, embed, upsert into ChromaDB, extract entities, and write
   > nodes + edges into the per-tenant Context Graph."

## Scene 3 — Ask tab → Retrieval Agent (90s) — the centerpiece

1. Tap *Ask* → tap the suggestion *"Maggie 最喜欢什么？"*.
2. Walk through the four sections that appear:
   - **Sub-queries** (the LLM rewrote the question into 1–3 retrieval-friendly
     forms)
   - **向量召回 top-10** — point out the cosine scores
   - **重排后 top-3** — point out that the order *changes* after the rerank,
     and the rerank reasons are visible.
3. Voice-over:
   > "The Retrieval Agent uses a ReAct pattern: rewrite, vector search,
   > LLM-as-reranker, and a context-poisoning sanity check. The candidate at
   > rank 7 in the vector search just got promoted to rank 1 because it
   > directly answers 'most-loved'. That's the rerank earning its keep."

## Scene 4 — Today tab → Generation Agent (90s)

1. Tap *Today* → tap *"生成今天的回忆"*.
2. Wait for the narrative to render.
3. Read the narrative aloud.
4. Expand the *Behind the scenes* card; point out:
   - The plan angle (e.g. `favorite_place`)
   - The retrieval query the planner chose
   - The `referenced_diary_ids` (provenance)
   - The grounding chips (whitelist entities found in the narrative)
5. Voice-over:
   > "Plan-and-Execute. The Generation Agent first planned what *kind* of
   > memory to surface today (given the date, days_since_loss, and weather),
   > then retrieved, then composed using a grounding whitelist drawn from the
   > Context Graph. Every place and person in this narrative is one Echo can
   > prove is real for this pet."

## Scene 5 — Graph (45s)

1. Switch to the second browser tab (`/api/graph/html`).
2. Show the full graph: Pet at the center, Place / Activity / Person /
   DiaryEntry nodes radiating out, all colored differently.
3. Click on `Foster City Park` → highlight all incoming `MENTIONS_PLACE`
   edges.
4. Voice-over:
   > "This is why retrieval doesn't hallucinate. The Context Graph is the
   > ground-truth set of every place, activity, and person Maggie was ever
   > connected to. The Generation Agent treats this as a whitelist."

## Closing (15s)

> "The full Level 1 architecture report, the Industrial roadmap, and a
> 5-case grounding eval are in the repo at /docs and /backend/echo/evals.
> The system is structured so that swapping ChromaDB for pgvector or
> NetworkX for Neo4j is a single adapter swap — every storage layer sits
> behind an interface in echo/core/interfaces.py. That's the path from
> this 1-day demo to production."

---

## Backup if anything fails live

- If a model call hangs → switch `ECHO_LLM_PROVIDER=google` in `.env`,
  restart uvicorn.
- If the frontend fails to fetch → check that `NEXT_PUBLIC_BACKEND_URL` is
  set in `frontend/.env.local`.
- If everything goes sideways → cut to the pre-recorded video clip of each
  scene (record one per scene during prep).
