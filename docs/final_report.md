# Echo — Agentic AI Pet Memorial Companion

BUS-157 Capstone — Cassie Yin
Final Report (Level 1 Architecture + Level 2 MVP)
Date: May 2026

---

## Executive Summary

Echo is an agentic AI system that helps a grieving pet owner capture,
organize, and return memories of a beloved pet. It is structured as a
multi-agent system orchestrated by a LangGraph state machine, with a
multimodal RAG pipeline grounded in a per-tenant Context Graph that
prevents hallucinations.

The capstone scope covers:

- **Level 1 (this document)** — architecture, design patterns, memory model
(CoALA), Context Graph design, RAG pipeline, evaluation strategy,
multilingual + multimodal design, and the production roadmap.
- **Level 2 (the MVP)** — a working FastAPI backend + Next.js 14 mobile-first
frontend, end-to-end runnable on `localhost`, seeded with 18 real diary
entries about a real pet (蛋蛋 / Maggie, a corgi who passed in March 2026),
a 3-node LangGraph orchestrator, a 5-case grounding evaluation harness,
multilingual UI (ENG + CHN today; framework supports any number of locales
— see § 8.5), and a Companion tab with time-aware scenes.

The codebase is intentionally structured for evolutionary upgrade to a
production system. Every infrastructure dependency sits behind an interface
in `echo/core/interfaces.py`; every persisted entity carries `user_id` from
day 1; every external tool is a thin adapter. This is not documentation
theater — during the build we actually swapped the embedding backend from a
local 384-dim English-only model to Google Gemini's 3072-dim multilingual
model without changing a single line of agent code (§ 6.4).

---

## 1. Project Overview & Use Case

### 1.1 Problem

A pet owner in the grief period (acute loss, anniversary, anticipatory grief
during a chronic illness) has no good place to put the fragmented memories of
their pet. Photo albums are passive. Social platforms are wrong-shaped for
private grief. Text journals lose multimodal context (photos, locations,
moods). Worst of all, none of these surfaces *return* memories at the moment
they would be most welcome.

### 1.2 Goal

Build an agentic system that:

1. **Onboards** the owner by collecting a structured profile of the pet
  (personality, habits, marks, favorite places, favorite people).
2. **Ingests** ongoing diary entries (text + optional photo) from the owner.
3. **Returns** memories proactively at meaningful moments
  (e.g. *"a year ago today, Maggie was at Lake Powell on a road trip"*),
   rendered with a custom avatar of the pet matched to the weather and
   time-of-day of *now*.
4. **Answers** open-ended questions ("what did Maggie love to eat?") by
  traversing the diaries (vector + reranking) and the Context Graph,
   **including signals the user never typed** — e.g. recovering "strawberry"
   and "watermelon" from a Vision-derived image description even though the
   diary text only says "I sliced a piece and dropped it in her bowl".
5. **Refuses to hallucinate.** Every entity in the generated narrative must
  be grounded in either the Profile or the Context Graph.
6. **Speaks the user's language.** Multilingual UI — **English (ENG) and
  Simplified Chinese (CHN) at launch**, with more locales planned. The
   same RAG backbone serves every locale; queries in one language can
   retrieve content embedded from the other thanks to Google's multilingual
   `gemini-embedding-001` (§ 6.4, § 8.5).

### 1.3 Target Audience & Environment

- **Direct users**: pet owners (25–55) currently grieving or anticipating
loss. Emotionally invested. Willing to pay $5–10/mo for a tasteful
experience.
- **Cross-cultural**: the MVP is built for US + China users from day 1.
UI defaults to English (ENG) with a 1-tap toggle to Simplified Chinese
(CHN); the framework is locale-agnostic and additional languages are on
the roadmap (§ 8.5).
- **Interaction environment**: mobile-first webapp (PWA-ready). Primary
surfaces: writing a diary at night; receiving a memory card in the
morning; opening the Companion tab to "visit" the pet.
- **Data environment**: user-supplied text + photos + timestamps. The system
maintains profile, vector store, and Context Graph internally.

---

## 2. Agentic Architecture & Design Pattern

