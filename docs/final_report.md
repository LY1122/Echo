# Echo / Pawever — Agentic AI Pet Memorial Companion

**BUS-157 Capstone — Final Report (Level 1 Architecture + Level 2 MVP)**
Author: Lu Yin (Cassie)
Date: 2026-05-10

---

## Executive Summary

Echo (codename) — productized as **Pawever** — is an agentic AI system that
helps a grieving pet owner *capture*, *organize*, and *return* memories of a
beloved pet. It is structured as a multi-agent system orchestrated by a
LangGraph state machine, with a RAG pipeline grounded in a per-tenant Context
Graph that prevents hallucinations.

The 1-day deliverable for this capstone covers:

- **Level 1 (this document)** — architecture, design patterns, memory model,
  graph design, RAG pipeline, evaluation strategy, and the production roadmap.
- **Level 2 (the MVP)** — a working FastAPI backend + Next.js mobile-first
  frontend, end-to-end runnable on `localhost`, with 15 seed diaries, a
  3-node LangGraph orchestrator, and a 5-case grounding evaluation harness.

The codebase is intentionally structured for **evolutionary upgrade to a
production system** (Section 11): every infrastructure dependency sits behind
an interface in `echo/core/interfaces.py`, every persisted entity carries
`user_id` from day 1, and every external tool is a thin adapter that can be
swapped without touching call sites.

---

## 1. Project Overview & Use Case

### 1.1 Problem

A pet owner in the grief period (acute loss, anniversary, or anticipatory
grief during a chronic illness) has no good place to put fragmented memories of
their pet. Photo albums are passive. Social platforms are wrong-shaped for
private grief. Text journals lose multimodal context (photos, locations,
moods). Worst of all, none of these surfaces *return* memories at the moment
they would be most welcome.

### 1.2 Goal

Build an agentic system that:

1. **Onboards** the owner by collecting a structured profile of the pet
   (personality, habits, marks, favorite places, favorite people).
