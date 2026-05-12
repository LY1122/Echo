---
marp: true
theme: default
paginate: true
size: 16:9
header: 'Echo — BUS-157 Capstone'
footer: 'Lu Yin (Cassie) — May 2026'
style: |
  section { font-size: 24px; padding: 50px 60px; }
  h1 { color: #b85c2c; }
  h2 { color: #444; }
  code { background: #f4ecdd; padding: 2px 6px; border-radius: 3px; }
  table { font-size: 20px; }
  .small { font-size: 18px; color: #666; }
  .accent { color: #b85c2c; font-weight: 600; }
---

<!--
TOTAL TARGET: ≤ 180 seconds (3 minutes).
Each slide has a presenter note block with the verbatim script + a
time budget. Aim for the wall-clock cue, not the word count.
-->

# Echo
## An Agentic AI Companion for Pet Memory

**Lu Yin (Cassie)** · BUS-157 Capstone · May 2026

<span class="small">A multi-agent system that captures, organizes, and returns the memories of a real pet — built on top of a real corgi's life (Doudou / Maggie, 2017–2026).</span>

<!--
[~15s]
"Echo is an agentic AI memorial companion for pet owners.
Today I'll walk through the problem, the architecture, the data and memory
design, and how the five agents actually talk to each other — in about three
minutes."
-->

---

# 1. The problem

- Grieving pet owners have **no good place** to put fragmented memories.
- Photo albums are passive. Social platforms are wrong-shaped. Text journals lose multimodal context.
- **None of these surfaces *return* memories** at the moment they would be most welcome.

> *"What did Maggie love to eat?" — and the system should remember,*
> *even if the diary never said the word "strawberry".*

<!--
[~15s]
"The core problem: when a pet passes, owners are left with thousands of photos
and scattered journal entries — but nothing that actually returns those
memories at the right moment. Echo is built for that gap."
-->

---

# 2. Who it's for · what it does

**Users**: pet owners (25–55), grieving or anticipating loss — US + China, ENG + CHN from day 1 (more languages on roadmap).

**Four jobs the system does:**

1. **Ingest** a diary entry (text + photo) — Memory Agent.
2. **Answer** open-ended questions — Retrieval Agent.
3. **Generate** "today's memory" cards — Generation Agent.
4. **Visit** the pet in a time-aware scene — Companion tab.

<!--
[~15s]
"Target user: grieving pet owners in the US and China. The product does four
things — ingest diaries, answer questions, generate a daily memory card, and
let the owner visit the pet in a Companion scene that changes with the time
of day."
-->

---

# 3. Architecture — multi-agent + LangGraph

![bg right:42% 95%](https://placeholder.com/architecture)

- **5 specialized agents** + 1 LangGraph orchestrator (StateGraph)
- Each agent owns one goal · different prompt · different tool subset
- Agents communicate through a **shared `EchoState`**, not direct RPC

```python
class EchoState(TypedDict, total=False):
    current_intent: Literal["ingest","query","generate"]
    diary_entry: DiaryEntry | None
    user_query: str | None
    retrieval_result: dict | None
    narrative: MemoryNarrative | None
```

<!--
[~25s]
"Architecturally this is a multi-agent system. Five specialized agents —
Onboarding, Memory, Retrieval, Generation, Graph — sit under a LangGraph
state machine. They don't call each other directly; they read and write a
shared EchoState. The orchestrator routes by intent. This gives us per-node
retries, observability, and a clean place to add a new agent later."
-->

---

# 4. Agent roles + design patterns

| Agent | Pattern | Why this pattern |
|---|---|---|
| Memory | Sequential tool-use pipeline | Pure data flow, idempotent writes |
| **Retrieval** | **ReAct** | rewrite → search → rerank → poison-check, each step observable |
| **Generation** | **Plan-and-Execute** | plan an *angle* for today, then retrieve + compose |
| Graph | Symbolic traversal + LLM summarization | Graph queries first, narrative second |
| Onboarding *(deferred)* | Structured Extraction | Dialogue → `PetProfile` schema |

> Generation calls Retrieval **as a tool inside its node** — agents-as-tools, not peers.

<!--
[~25s]
"Each agent has a deliberate pattern. Retrieval uses ReAct — rewrite the
query, search, rerank, then sanity-check for poisoning. Generation uses
Plan-and-Execute — first plan the angle of today's memory, then retrieve.
And Generation calls Retrieval as a tool inside its own node — that's the
agents-as-tools idiom, distinct from inter-node hops."
-->

---

# 5. Data + RAG pipeline

**Ingest (per diary):** Vision → compose → chunk → embed → upsert → extract → graph-write.

- **Chunking**: per-diary by default (diaries are short); long-form falls back to recursive splitter with Chinese sentence separators.
- **Embedding**: **Google `gemini-embedding-001`** (3072d, multilingual) — swapped from a local 384d model with **zero agent code change**.
- **Reranking**: **LLM-as-reranker** (Claude judges 10 candidates → top 3 + reasons).
- **Storage**: per-tenant ChromaDB collection `echo_<user_id>_<pet_id>`.

<!--
[~25s]
"Each diary goes through a 7-step pipeline. The chunking is per-diary by
default — most diaries are too short to benefit from sub-chunking. The
embedding model is multilingual Gemini, three-thousand dimensions — we
swapped it from a local English-only model mid-build by changing one env
variable, which is exactly what the EmbeddingProvider interface is for.
Reranking uses Claude as the judge so we don't add a vendor dependency."
-->

---

# 6. Memory model + Context Graph (CoALA)

| CoALA type | Echo implementation |
|---|---|
| Working | LangGraph `EchoState` + history |
| Episodic | DiaryStore + Chroma vectors |
| **Semantic (two layers)** | Profile (user's model) **+** Context Graph (data-derived facts) |
| Procedural | Per-agent prompts, routing, chunk thresholds |

**Context Graph**: NetworkX MultiDiGraph · nodes `{Pet, Date, Place, Activity, Emotion, Person, Photo, DiaryEntry}` · edges encode *temporal traces*, not static facts.

**Two jobs**: grounding whitelist (anti-hallucination) + multi-hop queries.

<!--
[~20s]
"Memory is mapped to all four CoALA types. Semantic memory is two layers:
the profile is what the user says, the Context Graph is what we observe
from diaries — divergence between them is the TITANS-style learning signal
for later. The graph gives every Generation call a grounding whitelist, so
the agent literally cannot invent a place or person."
-->

---

# 7. The multimodal moment (live demo)

Two seed diaries deliberately have **vague text** + a clear photo:

- *diary_017*: "I prepared a small afternoon tea for her."  → photo: a **strawberry**.
- *diary_018*: "I sliced a piece and dropped it in her bowl."  → photo: a **watermelon**.

| Query (English) | Top-2 final hits |
|---|---|
| *"Did Maggie like fruit?"* | strawberry · watermelon |
| *"What were Maggie's favorite foods?"* | watermelon · strawberry |

> **The diary text never says "strawberry" or "watermelon".**
> Vision wrote it; multilingual embedding bridged the languages.

<!--
[~20s]
"This is the moment that earns the product. These two diaries don't mention
strawberry or watermelon in their text. But the Vision step writes the
food into the embed-able text in Chinese, and the multilingual embedding
brings the English query into the same vector space. The system remembers
things the user never explicitly wrote down."
-->

---

# 8. Robustness + grounding + multilingual

**Graceful degradation** (every external call is wrapped):
vision skip · reranker fallback · poison soft-deweight · entity-extract softfail · Chroma None-meta safe-default · **magic-byte MIME** detection.

**Anti-hallucination**: grounding whitelist from the graph + post-gen scan.

**Context poisoning**: LLM judge flags chunks contradicting the profile → `score *= 0.3` (de-weight, not drop) + audit trail.

**Multilingual (ENG + CHN today)**: 4-layer translation surface — static UI dict, Claude-translated `_en` long-form fields, static tag map, **multilingual `gemini-embedding-001`** for cross-language retrieval. Adding a new locale is a content task, not an agent rewrite.

<!--
[~20s]
"Every external call has a soft-fail path: vision down, reranker errors,
malformed JSON — the user always gets a response. The Context Graph
double-checks Generation output. The poison check de-weights rather than
drops, with the reason logged. UI ships in English and Chinese today, with a four-layer translation surface — UI strings via dictionary, long-form fields pre-translated offline by Claude, auto-tags via static map, and cross-language retrieval via Gemini's multilingual embedding. Adding Spanish or Japanese later is a content task only."
-->

---

# 9. Tech stack + ask

**Backend**: Python 3.11 · FastAPI · LangGraph · ChromaDB · NetworkX · Pydantic v2 · structlog · tenacity
**LLMs**: Claude Sonnet 4.5 (reasoning + vision) · Gemini `gemini-embedding-001` (multilingual)
**Frontend**: Next.js 14 (App Router) · Tailwind · custom i18n
**Eval**: LLM-as-judge + Precision@3 on a 5-case ground-truth set

**Repo**: `Echo/` — backend + frontend + `docs/final_report.md` (this deck's full version)

**Now → 30-second demo video.** Thank you!

<!--
[~15s]
"Stack is LangGraph + Claude + multilingual Gemini embeddings + ChromaDB +
NetworkX, on FastAPI and Next.js. There's a 5-case eval harness in the
repo. The full design — including the production roadmap from MVP to
deployable system — is in the final report. Now, the demo. Thank you."
-->