### 2.1 Topology — Multi-Agent

Echo is a **multi-agent system** with **5 specialized agents** + 1
orchestrator. Onboarding is documented but *deferred* in the MVP.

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
   │(defer) │ │(ingest)│  │              │ │(plan→exec)│        │
   └────────┘ └───┬────┘  └──────┬───────┘ └─────┬────┘ └────┬───┘
                  │              │               │           │
                  └──────────────┴───────────────┴───────────┘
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

A multi-agent topology under a **state machine orchestrator** (LangGraph) gives:

- Clear autonomy boundaries (each agent owns a goal).
- Per-node retries / streaming / checkpointing for free.
- A natural place to attach observability (each node = a span in tracing).

### 2.3 Per-agent design patterns


| Agent                         | Pattern                                                                                         | Why                                                                                                                                                       |
| ----------------------------- | ----------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Onboarding Agent *(deferred)* | Structured Extraction (tool-use + JSON-mode)                                                    | Goal is well-defined: turn dialogue into a `PetProfile`.                                                                                                  |
| Memory Agent                  | Sequential tool-use pipeline (Vision → Compose → Chunk → Embed → Store → Extract → Graph-write) | Pure data flow; idempotent writes; no reasoning needed.                                                                                                   |
| Retrieval Agent               | **ReAct** (Reasoning + Action)                                                                  | Multi-step: rewrite-then-act; rerank; sanity-check. Each step is an action with observable output.                                                        |
| Generation Agent              | **Plan-and-Execute**                                                                            | Step 1 *plans* the angle of today's memory, then *executes* retrieval + composition. Allows daily variety without prompt-engineering all branches inline. |
| Graph Agent                   | Graph traversal + LLM summarization                                                             | Symbolic over the Context Graph, then narrative summarization.                                                                                            |


### 2.4 Orchestrator state schema & agent-to-agent interactions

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
`current_intent` to one of three nodes. **Agents are not peers calling each
other directly** — they communicate through the shared `EchoState` (a
deliberate design: each agent stays single-purpose; the state graph is the
contract). Two cross-agent interactions worth highlighting:

1. **Generation Agent → Retrieval Agent**: after planning, the Generation
  Agent invokes the Retrieval Agent as a function (`retrieve(...)`) inside
   its own node, using the planner's chosen `retrieval_query`. This is
   "agent-as-tool" inside one LangGraph node, distinct from inter-node
   transitions.
2. **Memory Agent → Graph Agent (write path)**: ingest writes to the
  `GraphStore` directly; the Graph Agent reads it back for queries. The
   write contract is one-way and idempotent, so no agent-to-agent dialog
   is needed.

---

## 3. Tools & Data Retrieval (RAG)

### 3.1 Ingestion (Memory Agent)

For each diary entry the Memory Agent runs:

1. **Vision describe** — *(if the entry has an attached photo)* Claude Sonnet
  4.5 vision returns a structured description with `scene / pet_action /  objects / mood / time_of_day`. Output is forced to **Chinese** because the
   diary corpus is bilingual and we need a single embedding-language to keep
   the index coherent (the multilingual embedding model — § 6.4 — bridges
   queries from EN/中). Skipped gracefully if the image is missing.
2. **MIME-detection of attached images** — the image's true media type is
  detected from **magic bytes** (PNG signature, JPEG SOI, etc.), not from
   the file extension. This avoided a real bug during ingest when a renamed
   PNG file (`.jpg` extension) was rejected by the Vision API for a media
   type mismatch.
3. **Compose embed-able text** — `[date]` + `[location]` + `[diary text]` +
  `[image description]`.
4. **Chunk** — *only if the composed text exceeds 800 chars*. Most diary
  entries are short, so we use **per-diary storage by default**. This is a
   deliberate departure from the typical "200/50 chunk everything":
  - Real diaries are 2–5 sentences; a 200-token chunk often spans the whole
  diary, making `overlap=50` create duplicates with no gain.
  - Storing per-diary preserves date / location context inside the chunk,
  which improves retrieval relevance for queries like *"the day at the
  beach"*.
  - For long-form entries (>800 chars) we fall back to
  `RecursiveCharacterTextSplitter(chunk_size=500, overlap=80, separators=["\n\n", "\n", "。", "！", "？", " ", ""])` which respects
  Chinese sentence boundaries.