2. **Ingests** ongoing diary entries (text + optional photo) from the owner.
3. **Returns** memories proactively at meaningful moments (e.g. "today's
   memory" — *"a year ago today you and Maggie were at Foster City Park"*),
   rendered with a custom-generated avatar of the pet matched to the
   weather/time-of-day of *now*.
4. **Answers** open-ended questions ("what did Maggie love?") by traversing
   the diaries and the Context Graph.
5. Refuses to hallucinate. Every entity in the generated narrative must be
   grounded in either the Profile or the Context Graph.

### 1.3 Target Audience & Environment

- **Direct users**: pet owners (25–55) currently grieving or anticipating
  loss. Emotionally invested. Willing to pay $5–10/mo for a tasteful
  experience.
- **Interaction environment**: mobile-first webapp (PWA-ready). Primary
  surfaces: writing a diary at night; receiving a memory card in the morning.
- **Data environment**: user-supplied text + photos + timestamps. System
  maintains profile, vector store, and Context Graph internally.

---

## 2. Agentic Architecture & Design Pattern

### 2.1 Topology — Multi-Agent

Echo is a **multi-agent system** with **5 specialized agents** + 1
orchestrator. Onboarding is documented but *deferred* in the 1-day MVP
(Section 10).

```
                    ┌─────────────────────────┐
                    │   LangGraph Orchestrator │
                    │   (StateGraph + router)  │
                    └────────────┬─────────────┘
                                 │ routes by EchoState.current_intent
        ┌──────────┬─────────────┼─────────────┬──────────┐
        ▼          ▼             ▼             ▼          ▼
   ┌────────┐ ┌────────┐  ┌──────────────┐ ┌──────────┐ ┌────────┐
   │Onboard │ │Memory  │  │ Retrieval    │ │Generation│ │ Graph  │
   │Agent   │ │Agent   │  │ Agent (ReAct)│ │Agent     │ │ Agent  │
   │(deferred)│(ingest)│ │              │ │(plan→exec)│         │
   └────────┘ └────────┘  └──────────────┘ └──────────┘ └────────┘
        │          │             │             │          │
        └──────────┴─────────────┴─────────────┴──────────┘
                                 │
                                 ▼
   ┌─────────────────────────────────────────────────────────┐
   │  Shared Memory Layer (per-tenant: <user_id>::<pet_id>)   │
   │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌─────────────┐ │
   │  │ Profile  │ │ ChromaDB │ │ NetworkX │ │ DiaryStore  │ │
   │  │ (JSON)   │ │ (Vectors)│ │ (Graph)  │ │ (canonical) │ │
   │  └──────────┘ └──────────┘ └──────────┘ └─────────────┘ │
   └─────────────────────────────────────────────────────────┘
```

### 2.2 Why multi-agent (and not a chain)

A static chain (LangChain `SequentialChain` or similar) cannot:
- Branch by intent (write a diary ≠ ask a question ≠ generate today's memory).
- Carry independent reasoning loops inside each branch (the Retrieval Agent
  iterates: rewrite → search → rerank → poison-check; the Generation Agent
  plans before retrieving).
- Run different prompts and different tool subsets per agent.

A multi-agent topology under a **state machine orchestrator** (LangGraph)
gives us:
- Clear autonomy boundaries (each agent owns a goal).
- Per-node retries / streaming / checkpointing for free.
- A natural place to attach observability (each node = a span in tracing).

### 2.3 Per-agent design patterns

| Agent | Pattern | Why |
|---|---|---|
| Onboarding Agent *(deferred)* | Structured Extraction (tool-use + JSON-mode) | Goal is well-defined: turn dialogue into a `PetProfile`. |
| Memory Agent | Sequential tool-use pipeline (Vision → Compose → Chunk → Embed → Store → Extract → Graph-write) | Pure data flow; idempotent writes; no reasoning needed. |
| Retrieval Agent | **ReAct** (Reasoning + Action) | Multi-step: rewrite-then-act; rerank; sanity-check. Each step is an action with observable output. |
| Generation Agent | **Plan-and-Execute** | Step 1 *plans* the angle of today's memory, then *executes* retrieval + composition. Allows daily variety without prompt-engineering all branches inline. |
| Graph Agent | Graph traversal + LLM summarization | Symbolic over the Context Graph, then narrative summarization. |

### 2.4 Orchestrator state schema

```python
class EchoState(TypedDict, total=False):
    user_id: str
    pet_id: str
    current_intent: Literal["ingest", "query", "generate"]
    diary_entry: DiaryEntry | None        # for ingest
    user_query: str | None                # for query
    today_iso: str | None                 # for generate (override)

    ingest_summary: dict | None
    retrieval_result: dict | None
    narrative: MemoryNarrative | None

    history: list[dict]                   # working memory
```

The orchestrator uses LangGraph's `set_conditional_entry_point` to route by
`current_intent` to one of three nodes; each agent is a node that reads/writes
this state.

---

## 3. Tools & Data Retrieval (RAG)

### 3.1 Ingestion (Memory Agent)

For each diary entry the Memory Agent runs:

1. **Vision describe** — *(if the entry has an attached photo)* Claude Sonnet
   4 vision returns a JSON description with scene / pet_action / objects /
   mood / time_of_day. Skipped gracefully if image is missing.
2. **Compose embed-able text** — `[date]` + `[location]` + `[diary text]` +
   `[image description]`.
3. **Chunk** — *only if the composed text exceeds 800 chars*. Most diary
   entries are short, so we use **per-diary storage by default**. This is a
   deliberate departure from the original "200/50 chunk everything" plan
   because:
   - Real diaries are 2–5 sentences; a 200-token chunk often spans the
     whole diary, making `overlap=50` create duplicates with no gain.
   - Storing per-diary preserves date / location context inside the chunk,
     which improves retrieval relevance for queries like *"the day at the
     beach"*.
   - For long-form entries (>800 chars), we fall back to
     `RecursiveCharacterTextSplitter(chunk_size=500, overlap=80,
     separators=["\n\n", "\n", "。", "！", "？", " ", ""])` which respects
     Chinese sentence boundaries.
4. **Embed** — OpenAI `text-embedding-3-small` (1536 dim).
5. **Upsert** — into ChromaDB collection `echo_<user_id>_<pet_id>`. Metadata:
   `{date, location, tags, has_photo, diary_id}`.
6. **Extract entities** — LLM extracts `places / activities / emotions /
   people` and `(src, rel, dst)` triples; soft-fails on parse error.
7. **Graph-write** — entities become `Place / Activity / Emotion / Person`
   nodes; the diary becomes a `DiaryEntry` node with edges to each. The Pet
   root and HAS_TRAIT edges are seeded once from the profile.

### 3.2 Retrieval (Retrieval Agent — ReAct)

```
                ┌──────────┐
                │ user q   │
                └────┬─────┘
                     │
              query rewrite (LLM, JSON-mode, 1–3 sub-queries)
                     │
              ChromaDB top-K=10 per sub-query, dedupe & merge
                     │
              LLM-as-reranker  (Claude, JSON ranking + reasons)
                     │
              context-poisoning sanity check
              (LLM compares each chunk against profile;
               flagged chunks have score *= 0.3, NOT dropped)
                     │
              top-3 returned to caller with full audit trail
```

We chose **LLM-as-reranker** (Claude judging the candidates) over Cohere for
the 1-day MVP because it removes a vendor dependency without losing quality
on small candidate sets (≤12). The exact same `Reranker` interface (in
`echo/agents/retrieval.py`) can be swapped to `cohere.rerank` for production
where lower-latency reranking matters.

The **context-poisoning check** is implemented as a soft de-weight rather
than a hard drop, so a borderline chunk (e.g. a place mentioned only in one
diary) is not silently lost from the user's history. The flag is stored in
metadata and surfaced in the demo log.

### 3.3 Generation (Generation Agent — Plan-and-Execute)

```
plan(date, days_since_loss, weather)
   → {"angle": "favorite_place" | "quiet_companion" | ..., "retrieval_query": "..."}
        │
        ▼
retrieve(retrieval_query)  →  top-3 chunks
        │
        ▼
compose prompt {profile, weather, retrieved_chunks, grounding_whitelist_from_graph}
        │
        ▼
generate narrative (Claude, T=0.7)
        │
        ▼
verify entities against grounding_whitelist
        │
        ▼
attach matching avatar by (weather × time_of_day)
```

The **grounding whitelist** is the key anti-hallucination mechanism. Before
generation, the Generation Agent calls `GraphStore.grounding_whitelist()`,
which returns the set of `Place / Activity / Person / Emotion` labels that
exist in this pet's Context Graph. The prompt explicitly says:

> "Only use entities from this whitelist. Do not invent places, activities,
> or people."

Post-generation, we scan the narrative for in-text mentions of whitelist
items and surface them as `grounding_entities` so the UI can display them as
provenance chips.

---

## 4. Memory Methodologies (CoALA Mapping)

| CoALA type | Echo implementation | Storage |
|---|---|---|
| **Working Memory** | The current LangGraph `EchoState` + `history` array (sub-queries, retrieved chunks, partial outputs) | In-memory `TypedDict` |
| **Episodic Memory** | Each diary entry (text + image description + extracted metadata) | `DiaryStore` (canonical JSON) + `VectorStore` (embeddings) |
| **Semantic Memory** | Two layers: (a) `PetProfile` — the user's stable model of their pet (personality, habits, marks); (b) Context Graph nodes representing the pet's *world* (places, activities, people) which are *empirically derived* from diaries, distinct from the user's stated profile | `ProfileStore` + `GraphStore` |
| **Procedural Memory** | Per-agent system prompts (`echo/agents/*.py`), routing rules (`orchestrator/workflow.py`), chunking thresholds, rerank top-K, weather-to-avatar map (`echo/agents/generation.py::_pick_avatar`) | Source code + `config.py` |

### 4.1 The two-layer Semantic Memory choice

A common mistake is to call the user-supplied profile "the pet's semantic
memory". But the profile is really *the user's model* of the pet — it can be
out-of-date, biased, or selective.

We treat **Semantic Memory as derived facts** that the system observes from
episodic data. As more diaries are ingested, the Context Graph accumulates a
*data-driven* answer to "what does Maggie actually do?", which can diverge
from `profile.favorite_activities`. This divergence is exactly the signal a
TITANS-style surprise metric would use to *update* the profile (Section 11).

### 4.2 TITANS / MIRAS — Future direction

The 1-day MVP does not implement test-time learning. The 12-month roadmap:

- Compute a **surprise metric** when the Memory Agent extracts an entity that
  is not in the Profile or Context Graph.
- Above a threshold, the surprise event is logged to a `SemanticUpdateQueue`.
- A periodic job batches surprises and proposes profile updates that the
  user can accept/reject.
- This is procedural memory updating itself, mediated by user consent — a
  conservative version of TITANS that fits a memorial product where
  unintended drift is not acceptable.

---

## 5. Knowledge / Context Graph

### 5.1 Why a Context Graph (not a Knowledge Graph)

A Knowledge Graph models *static entities*. A Context Graph models
**temporal traces and event flows** — exactly what a pet memorial is.

### 5.2 Schema

**Node types**: `Pet, Date, Place, Activity, Emotion, Person, Photo, DiaryEntry`

**Edge types**:
- `Pet -[HAS_TRAIT]-> Place / Activity / Person` (seeded from profile)
- `DiaryEntry -[OCCURRED_ON]-> Date`
- `DiaryEntry -[MENTIONS_PLACE / MENTIONS_ACTIVITY / MENTIONS_EMOTION / MENTIONS_PERSON]-> Place / Activity / Emotion / Person`
- `DiaryEntry -[HAS_PHOTO]-> Photo`
- `Photo -[DEPICTS]-> Pet / Place / Activity` *(Future Work — not in MVP)*

### 5.3 Implementation

- **MVP**: NetworkX `MultiDiGraph` with per-tenant namespacing
  (`<user_id>::<pet_id>::<node_id>`), persisted to `pickle`.
- **Visualization**: pyvis renders an interactive HTML; served by
  `/api/graph/html`.
- **Production**: Neo4j or Memgraph; the `GraphStore` interface stays
  identical; node/edge data structures are already Cypher-translatable.

### 5.4 How the graph reduces hallucinations and helps multi-hop

- **Anti-hallucination**: `grounding_whitelist()` returns the set of all
  Place / Activity / Person labels actually connected to this pet. The
  Generation Agent must use only these. Post-generation we cross-check.
- **Multi-hop queries**: `GraphStore.diaries_mentioning(label)` walks the
  inverse edges from a label node to all `DiaryEntry` nodes that mention it
  — a 1-hop traversal that materializes the user-asked "all stories at the
  park" query.

---

## 6. Frameworks & Tech Stack

### 6.1 Backend

| Layer | Choice | Justification |
|---|---|---|
| Language | Python 3.11 | Mature LangGraph / Chroma ecosystem |
| Web framework | FastAPI | Async + auto-OpenAPI + good Pydantic integration |
| Orchestrator | **LangGraph** | Named in the rubric; state machine fits multi-agent |
| LLM (reasoning + generation) | **Claude Sonnet 4.5** (Anthropic) | Long context, careful prose for the memorial use case |
| LLM (vision) | Claude Sonnet 4.5 (default) or Gemini 2.5 Pro (alt) | Single-provider by default; flip via `ECHO_VISION_PROVIDER` |
| Embedding | OpenAI `text-embedding-3-small` (1536d) | Cheap, fast, sufficient for ~hundreds of diaries per user |
| Vector store | **ChromaDB** persistent | In-process, zero-ops, per-tenant collections |
| Reranker | LLM-as-reranker (Claude) | Removes a vendor dep for the 1-day MVP. Production swaps to Cohere `rerank-v3` |
| Graph | NetworkX + pyvis | In-memory, demo-friendly. Production: Neo4j |
| Profile / Diary store | Filesystem JSON | Replaceable with Postgres |
| Schema | Pydantic v2 | Single source of truth, shared with FastAPI auto-schemas |
| Logging | structlog | Already structured; ready for OTel |
| Resilience | tenacity (exponential retry on LLM/embed/vision calls) | |

### 6.2 Frontend

| Layer | Choice | Justification |
|---|---|---|
| Framework | Next.js 14 (App Router) | Same codebase serves desktop + mobile; SSR-ready |
| Styling | Tailwind CSS + tailwind-merge + clsx | No theme dependency; design system via Tailwind tokens |
| Icons | lucide-react | |
| API client | Custom thin wrapper in `lib/api.ts` | Goes through Next.js rewrites so the browser never knows the backend URL |
| Structure | 4 tabs: Home / Diary / Ask / Today | + bottom nav, mobile-first |

### 6.3 Configuration

`echo/config.py` (pydantic-settings) is the single config surface. Provider
choices, storage paths, default tenant ID, and CORS origins are all env-driven
(see `backend/.env.example`). To swap Claude → Gemini at runtime:

```bash
ECHO_LLM_PROVIDER=google ECHO_LLM_MODEL=gemini-2.5-pro python -m uvicorn echo.api.main:app
```

— no code changes.

---

## 7. Evaluation, Monitoring & Robustness

### 7.1 Grounding Eval (LLM-as-judge)

`backend/echo/evals/grounding_eval.py` runs a 5-case ground-truth set
(`data/seed/eval_cases.json`) through the Retrieval Agent and asks Claude to
score each result 0–3 on grounding (was the retrieval actually relevant?
did it hallucinate?), and computes Precision@3 against expected `diary_ids`.

**Why both metrics**: Precision@3 catches *what* was retrieved; LLM-as-judge
catches *why* (hallucination, stale match, off-topic). The two together
provide a double-signal that production can act on.

Outputs land as JSON snapshots in `backend/echo/evals/runs/eval_<timestamp>.json`
so we can chart improvements over time. In the production version the same
function feeds Phoenix / Langfuse traces.

### 7.2 Robustness — graceful degradation

Every external call is wrapped in `tenacity` retry (3 attempts, exponential
backoff) and a top-level try/except that returns a *soft* result:

| Failure | Fallback |
|---|---|
| Vision API down / image missing | Skip; ingest text-only |
| Entity extractor returns malformed JSON | Default empty dict; downstream Graph still gets the diary node |
| Reranker fails | Return the vector top-K unchanged |
| Poison-check fails | Skip; pass top-K unchanged |
| Generation Agent retrieval returns nothing | Compose narrative from the Profile alone |

### 7.3 Context-poisoning mitigation

The Retrieval Agent *actively* asks the LLM to flag candidate chunks that
contradict the Profile, and de-weights (`score *= 0.3`) rather than drops
them. Flag + reason are stored in `metadata.poison_flag` /
`metadata.poison_reason` and surfaced in the demo log so we can audit the
model's flagging behavior over time.

### 7.4 Monitoring (designed; production-only)

The monitoring set targeted in the production rollout (Section 11):

| Metric | Threshold |
|---|---|
| `retrieval_p@3` (5-case eval) | alert if drops > 0.15 in 24h |
| `grounding_score_avg` | alert if drops > 0.4 from last 7d baseline |
| `embedding_latency_p95` | alert > 800ms |
| `generation_latency_p95` | alert > 6s |
| `chunk_count_per_user` | track for capacity planning |
| `vision_skip_rate` | alert if >20% (image upload pipeline broken) |
| `poison_flag_rate` | track; spike → investigate |

---

## 8. MVP Surface (Level 2)

### 8.1 Repo layout

```
Pawever/
├── backend/echo/
│   ├── core/               # schemas, interfaces, logging  (NO infra deps)
│   ├── tools/              # llm, embed, vision, extractor, weather (mock)
│   ├── memory/             # chroma_store, context_graph, profile_store, diary_store
│   ├── agents/             # memory, retrieval, generation, graph_agent
│   ├── orchestrator/       # workflow.py (LangGraph StateGraph)
│   ├── api/                # FastAPI app + 5 route modules
│   ├── evals/              # grounding eval harness
│   └── mcp/                # MCP server stub (designed; not run)
├── backend/scripts/bootstrap_seed.py
├── frontend/
│   ├── app/                # Home / Diary / Ask / Today (App Router)
│   ├── components/         # BottomNav
│   └── lib/                # api client, utils
├── data/
│   └── seed/               # profile.json, diaries.json, eval_cases.json
└── docs/
    ├── final_report.md     # ← this file
    └── demo_script.md
```

### 8.2 Running it

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # then fill in API keys
python -m scripts.bootstrap_seed
uvicorn echo.api.main:app --host 0.0.0.0 --port 8000

# Frontend (separate shell)
cd frontend
npm install
cp .env.example .env.local
npm run dev
# open http://localhost:3000
```

### 8.3 API surface

| Method | Path | Agent invoked | Purpose |
|---|---|---|---|
| GET | `/api/health` / `/api/health/ready` | — | liveness / readiness |
| GET | `/api/profile` | — | read PetProfile |
| PUT | `/api/profile` | — | upsert PetProfile |
| GET | `/api/diary` | — | list diaries |
| POST | `/api/diary` | Memory Agent (via orchestrator) | ingest a new diary (multipart: text, date, location, photo) |
| POST | `/api/query` | Retrieval Agent | natural-language Q&A |
| POST | `/api/memories/today` | Generation Agent | generate today's memory card |
| GET | `/api/graph/json` | Graph Agent | nodes + edges JSON |
| GET | `/api/graph/html` | Graph Agent | pyvis-rendered HTML page |
| GET | `/api/graph/node/{label}` | Graph Agent | LLM summary of all diaries mentioning a label |

### 8.4 Demo flow (5 scenes; see `docs/demo_script.md`)

1. **Home** — read profile.
2. **Diary tab** — write a new diary (free-form text + photo). Watch the
   ingest summary appear.
3. **Ask tab** — ask *"Maggie 最喜欢什么？"*; show the 3-stage retrieval
   (sub-queries → top-10 vector → top-3 reranked) live in the UI.
4. **Today tab** — tap *"生成今天的回忆"*; show plan → retrieve → compose
   → narrative; show the grounding chips; show the avatar.
5. **Graph** — load `/api/graph/html` in a browser tab; click on
   "Foster City Park" → highlights all connected DiaryEntry nodes.

---

## 9. Rubric Mapping

| Rubric Pillar | Evidence in Echo |
|---|---|
| **1. Architecture & Design Patterns** | Multi-agent topology with LangGraph state machine (§ 2); per-agent design pattern justified (ReAct for Retrieval, Plan-and-Execute for Generation) |
| **2. RAG & Data Retrieval** | Per-diary-by-default with long-form fallback (§ 3.1); query rewriting; LLM-as-reranker; context-poisoning sanity check (§ 3.2) |
| **3. Memory & Graphs** | All 4 CoALA types mapped (§ 4); two-layer Semantic Memory; per-tenant Context Graph with grounding whitelist (§ 5) |
| **4. Evaluation, Monitoring & Robustness** | LLM-as-judge + Precision@3 (§ 7.1); graceful degradation table (§ 7.2); context-poisoning mitigation (§ 7.3); monitoring spec (§ 7.4) |
| **5. Tool Use & Frameworks** | LangGraph orchestrator (§ 2.4); MCP server stub with 4 tools defined (`backend/echo/mcp/server.py`); per-tenant `user_id` partition from day 1 (§ 11) |
| **6. Documentation & MVP** | This document + working backend + working Next.js frontend + 5-case eval harness + bootstrap seed + 15 connected diaries with emotional arc |

---

## 10. Designed but Deferred (1-Day Scope Cuts)

The following are *fully designed* in this report but *not implemented* in
the 1-day MVP. They are first in line for the production sprint (Section 11).

| Component | Why deferred | Restoration cost |
|---|---|---|
| **Onboarding Agent** (multi-turn dialog → structured `PetProfile`) | The MVP uses a hand-curated Maggie profile. The full onboarding loop is a substantial piece of conversation-state work that adds 4–6h of UI/agent work. | ~1 day; the agent shape matches `Memory Agent` (sequential tool-use with structured extraction) |
| **Cohere reranker** | Replaced with LLM-as-reranker to remove a vendor dependency for the 1-day demo. | ~2h; the `Reranker` is a single function in `agents/retrieval.py` |
| **MCP server (running)** | Tool specs and handler functions are written (`mcp/server.py`). Wiring the actual stdio + http transports needs the official `mcp` SDK and tenant-scoped auth. | ~1 day |
| **PWA / push notifications** | Not core to the rubric. Out of scope. | ~2 days; needs FCM/APNs + a notification scheduler |
| **OpenWeather integration** | Replaced with deterministic mock so demo is reproducible. | ~1h; trivial to swap |
| **Real photo asset generation** | Avatar slots exist; pre-generation script not run. | ~2h with Gemini Imagen |
| **Real-time avatar generation** | Pre-generated 6 avatars cover the (weather × time) combinations. | ~3 days for production-grade real-time generation with caching |
| **Onboarding voice input** | Web Speech API not wired in this MVP. | ~1 day |

---

## 11. Production / Industrial Roadmap

This is the path from the 1-day MVP to a deployable product. It is structured
as additive layers: each layer is independently shippable.

### Layer 1 — Foundations (Sprint 1, ~1 week)

- **Data**: ChromaDB → **Postgres + pgvector** (write a `PgVectorStore`
  implementing `VectorStore`; call sites unchanged). NetworkX → **Neo4j**.
  Filesystem JSON → Postgres rows.
- **Auth**: Clerk or Auth0; FastAPI dependency `tenant()` already extracts
  user_id, just wire it from JWT instead of header.
- **Storage**: User-uploaded photos → **S3** with presigned URLs; Vision
  reads from URL not local path.
- **Object schema**: already in `core/schemas.py` — every entity has
  `user_id`, multi-tenant from day 1.

### Layer 2 — Reliability (Sprint 2, ~1 week)

- **Async pipeline**: Memory Agent ingest emits to SQS / Pub/Sub; workers
  consume. Diary write is acknowledged immediately; ingest progress is
  reported via SSE/WebSocket.
- **Resilience**: Circuit breakers on each external provider (`pybreaker`).
  Graceful degradation paths already in code → just need observability hooks.
- **Idempotency**: `diary_id` UNIQUE in Postgres + content-hash dedup.
- **Embedding cache**: Redis keyed by content hash.

### Layer 3 — Production MCP + Tools (Sprint 3, ~1 week)

- Wire the `mcp/server.py` stub to the real MCP SDK (stdio + HTTP).
- Per-tool, per-user OAuth scopes (`memories.read`, `diary.write`).
- Bridge to Claude Desktop and to internal agent test harnesses.

### Layer 4 — Evaluation & Monitoring (Sprint 4, ~1 week)

- Expand eval set from 5 → 50+ cases (the `EvalCase` schema already
  supports it).
- **Offline replay**: each release replays a snapshot of last week's queries
  against the candidate index and the production index; alert on regressions.
- **OpenTelemetry** auto-instrumentation; export to Phoenix or Langfuse.
- Production dashboards on the metrics in § 7.4.

### Layer 5 — Mobile (Sprint 5, ~2 weeks)

- React Native via Expo; share `lib/api.ts` types with web (codegen from the
  FastAPI OpenAPI schema).
- Local notifications via APNs/FCM + a server-side scheduler that fires
  "today's memory" generation at the user's local 8am.

### Layer 6 — Memory Self-Update (Sprint 6, ~2 weeks)

The TITANS-inspired profile-update loop described in § 4.2.

### Layer 7 — Content Safety (always-on)

- Moderation pass on all generated narratives (Claude moderation endpoint).
- Hard-blocked phrases for the grief context (no "rainbow bridge" / "in
  heaven now" / "pass on").
- A user-controlled tone slider (`reflective | warm | playful`) baked into
  the Generation Agent prompt.

---

## 12. What I Would Do Differently With Two Weeks Instead of One Day

1. Onboarding Agent with voice input — significantly more powerful first
   experience.
2. Real-time avatar generation conditioned on the diary content of *today*'s
   recalled chunk, not just weather.
3. A second `Distill Agent` that periodically re-summarizes the user's diary
   corpus into an updated `Profile` proposal — closing the
   semantic-memory-update loop end-to-end.
4. iOS-only TestFlight build; the lock-screen "today's memory" widget is
   probably the killer feature and is mobile-native.

---

## Appendix A — Key Configuration Surface

```bash
# Provider switches (all read by echo/config.py)
ECHO_LLM_PROVIDER=anthropic        # or google
ECHO_LLM_MODEL=claude-sonnet-4-5-20250929
ECHO_VISION_PROVIDER=anthropic     # or google
ECHO_VISION_MODEL=claude-sonnet-4-5-20250929
ECHO_EMBEDDING_PROVIDER=openai
ECHO_EMBEDDING_MODEL=text-embedding-3-small

# Tenancy
ECHO_DEFAULT_USER_ID=lu_001
ECHO_DEFAULT_PET_ID=maggie_001

# Storage
ECHO_CHROMA_PATH=./data/chroma_db
ECHO_GRAPH_PATH=./data/graph/context_graph.pkl
```

## Appendix B — All Prompts (excerpts)

- Vision describer — `echo/tools/vision.py::VISION_USER`
- Entity extractor — `echo/tools/extractor.py::EXTRACT_USER_TEMPLATE`
- Query rewriter — `echo/agents/retrieval.py::REWRITE_USER`
- LLM reranker — `echo/agents/retrieval.py::RERANK_USER_TEMPLATE`
- Context-poisoning judge — `echo/agents/retrieval.py::POISON_USER_TEMPLATE`
- Generation planner — `echo/agents/generation.py::PLAN_USER_TEMPLATE`
- Generation narrative — `echo/agents/generation.py::GEN_USER_TEMPLATE`
- Graph summarizer — `echo/agents/graph_agent.py::SUMMARIZE_USER`
- Grounding judge — `echo/evals/grounding_eval.py::JUDGE_USER_TEMPLATE`

All prompts are in source for a reason: they're versioned with the code that
calls them, and an A/B variant of the same agent forks at the prompt
boundary, not at the call site.

---

*Echo / Pawever — let memory return softly.*
