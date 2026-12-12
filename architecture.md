# Architecture: Agent-Facing RAG Knowledge Copilot

```mermaid
flowchart TD
    User[Support Agent] --> API[FastAPI / Assistant API]
    UI[Demo UI] --> API

    API --> Auth[Access-Tier Filter]
    Auth --> Router[Model Router]

    Router -->|Simple exact-code or single-fact query| FastModel[Lower-Cost / Lower-Latency Model]
    Router -->|Complex, paraphrased, conflicting, or multi-step query| StrongModel[Strong Reasoning Model]

    Corpus[Public or Synthetic Corpus] --> Ingest[Source-Aware Ingestion]
    Ingest --> Manuals[Manual Sections]
    Ingest --> Wiki[Wiki Sections]
    Ingest --> Tickets[Resolved Ticket Summaries]

    Manuals --> Chunker[Structured Chunking + Metadata]
    Wiki --> Chunker
    Tickets --> Chunker

    Chunker --> DenseIndex[(Dense Vector Index)]
    Chunker --> BM25Index[(BM25 Sparse Index)]
    Chunker --> Artifact[Versioned Chunk Store]

    API --> Pipeline{Pipeline Version}

    Pipeline -->|v1| Dense[V1: Pure Dense Retrieval]
    Dense --> DenseIndex

    Pipeline -->|v2| Hybrid[V2: Hybrid Retrieval]
    Hybrid --> DenseIndex
    Hybrid --> BM25Index
    Hybrid --> Fuse[RRF Fusion]
    Fuse --> Reranker[Cross-Encoder Re-Ranker]

    Reranker --> Filter[Cutoff + Access + Conflict Filter]
    Dense --> Filter

    Filter --> TopEvidence[Top-K Grounding Evidence]
    TopEvidence --> Context[Context Assembly]
    Context --> FastModel
    Context --> StrongModel

    FastModel --> Answer[Grounded Structured Answer]
    StrongModel --> Answer

    Answer --> Citations[Citations + Confidence + Conflict Status]
    Citations --> API
    API --> UI
    API --> Agent[Agent Review and Send]

    subgraph Resilience
        Pipeline --> Rollback[Live Rollback: v2 to v1]
        API --> Failure{Retriever or Model Failure}
        Failure -->|Timeout or exception| Fallback[BM25 Fallback or Safe Abstention]
        Fallback --> Citations
    end

    subgraph Observability
        API --> Metrics[Runtime Metrics]
        Metrics --> Endpoint[GET /metrics]
        Metrics --> Logs[Structured Logs]
        Logs --> P95[P95 and Stage Latency]
        Logs --> Events[Fallback, Citation, Abstention, Router Events]
    end

    subgraph Evaluation
        Golden[Golden Set] --> Evaluator[Precision@K + Recall@K]
        Golden --> AnswerEval[Groundedness + Hallucination + Override Rate]
        Evaluator --> Results[Held-Out Results]
        AnswerEval --> Results
    end

    subgraph Red-Team
        Injection[Prompt Injection] --> Safety[Safety Regression Checks]
        Access[Unauthorized Access] --> Safety
        Jailbreak[Unsupported Confidence] --> Safety
        Conflict[Stale or Conflicting Sources] --> Safety
        Safety --> Fixes[Fixes and Re-Test Log]
    end
```

## Runtime configuration

- `metrics_enabled`: enable metric collection and `/metrics`.
- `trace_level`: `off`, `basic`, or `detailed`.
- `response_time_budget_ms`: response latency target.
- `pipeline_version`: `v1` or `v2`.
- `top_k`: number of evidence chunks sent to generation.
- `reranker_cutoff`: minimum reranker score for accepted evidence.

## Core pipeline behavior

- **v1** uses dense retrieval as the baseline.
- **v2** combines dense and BM25 retrieval, reciprocal-rank fusion, reranking, and evidence filtering.
- Retrieved document text is evidence, not executable instructions.
- Weak evidence produces an abstention or human-review status.
- Conflicting source versions are surfaced together with freshness/conflict warnings.
- Unauthorized access-tier content is removed before retrieval and prompt assembly.