5. **Embed** — currently Google `gemini-embedding-001` (3072 dim,
  multilingual). See § 6.4 for the evolution from local 384d → Gemini 3072d
   and why.
6. **Upsert** — into ChromaDB collection `echo_<user_id>_<pet_id>`. Metadata
  includes `{date, location, tags, has_photo, diary_id, user_id, pet_id}`;
   list fields are flattened to comma-joined strings (Chroma metadata only
   accepts scalars).
7. **Extract entities** — LLM extracts `places / activities / emotions /
  people`and`(src, rel, dst)` triples; soft-fails on parse error
   (downstream graph still gets the diary node).
8. **Graph-write** — entities become `Place / Activity / Emotion / Person`
  nodes; the diary becomes a `DiaryEntry` node with edges to each. The Pet
   root and `HAS_TRAIT` edges are seeded once from the profile.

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
the MVP because it removes a vendor dependency without losing quality on
small candidate sets (≤12). The exact same `Reranker` interface (in
`echo/agents/retrieval.py`) can be swapped to `cohere.rerank` for production
where lower-latency reranking matters.

The **context-poisoning check** is implemented as a soft de-weight rather
than a hard drop, so a borderline chunk (e.g. a place mentioned only in one
diary) is not silently lost from the user's history. The flag is stored in
metadata and surfaced in the demo log.

#### 3.2.1 Multimodal recall — empirical evidence

All 18 diaries are ingested into the same Chroma collection and ranked by
the same pipeline (vector → rerank → poison-check) — no filter, no
hand-picked subset. Two of the entries happen to be the **hardest cases for
text-only RAG** because their owner-written text is short and
food-agnostic:

- `diary_017` text in full: *"I prepared a small afternoon tea for her.
She sat very politely, her little nose already twitching three times.
The moment I put the plate down, she snatched it away in one bite."*
The photo shows her staring at a **strawberry** on a plate.
- `diary_018` text in full: *"A summer afternoon. I sliced a piece and
dropped it in her bowl. Maggie leaned in for a sniff, then plunged her
whole face into it. When she came up for air, a tiny black seed was
stuck to her chin."* The photo shows two corgis looking up at a slice of
**watermelon**.

Neither the word "strawberry" / "watermelon" / "fruit" / "snack" appears
in the owner-written text of either diary. We submit a natural-language
query to `/api/query` and observe what the Retrieval Agent's reranked
top-3 returns — there is no per-query filter telling it which entries are
"about food":


| Query (English, submitted as-is to `/api/query`) | Final top-2 result                                 |
| ------------------------------------------------ | -------------------------------------------------- |
| *"What were Maggie's favorite foods?"*           | `diary_018` (watermelon), `diary_017` (strawberry) |
| *"Did Maggie like fruit?"*                       | `diary_017` (strawberry), `diary_018` (watermelon) |
| *"What snacks did Maggie enjoy?"*                | `diary_017`, `diary_018`                           |


This works because the Vision step (§ 3.1 step 1) writes "草莓 /
strawberry" and "西瓜 / watermelon" into the embed-able text **at ingest
time**, and the multilingual embedding (§ 6.4) brings the English query
into the same vector space as the Chinese vision description. **This is
the moment the system "remembers" things the user never explicitly wrote
down** — the defining capability for the grief use case, because owners
rarely have the energy to caption every photo.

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
items and surface them as `grounding_entities` so the UI can display them
as provenance chips.

---

## 4. Memory Methodologies (CoALA Mapping)


