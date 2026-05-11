# Echo · Pawever

> An agentic AI pet memorial companion.
> Stanford BUS-157 Capstone — Level 1 architecture + Level 2 MVP.

Pawever (codename **Echo**) helps a grieving pet owner *capture*, *organize*,
and *return* memories of a beloved pet. The owner writes diary entries with
optional photos; Echo ingests, indexes, and grounds them in a per-tenant
Context Graph; then proactively returns memories at meaningful moments
("today's memory") and answers open-ended questions about the pet — without
hallucinating places, activities, or people that the pet never had.

📄 **[Full Level 1 architecture report → `docs/final_report.md`](docs/final_report.md)**
🎬 **[Demo script → `docs/demo_script.md`](docs/demo_script.md)**

---

## Architecture at a glance

```
                    ┌─────────────────────────┐
                    │  LangGraph Orchestrator │
                    │  StateGraph + router    │
                    └────────────┬────────────┘
                                 │ routes by EchoState.current_intent
        ┌──────────┬─────────────┼─────────────┬──────────┐
        ▼          ▼             ▼             ▼          ▼
   ┌────────┐ ┌────────┐  ┌──────────┐   ┌──────────┐ ┌────────┐
   │Onboard │ │Memory  │  │Retrieval │   │Generation│ │ Graph  │
   │(deferred)│Agent   │  │Agent     │   │Agent     │ │Agent   │
   └────────┘ └────────┘  └──────────┘   └──────────┘ └────────┘
                    │           │             │
   ┌────────────────┴───────────┴─────────────┴────────────────┐
   │  Shared Memory Layer (per-tenant: <user_id>::<pet_id>)    │
   │  Profile · ChromaDB · NetworkX Context Graph · DiaryStore │
   └──────────────────────────────────────────────────────────┘
```

- **Onboarding Agent**: structured extraction (deferred in this 1-day MVP).
- **Memory Agent**: ingestion pipeline (vision → embed → store + graph).
- **Retrieval Agent**: ReAct pattern (rewrite → vector → rerank → poison-check).
- **Generation Agent**: Plan-and-Execute for today's memory card.
- **Graph Agent**: multi-hop traversal + LLM summarization.

---

## Quickstart

### 1. Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# fill in ANTHROPIC_API_KEY, GOOGLE_API_KEY, OPENAI_API_KEY

# one-time: ingest the 15 seed diaries about Maggie
python -m scripts.bootstrap_seed

# run the API
uvicorn echo.api.main:app --host 0.0.0.0 --port 8000 --reload
# open http://localhost:8000/docs for the OpenAPI explorer
```

### 2. Frontend

```bash
cd frontend
npm install   # or pnpm install
cp .env.example .env.local
npm run dev
# open http://localhost:3000
```

### 3. (Optional) Run the grounding eval

```bash
cd backend
python -m echo.evals.grounding_eval
# results land in backend/echo/evals/runs/eval_<ts>.json
```

---

## Folder layout

```
Pawever/
├── backend/
│   ├── echo/
│   │   ├── core/           # Schemas + interfaces (no infra deps)
│   │   ├── tools/          # LLM, embed, vision, extractor, weather (mock)
│   │   ├── memory/         # Adapters: chroma_store, context_graph, profile_store
│   │   ├── agents/         # 5 agents (Onboarding deferred)
│   │   ├── orchestrator/   # LangGraph StateGraph
│   │   ├── api/            # FastAPI app + 5 route modules
│   │   ├── evals/          # LLM-as-judge grounding eval
│   │   └── mcp/            # MCP server stub (designed; not run)
│   ├── scripts/bootstrap_seed.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app/                # Next.js App Router: home / diary / ask / today
│   ├── components/BottomNav.tsx
│   └── lib/api.ts          # backend client
├── data/seed/
│   ├── profile.json        # Maggie (fictional demo pet)
│   ├── diaries.json        # 15 connected diary entries
│   └── eval_cases.json     # 5 ground-truth queries
└── docs/
    ├── final_report.md     # Level 1 architecture report
    └── demo_script.md
```

---

## What's intentionally out of scope (and why)

This is the 1-day deliverable. The full design includes pieces we
*deliberately* deferred to keep the demo solid:

| Component | Status | See |
|---|---|---|
| Onboarding Agent (multi-turn dialog → profile) | designed; deferred | `docs/final_report.md` § 10 |
| Cohere reranker | replaced with LLM-as-reranker | `docs/final_report.md` § 3.2 |
| Real MCP server | tool specs written; transport not wired | `backend/echo/mcp/server.py` |
| Push notifications / PWA | designed; deferred | `docs/final_report.md` § 11 |
| Real-time avatar generation | mocked with pre-generated assets | `docs/final_report.md` § 10 |

The **production / industrial roadmap** is in `docs/final_report.md` § 11.
The codebase is structured so that the swaps it describes (Postgres+pgvector,
Neo4j, async ingest pipeline, real MCP, OTel) are *adapter swaps*, not
rewrites. Every infrastructure dependency lives behind an interface in
`echo/core/interfaces.py`.

---

## License

Private capstone project — not for distribution.
