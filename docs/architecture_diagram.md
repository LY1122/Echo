# Architecture Diagrams

> All diagrams are mermaid so they render natively in GitHub and any
> markdown preview. Export to PNG with `mmdc -i diagram.mmd -o diagram.png`
> if a static asset is needed for slides.

## 1. High-level multi-agent system

```mermaid
graph TB
    User([User])
    UI[Mobile webapp · Next.js]
    User --> UI
    UI -->|REST| API[FastAPI]
    API --> Orch{LangGraph Orchestrator}

    Orch -->|intent=ingest| Memory[Memory Agent]
    Orch -->|intent=query|  Retrieval[Retrieval Agent]
    Orch -->|intent=generate| Generation[Generation Agent]

    UI -->|/api/graph/*| Graph[Graph Agent]

    Memory --> Vision[Vision tool · Claude]
    Memory --> Embed[Embedder · OpenAI]
    Memory --> Extract[Extractor · LLM]
    Memory --> VStore[(ChromaDB)]
    Memory --> GStore[(NetworkX Context Graph)]
    Memory --> DStore[(DiaryStore JSON)]

    Retrieval --> Rewriter[Rewriter · LLM]
    Retrieval --> VStore
    Retrieval --> Reranker[LLM-as-reranker]
    Retrieval --> Poison[Poison-check · LLM]

    Generation --> Planner[Planner · LLM]
    Generation --> Retrieval
    Generation --> GStore
    Generation --> Profile[(Profile JSON)]
    Generation --> Composer[Composer · LLM]

    Graph --> GStore
    Graph --> Summarize[Summarizer · LLM]

    classDef agent fill:#fdebd0,stroke:#c98c5b,color:#2b241d
    classDef store fill:#e8f6f3,stroke:#5b8d8f,color:#2b241d
    classDef tool fill:#f5eef8,stroke:#9a7aa0,color:#2b241d
    class Memory,Retrieval,Generation,Graph,Onboard agent
    class VStore,GStore,DStore,Profile store
    class Vision,Embed,Extract,Rewriter,Reranker,Poison,Planner,Composer,Summarize tool
```

## 2. Memory Agent — ingestion pipeline

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI
    participant LG as LangGraph
    participant MA as Memory Agent
    participant V as Vision (Claude)
    participant E as Embedder (OpenAI)
    participant X as Extractor (Claude)
    participant CV as ChromaDB
    participant G as NetworkX

    U->>API: POST /api/diary (text + photo)
    API->>LG: invoke {intent: "ingest", DiaryEntry}
    LG->>MA: ingest_diary(entry)
    MA->>V: describe_image(photo)?  (skip if missing)
    V-->>MA: {scene, action, objects, mood}
    MA->>MA: compose embed_text
    MA->>MA: chunk_if_long(text)
    MA->>E: embed(chunks)
    E-->>MA: embeddings[]
    MA->>CV: upsert(chunks, embeddings)
    MA->>X: extract_entities(text)
    X-->>MA: {places, activities, emotions, people, triples}
    MA->>G: add_node(DiaryEntry, Date, Place, …)
    MA->>G: add_edge(OCCURRED_ON, MENTIONS_*)
    MA->>G: persist()
    MA-->>LG: ingest_summary
    LG-->>API: state
    API-->>U: 200 {ingest_summary}
```

## 3. Retrieval Agent — ReAct loop

```mermaid
flowchart LR
    Q[User query] --> R1[Rewrite ⟶ 1-3 sub-queries]
    R1 --> R2[Vector search · ChromaDB · top-K=10 each]
    R2 --> R3[Merge + dedupe candidates]
    R3 --> R4[LLM-as-reranker]
    R4 --> R5[Context-poisoning sanity check]
    R5 --> R6[Sort by score → top-3 final]
    R6 --> Out([Top-3 + audit trail])
```

## 4. Generation Agent — Plan-and-Execute

```mermaid
flowchart TB
    Today([Today's date · weather · days_since_loss]) --> Plan
    Plan{Planner LLM} -->|angle + retrieval_query| Retrieve
    Retrieve[[Retrieval Agent]] --> Compose
    Profile([Profile]) --> Compose
    Whitelist([grounding_whitelist from Graph]) --> Compose
    Compose{Composer LLM} -->|narrative| Verify
    Verify[scan narrative for whitelist entities] --> Avatar
    Avatar[Pick avatar by weather × time-of-day] --> Card([Memory Card])
```

## 5. Context Graph schema

```mermaid
erDiagram
    PET ||--o{ HAS_TRAIT : has
    PET {
        string pet_id
        string name
    }
    DIARY_ENTRY }o--|| DATE : OCCURRED_ON
    DIARY_ENTRY }o--o{ PLACE : MENTIONS_PLACE
    DIARY_ENTRY }o--o{ ACTIVITY : MENTIONS_ACTIVITY
    DIARY_ENTRY }o--o{ EMOTION : MENTIONS_EMOTION
    DIARY_ENTRY }o--o{ PERSON : MENTIONS_PERSON
    DIARY_ENTRY ||--o| PHOTO : HAS_PHOTO
    DIARY_ENTRY {
        string diary_id
        string date_iso
        string text_preview
    }
    PLACE { string label }
    ACTIVITY { string label }
    EMOTION { string label }
    PERSON { string label }
    DATE { string yyyy_mm_dd }
    PHOTO { string path }
```

## 6. Production swap path (Future Work)

```mermaid
graph LR
    subgraph MVP[MVP · 1-day]
        A1[ChromaDB]
        A2[NetworkX + pickle]
        A3[Filesystem JSON]
        A4[LLM-as-reranker]
    end
    subgraph PROD[Production · roadmap]
        B1[Postgres + pgvector]
        B2[Neo4j / Memgraph]
        B3[Postgres rows · multi-tenant RLS]
        B4[Cohere rerank-v3]
    end
    A1 -.swap via VectorStore interface.-> B1
    A2 -.swap via GraphStore interface.-> B2
    A3 -.swap via ProfileStore / DiaryStore.-> B3
    A4 -.swap via Reranker boundary.-> B4
```