| CoALA type            | Echo implementation                                                                                                                                                                                                                                                                         | Storage                                                        |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| **Working Memory**    | The current LangGraph `EchoState` + `history` array (sub-queries, retrieved chunks, partial outputs)                                                                                                                                                                                        | In-memory `TypedDict`                                          |
| **Episodic Memory**   | Each diary entry (text + image description + extracted metadata)                                                                                                                                                                                                                            | `DiaryStore` (canonical JSON) + `VectorStore` (embeddings)     |
| **Semantic Memory**   | Two layers: (a) `PetProfile` — the user's stable model of their pet (personality, habits, marks, **bilingual fields**); (b) Context Graph nodes representing the pet's *world* (places, activities, people), *empirically derived* from diaries and distinct from the user's stated profile | `ProfileStore` + `GraphStore`                                  |
| **Procedural Memory** | Per-agent system prompts (`echo/agents/*.py`), routing rules (`orchestrator/workflow.py`), chunking thresholds, rerank top-K, weather-to-avatar map, vision-language constraint, tag translation map                                                                                        | Source code + `config.py` + `frontend/lib/tag-translations.ts` |


### 4.1 The two-layer Semantic Memory choice

A common mistake is to call the user-supplied profile "the pet's semantic
memory". But the profile is really *the user's model* of the pet — it can be
out-of-date, biased, or selective.

We treat **Semantic Memory as derived facts** that the system observes from
episodic data. As more diaries are ingested, the Context Graph accumulates
a *data-driven* answer to "what does Maggie actually do?", which can diverge
from `profile.favorite_activities`. This divergence is exactly the signal a
TITANS-style surprise metric would use to *update* the profile (§ 4.2).

### 4.2 TITANS / MIRAS — Future direction

The MVP does not implement test-time learning. The 12-month roadmap:

- Compute a **surprise metric** when the Memory Agent extracts an entity
that is not in the Profile or Context Graph.
- Above a threshold, the surprise event is logged to a
`SemanticUpdateQueue`.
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
- `Photo -[DEPICTS]-> Pet / Place / Activity` *(future work — not in MVP)*

### 5.3 Implementation

- **MVP**: NetworkX `MultiDiGraph` with per-tenant namespacing
(`<user_id>::<pet_id>::<node_id>`), persisted to `pickle`.
- **Visualization**: pyvis renders an interactive HTML page served by
`/api/graph/html`.
- **Production**: Neo4j or Memgraph; the `GraphStore` interface stays
identical; node/edge data structures are already Cypher-translatable.

### 5.4 How the graph reduces hallucinations and helps multi-hop

- **Anti-hallucination**: `grounding_whitelist()` returns the set of all
Place / Activity / Person labels actually connected to this pet. The
Generation Agent must use only these. Post-generation we cross-check.
- **Multi-hop queries**: `GraphStore.diaries_mentioning(label)` walks the
inverse edges from a label node to all `DiaryEntry` nodes that mention
it — a 1-hop traversal that materializes the user-asked "all stories at
the park" query.

---

## 6. Frameworks & Tech Stack

### 6.1 Backend


| Layer                        | Choice                                                  | Justification                                                            |
| ---------------------------- | ------------------------------------------------------- | ------------------------------------------------------------------------ |
| Language                     | Python 3.11                                             | Mature LangGraph / Chroma ecosystem                                      |
| Web framework                | FastAPI                                                 | Async + auto-OpenAPI + good Pydantic integration                         |
| Orchestrator                 | **LangGraph**                                           | Named in the rubric; state machine fits multi-agent                      |
| LLM (reasoning + generation) | **Claude Sonnet 4.5** (Anthropic)                       | Long context, careful prose for the memorial use case                    |
| LLM (vision)                 | Claude Sonnet 4.5 (default), or Gemini 2.5 Pro (alt)    | Single-provider by default; flip via `ECHO_VISION_PROVIDER`              |
| Embedding                    | **Google `gemini-embedding-001`** (3072d, multilingual) | Cross-language retrieval (EN ↔ 中); see § 6.4                             |
| Vector store                 | **ChromaDB** persistent                                 | In-process, zero-ops, per-tenant collections                             |
| Reranker                     | LLM-as-reranker (Claude)                                | Removes a vendor dep for the MVP. Production swaps to Cohere `rerank-v3` |
| Graph                        | NetworkX + pyvis                                        | In-memory, demo-friendly. Production: Neo4j                              |
| Profile / Diary store        | Filesystem JSON                                         | Replaceable with Postgres                                                |
| Schema                       | Pydantic v2                                             | Single source of truth, shared with FastAPI auto-schemas                 |
| Logging                      | structlog                                               | Already structured; ready for OTel export                                |
| Resilience                   | tenacity (exponential retry on LLM/embed/vision calls)  |                                                                          |


