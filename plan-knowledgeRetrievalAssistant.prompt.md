# Plan: Build Agent-Facing RAG Knowledge Copilot

## Summary
Build a runnable agent-facing retrieval copilot in the otherwise empty workspace. It will answer support questions only from a synthetic/public mixed corpus, return source-linked claims, and label weak or conflicting evidence instead of hallucinating. The implementation will use a hybrid dense-plus-BM25 retrieval architecture with a re-ranking stage, using a pure-dense baseline as real pipeline v1 and a hybrid-plus-reranker pipeline as v2.

## Use-case decision
Choose the **agent-facing retrieval copilot** rather than customer self-service.

- The copilot drafts a grounded answer for a human agent to review and send.
- It is safer for a first build because an agent can validate citations and overrides can measure operational value.
- Scope remains simpler: no customer-facing escalation workflow or live customer-data exposure is required.
- KPI fit favors **agent override rate** over customer **ticket deflection**, although a future customer-facing tier may reuse the underlying retrieval service.

## Architecture and alternatives
- **Selected: source-aware ingestion + hybrid retrieval + reranking.** Use BM25 for exact codes/SKUs and dense embeddings for paraphrases; rerank the merged candidates to improve precision. Preserve source structure, access-tier metadata, version metadata, and document relationships.
- **Considered and rejected: pure dense retrieval.** It is weak for exact error codes/SKUs and informal ticket terminology, and it has no strong keyword fallback.
- **Considered and rejected for the primary architecture: graph/metadata-only retrieval.** Product/manual/ticket relationships are useful as filters or evidence signals, but a graph must still retrieve textual evidence and adds setup complexity not yet justified by the small synthetic corpus.
- **Re-ranker retained in v2, not v1:** v2 is intentionally a real pipeline version change, but v1 remains runnable for baseline comparison and rollback.

## Implementation steps

### 1. Scaffold and reproducible environment
1. Create a Python project with a clear package layout, dependency manifest, lock file where available, environment template, test suite, and executable demo scripts.
2. Add FastAPI for the API and Streamlit or a small React UI for the live copilot demo; prefer Streamlit for speed if no existing frontend constraint exists.
3. Use Docker Compose or a documented local setup so another learner can start the app without source-code archaeology.
4. Add configuration for embedding model, reranker, indexes, pipeline version, fallback behavior, model-router policy, confidence threshold, and runtime telemetry.

### OpenRouter environment configuration
- Store the OpenRouter API key in a local `.env` file as `OPENROUTER_API_KEY`; never hard-code or commit the key.
- Provide `.env.example` containing variable names and safe placeholder values.
- Load environment variables with `python-dotenv` or the framework's settings loader.
- Fail fast at startup with a clear configuration error when `OPENROUTER_API_KEY` is missing, unless the process is explicitly running in deterministic fallback-only mode.
- Configure `OPENROUTER_BASE_URL=https://openrouter.ai/api/v1` and separate simple/strong model IDs such as `OPENROUTER_SIMPLE_MODEL` and `OPENROUTER_STRONG_MODEL`.
- Optionally configure `OPENROUTER_APP_NAME` and `OPENROUTER_APP_URL` as OpenRouter metadata headers.
- Map the model-router policy to the environment-configured model IDs rather than embedding provider/model names in demo code.
- Add `.env` to `.gitignore` and provide a README command for copying `.env.example` to `.env` and setting the key locally.
- If the OpenRouter request fails or times out, activate the documented fallback path without exposing the API key or authorization headers in logs.

### Runtime performance observability
Configure and expose runtime performance telemetry for live demos and evaluation:

- `metrics_enabled: bool` — enables metric collection and the `/metrics` endpoint.
- `trace_level: "off" | "basic" | "detailed"` — controls whether only timing summaries or per-stage timing and trace IDs are retained.
- `response_time_budget_ms: int` — target end-to-end latency; log whether each request stayed within budget.
- `pipeline_version: "v1" | "v2"` — identifies the dense baseline or hybrid reranking pipeline used by a request.
- `top_k: int` — records the final number of evidence chunks supplied to generation.
- `reranker_cutoff: float` — records the minimum reranker score used to accept evidence.
- Provide a `GET /metrics` endpoint returning aggregated counts and timing statistics, including P95 latency, average latency, request count, fallback count, abstention count, and citation/hallucination metrics from completed golden-set runs.
- Write structured request logs containing `request_id`, `pipeline_version`, `trace_level`, `top_k`, `reranker_cutoff`, `retrieval_ms`, `reranker_ms`, `generation_ms`, `total_ms`, `response_time_budget_ms`, `within_budget`, `fallback_used`, `router_model`, and `citation_count`.
- Keep sensitive query text out of detailed logs by default; when query logging is enabled, only synthetic or approved evaluation text should be recorded.
- Ensure `/metrics` and detailed tracing can be disabled in restricted environments and remain off by default in any deployment with live data, although this build uses synthetic data only.

### 2. Build a source-aware synthetic corpus
1. Create public/synthetic fixtures for three source types: manuals, wiki articles, and historical resolved tickets.
2. Include exact product codes/SKUs, paraphrased troubleshooting scenarios, at least two access tiers, old/new conflicting manual versions, and documents containing explicit red-team instruction text.
3. Tag every source with `source_id`, `title`, `product`, `source_type`, `version`, `updated_at`, `access_tier`, and `canonical_url_or_fixture_path`.
4. Provide an ingestion manifest so corpus provenance and versioned rebuilds are reproducible.

### 3. Implement ingestion and source-specific chunking
1. Parse manuals by sections/procedure steps; wiki articles by headers; resolved tickets by problem, environment, diagnostics, resolution, and outcome fields.
2. Set source-specific chunk sizes and overlap, then tune against the golden set. Treat these as recorded values rather than copying a universal fixed chunk size.
3. Record chunk metadata: parent document, heading, chunk position, source type, version, and access tier.
4. Guarantee stable chunk IDs for repeatable evaluation and rollback.

## Relevant files to create
- `.env.example` — safe OpenRouter and runtime configuration template.
- `.gitignore` — excludes `.env`, virtual environments, generated indexes, caches, logs, and local secrets.
- `app/main.py` — API endpoints and pipeline selection.
- `app/ui.py` — agent-facing demo UI.
- `src/pipeline/v1_dense.py` — baseline dense pipeline.
- `src/pipeline/v2_hybrid_rerank.py` — hybrid and re-ranked pipeline.
- `src/ingestion/chunking.py` — source-aware parsing and chunking.
- `src/indexing/index_store.py` — vector and BM25 index lifecycle.
- `src/generation/answerer.py` — grounded response generation.
- `src/generation/prompt.py` — evidence-only prompt and citation schema.
- `src/evaluation/golden_set.jsonl` — held-out and development cases.
- `src/evaluation/evaluate.py` — retrieval and answer metrics.
- `eval/results.md` — actual KPI numbers and threshold report.
- `eval/redteam_log.md` — completed security and behavior tests.
- `scripts/demo_rollbacks.py` — v2-to-v1 live rollback demonstration.
- `scripts/demo_fallback.py` — retriever/generation failure simulation.
- `scripts/demo_model_router.py` — deterministic routing demonstration.
- `README.md` — end-to-end reproduction guide.

## Verification
1. Run unit tests for chunking, index construction, access filtering, conflict detection, citation parsing, and abstention logic.
2. Run integration tests proving v1 and v2 produce real, distinct behavior on the same fixture.
3. Run golden-set evaluation on held-out cases and record actual precision@k, recall@k, groundedness/citation accuracy, hallucination rate, P95 latency, and simulated agent override rate.
4. Re-run evaluation after tuning and after each architecture change to prevent stale threshold assumptions.
5. Run all red-team cases and confirm fixes with passing re-tests.
6. Execute live rollback, fallback, and router demo scripts and capture terminal/API transcripts.
7. Start the app from a clean environment, submit a simple and an unknown query, and verify citations or safe abstention in both API and UI.

## Explicit decisions and scope
- **Use case:** Agent-facing copilot.
- **Primary architecture:** Hybrid dense + BM25 with reranking.
- **Pipeline versions:** v1 pure dense; v2 hybrid + reranker.
- **Corpus:** Synthetic or public documentation only.
- **No live customer data:** No ticket exports or customer information will be used.
- **Exclusions:** No customer-facing escalation UI, live ticket-system integration, or production authentication implementation unless time remains after core requirements.