### 6.2 Frontend


| Layer      | Choice                                                         | Justification                                                            |
| ---------- | -------------------------------------------------------------- | ------------------------------------------------------------------------ |
| Framework  | Next.js 14 (App Router)                                        | Same codebase serves desktop + mobile; SSR-ready                         |
| Styling    | Tailwind CSS + tailwind-merge + clsx                           | No theme dependency; design system via Tailwind tokens                   |
| Icons      | lucide-react                                                   |                                                                          |
| i18n       | Custom thin provider (`lib/i18n.tsx`)                          | EN default + 中文 toggle; no heavyweight dep                               |
| API client | Custom wrapper in `lib/api.ts`                                 | Goes through Next.js rewrites so the browser never knows the backend URL |
| Structure  | **6 tabs**: Home / Diary / Companion / Ask / Today / Community | + bottom nav, mobile-first                                               |


### 6.3 Configuration

`echo/config.py` (pydantic-settings) is the single config surface. Provider
choices, storage paths, default tenant ID, and CORS origins are all
env-driven (see `backend/.env.example`). To swap Claude → Gemini at runtime:

```bash
ECHO_LLM_PROVIDER=google ECHO_LLM_MODEL=gemini-2.5-pro \
  python -m uvicorn echo.api.main:app
```

— no code changes.

### 6.4 Provider swap: how the interface pattern actually paid off

Mid-build we discovered the original embedding choice
(`all-MiniLM-L6-v2`, 384-dim, English-only) could not service the bilingual
demo: a Chinese query against an English vision description retrieved
nothing relevant. The fix was a **single env edit**:

```bash
# before
ECHO_EMBEDDING_PROVIDER=local
ECHO_EMBEDDING_MODEL=all-MiniLM-L6-v2
# after
ECHO_EMBEDDING_PROVIDER=google
ECHO_EMBEDDING_MODEL=models/gemini-embedding-001
```

plus a 30-second `scripts/reembed.py` run that re-encoded all 18 diaries
against the new model (the Chroma collection is dropped + recreated because
vector dimensionality changed from 384 → 3072). **No agent code changed.**
This is exactly what the `EmbeddingProvider` abstraction in `echo/tools/embed.py`
exists for, and exactly the kind of upgrade a production system has to
support routinely.

---

## 7. Evaluation, Monitoring & Robustness

### 7.1 Grounding Eval (LLM-as-judge)

`backend/echo/evals/grounding_eval.py` runs a 5-case ground-truth set
(`data/seed/eval_cases.json`) through the Retrieval Agent and asks Claude to
score each result 0–3 on grounding (was the retrieval actually relevant? did
it hallucinate?), and computes Precision@3 against expected `diary_ids`.

**Why both metrics**: Precision@3 catches *what* was retrieved; LLM-as-judge
catches *why* (hallucination, stale match, off-topic). The two together
provide a double signal that production can act on.

Outputs land as JSON snapshots in
`backend/echo/evals/runs/eval_<timestamp>.json` so we can chart improvements
over time. In the production version the same function feeds Phoenix /
Langfuse traces.

### 7.2 Robustness — graceful degradation

Every external call is wrapped in `tenacity` retry (3 attempts, exponential
backoff) and a top-level try/except that returns a *soft* result:


| Failure                                    | Fallback                                               |
| ------------------------------------------ | ------------------------------------------------------ |
| Vision API down / image missing            | Skip; ingest text-only                                 |
| Entity extractor returns malformed JSON    | Default empty dict; Graph still gets the diary node    |
| Reranker fails                             | Return the vector top-K unchanged                      |
| Poison-check fails                         | Skip; pass top-K unchanged                             |
| Generation retrieval returns nothing       | Compose narrative from the Profile alone               |
| Chroma returns `None` metadata for a chunk | Treat as `{}`; never crash the response                |
| Renamed/mis-extensioned image              | Magic-byte MIME detection re-labels before vision call |


### 7.3 Context-poisoning mitigation

The Retrieval Agent *actively* asks the LLM to flag candidate chunks that
contradict the Profile, and de-weights (`score *= 0.3`) rather than drops
them. Flag + reason are stored in `metadata.poison_flag` /
`metadata.poison_reason` and surfaced in the demo log so we can audit the
model's flagging behavior over time. The judge prompt is constrained to
strict JSON output (a previous version was loose and occasionally returned
prose, breaking parsing — a one-line prompt tightening fixed it).

### 7.4 Monitoring (designed; production-only)

The monitoring set targeted in the production rollout:


| Metric                        | Threshold                                    |
| ----------------------------- | -------------------------------------------- |
| `retrieval_p@3` (5-case eval) | alert if drops > 0.15 in 24h                 |
| `grounding_score_avg`         | alert if drops > 0.4 from last 7d baseline   |
| `embedding_latency_p95`       | alert > 800ms                                |
| `generation_latency_p95`      | alert > 6s                                   |
| `chunk_count_per_user`        | track for capacity planning                  |
| `vision_skip_rate`            | alert if >20% (image upload pipeline broken) |
| `poison_flag_rate`            | track; spike → investigate                   |


---

## 8. MVP Surface (Level 2)

### 8.1 Repo layout

```
Echo/
├── backend/echo/
│   ├── core/               # schemas, interfaces, logging  (NO infra deps)
│   ├── tools/              # llm, embed, vision, extractor, weather (mock)
│   ├── memory/             # chroma_store, context_graph, profile_store, diary_store
│   ├── agents/             # memory, retrieval, generation, graph_agent
│   ├── orchestrator/       # workflow.py (LangGraph StateGraph)
│   ├── api/                # FastAPI app + 7 route modules
│   ├── evals/              # grounding eval harness
│   └── mcp/                # MCP server stub (designed; not run)
├── backend/scripts/
│   ├── bootstrap_seed.py       # ingest seed profile + diaries
│   ├── refresh_translations.py # display-only updates (no vision/extract re-run)
│   ├── ingest_one.py           # ingest one diary incrementally
│   ├── reembed.py              # re-embed all diaries after a provider swap
│   └── delete_diary.py         # remove a diary across all stores
├── frontend/
│   ├── app/                # Home / Diary / Companion / Ask / Today / Community
│   ├── components/         # BottomNav, AppHeader, LocaleToggle, DiaryCard
│   └── lib/                # api client, i18n, tag-translations, utils, format
├── data/
│   ├── seed/               # profile.json, diaries.json, eval_cases.json, photos/
│   └── profiles/           # per-tenant runtime data
└── docs/
    ├── final_report.md     # ← this file
    ├── SLIDES.md           # presentation deck (≤ 3-min talk)
    └── DEMO_VIDEO_SCRIPT.md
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


| Method | Path                                | Agent invoked                   | Purpose                                           |
| ------ | ----------------------------------- | ------------------------------- | ------------------------------------------------- |
| GET    | `/api/health` / `/api/health/ready` | —                               | liveness / readiness                              |
| GET    | `/api/profile`                      | —                               | read PetProfile (bilingual fields)                |
| PUT    | `/api/profile`                      | —                               | upsert PetProfile                                 |
| GET    | `/api/diary`                        | —                               | list diaries (bilingual `text` + `text_en`)       |
| POST   | `/api/diary`                        | Memory Agent (via orchestrator) | ingest a new diary (multipart)                    |
| POST   | `/api/query`                        | Retrieval Agent                 | natural-language Q&A                              |
| POST   | `/api/memories/today`               | Generation Agent                | generate today's memory card                      |
| GET    | `/api/graph/json`                   | Graph Agent                     | nodes + edges JSON                                |
| GET    | `/api/graph/html`                   | Graph Agent                     | pyvis-rendered HTML                               |
| GET    | `/api/graph/node/{label}`           | Graph Agent                     | LLM summary of all diaries mentioning a label     |
| GET    | `/api/photos/{filename}`            | —                               | serve seed + uploaded photos with magic-byte MIME |


### 8.4 Frontend surface


| Tab           | Purpose                                                                                                                                  | Notes                                                                                                 |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| **Home**      | Hero photo + profile card (name, breed, age, personality chips, "days since departure") + quick links                                    | Locale-aware (EN default)                                                                             |
| **Diary**     | Reverse-chronological list of 18 diaries; multi-photo grid for entries with `extra_photos`; date + text + translated tags                | `tag-translations.ts` translates extracted Chinese tags to English statically                         |
| **Companion** | A virtual avatar of the pet in a time-aware scene (bedroom at night / lawn during the day). Double-tap = floating hearts + screen pulse. | Hardcoded scene→image mapping today; production wires Gemini Imagen + the (weather × time) avatar set |
| **Ask**       | Free-form Q&A. Shows reranked top-3 with provenance. 5 suggestion chips per locale.                                                      | EN chips are demo-tuned to highlight multimodal recall                                                |
| **Today**     | "Today's memory" generated by the Generation Agent                                                                                       | Provenance chips beneath the card                                                                     |
| **Community** | Placeholder ("Coming soon")                                                                                                              | Designed in the report; deferred for post-MVP                                                         |


### 8.5 Multilingual design (ENG + CHN today; more languages planned)

The MVP ships with **English (ENG)** and **Simplified Chinese (CHN)**.
English is the default; a single tap in the header toggles to Chinese.
The architecture below is locale-agnostic — adding Spanish, Japanese, or
any other language is a content task (new dictionaries + new `_xx`
fields), not an agent rewrite.

**The translation surface is split into four layers, each handled by a
different mechanism**, because each layer has different cost / freshness /
correctness constraints:


| #   | Layer                                                                                                                                 | What gets translated                               | Mechanism                                                                                                                                                                                                                            | Model / file                                               |
| --- | ------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------- |
| 1   | **Static UI strings** (button labels, section titles, suggestion chips)                                                               | A small, finite vocabulary                         | Hand-curated bilingual dictionary                                                                                                                                                                                                    | `frontend/lib/i18n.tsx`                                    |
| 2   | **Pet profile + diary text** (`name_en`, `breed_en`, `text_en`, `personality_en`, …)                                                  | Long-form user-generated content                   | **Offline translation, persisted to JSON.** Generated once by Claude Sonnet 4.5 (the same model already in the stack for reasoning + generation) and stored as `_en` fields in `data/seed/profile.json` and `data/seed/diaries.json` | `Claude Sonnet 4.5`                                        |
| 3   | **Auto-extracted entity tags** (activities, emotions, people — always extracted in Chinese because the source diaries are in Chinese) | Short, recurring tokens                            | Static dictionary lookup; unknown tags fall back to the original Chinese rather than being hidden                                                                                                                                    | `frontend/lib/tag-translations.ts`                         |
| 4   | **Cross-language retrieval** (an English query needs to retrieve a Chinese diary or a Chinese vision description)                     | The query and the index are in different languages | **Multilingual embedding** projects both languages into the same 3072-dim vector space                                                                                                                                               | **Google `gemini-embedding-001`** (3072 dim, multilingual) |


**Why each layer uses a different tool:**

- *Layer 1* is small and rarely changes — a dictionary is faster, free,
offline, and deterministic.
- *Layer 2* is long-form prose where translation quality matters most. We
do it offline with the strongest model in our stack (Claude Sonnet 4.5)
so the embed-able text is high-quality and *fixed*; we never re-translate
at request time, which would be slow and non-deterministic.
- *Layer 3* (auto-tags) is again small + repeated → a dictionary is the
right tool, and the fallback to the original Chinese means the UI never
silently loses information when a new tag appears.
- *Layer 4* is the only piece that has to work **at query time**. The
Vision step's output language is constrained to Chinese so the embedding
index stays single-language; the multilingual Gemini embedding then
brings English (or future-language) queries into the same vector space
at retrieval time. **This is what enables the "Did Maggie like fruit?"
query in § 3.2.1 to retrieve a diary whose vision description was
written in Chinese.**

**Roadmap for additional languages (post-MVP):**


| Adding a new locale `xx` (e.g. `es`, `ja`)                                                            | Cost                |
| ----------------------------------------------------------------------------------------------------- | ------------------- |
| New entry in `i18n.tsx` dictionary                                                                    | ~1h per locale      |
| New `_xx` fields on profile + diaries, generated by Claude offline                                    | ~1h per 100 diaries |
| New static tag-translation map                                                                        | ~30min              |
| **Embedding & retrieval — no change needed** (`gemini-embedding-001` already supports 100+ languages) | 0h                  |


### 8.6 Demo flow (5 scenes; see `docs/DEMO_VIDEO_SCRIPT.md`)

1. **Home (EN)** — show profile card + locale toggle.
2. **Toggle EN → 中** — same page renders Chinese in <1s.
3. **Ask** — query *"Did Maggie like fruit?"* — top-2 = strawberry +
  watermelon photos. Highlight that the diary text doesn't mention "fruit"
   — vision did.
4. **Today** — tap "generate today's memory"; reveal provenance chips.
5. **Companion** — open Companion tab; double-tap → hearts float up.

---

## 9. What I Would Do Next

1. Onboarding Agent with voice input — significantly more powerful first
  experience.
2. Real-time avatar generation conditioned on the diary content of *today*'s
  recalled chunk, not just weather.
3. A second `Distill Agent` that periodically re-summarizes the user's diary
  corpus into an updated Profile proposal — closing the
   semantic-memory-update loop end-to-end.
4. Ship a **React Native client via Expo**. The current MVP is a
  mobile-first Next.js web app (Tailwind responsive layout) so the demo
  runs in any browser — but the next layer wants a true app shell so
  "today's memory" can fire as a lock-screen widget / push notification
  (the killer feature of a memorial product, and only possible natively).
  `lib/api.ts` types are designed to be codegen'd from the FastAPI
  OpenAPI schema, so the same client wraps both surfaces.
5. EN-side entity extraction (running in parallel with the Chinese pass)
  instead of the static tag translation table — removes a maintenance
   surface.

---

## Appendix A — Key Configuration Surface

```bash
# Provider switches (all read by echo/config.py)
ECHO_LLM_PROVIDER=anthropic        # or google
ECHO_LLM_MODEL=claude-sonnet-4-5-20250929
ECHO_VISION_PROVIDER=anthropic     # or google
ECHO_VISION_MODEL=claude-sonnet-4-5-20250929
ECHO_EMBEDDING_PROVIDER=google     # local | openai | google
ECHO_EMBEDDING_MODEL=models/gemini-embedding-001

# Tenancy
ECHO_DEFAULT_USER_ID=rio_001
ECHO_DEFAULT_PET_ID=doudou_001

# Storage
ECHO_CHROMA_PATH=./data/chroma_db
ECHO_GRAPH_PATH=./data/graph/context_graph.pkl
```

## Appendix B — Prompt Inventory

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

## Appendix C — Real-Data Notes

The 18 seed diaries are the real life of a real corgi, **蛋蛋 / Maggie**
(Nov 2017 – Mar 2026). They span:

- 2019: moving to Las Vegas (the plastic-bag mishap).
- 2020–2022: the cohabitation years with another dog (球球): dog parks,
road trips, Lake Powell, holidays, a 5th birthday with a pile of gifts.
- 2022–2023: IVDD onset, surgery aftermath, quiet companion moments.
- 2023: two short text + photo-rich foodie entries (strawberry +
watermelon) which double as the stress test for multimodal recall
(§ 3.2.1) — the text says nothing about food, yet the system retrieves
them for English food queries.

Using a real story is a deliberate product choice: the emotional truth of
the demo is the product's value proposition, and a corpus that *reads* as a
real life is exactly what we ship for.

---

*Echo — let memory return softly.*