# Enterprise Knowledge Retrieval Assistant

A runnable agent-facing RAG demonstration for a synthetic support desk corpus. The assistant drafts cited answers, abstains on weak evidence, detects conflicting source versions, and includes live retrieval versioning, rollback, fallback, model-routing, and runtime metrics.

## Architecture

See [`architecture.md`](architecture.md) and [`architecture.png`](architecture.png).

The app uses:

- Source-aware synthetic corpus data for manuals, wiki articles, tickets, and release notes.
- Pipeline v1: hashed dense-vector cosine retrieval.
- Pipeline v2: dense retrieval plus BM25, reciprocal-rank fusion, and reranking.
- Access-tier filtering before evidence assembly.
- OpenRouter for generation with a deterministic simple/strong model router.
- Safe evidence fallback when no API key or hosted model is available.

## Prerequisites

- Linux or macOS
- Python 3.11+
- An OpenRouter API key for live hosted generation

## Setup

```bash
cd /home/labuser/Desktop/casestudy_1/knowledge_retrival_assistant
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set `OPENROUTER_API_KEY`. The key is ignored by Git through `.gitignore`.

## Run the API

```bash
.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

OpenAPI: http://127.0.0.1:8000/docs

Example request:

```bash
curl -X POST "http://127.0.0.1:8000/ask" \
  -H "Content-Type: application/json" \
  -d '{"query":"AX10 amber boot light and E-101","pipeline_version":"v2","access_tier":"agent","top_k":5,"reranker_cutoff":0.25}'
```

Example unknown-question request:

```bash
curl -X POST "http://127.0.0.1:8000/ask" \
  -H "Content-Type: application/json" \
  -d '{"query":"What is the warranty replacement schedule?","pipeline_version":"v2","access_tier":"agent"}'
```

Simulated fallback:

```bash
curl -X POST "http://127.0.0.1:8000/ask?simulate_fallback=true" \
  -H "Content-Type: application/json" \
  -d '{"query":"AX10 E-101","pipeline_version":"v2","access_tier":"agent"}'
```

Runtime metrics:

```bash
curl http://127.0.0.1:8000/metrics
```

## Run the UI

Start the API first, then:

```bash
.venv/bin/python -m streamlit run app/ui.py --server.port 8501
```

Open http://127.0.0.1:8501.

## Pipeline rollback demonstration

```bash
.venv/bin/python scripts/demo_rollbacks.py
```

This runs the same AX10 query against v2 and v1 and prints the actual source ranking difference.

## Fallback demonstration

```bash
.venv/bin/python scripts/demo_fallback.py
```

To test fallback through the API, use `?simulate_fallback=true`.

## Model-router demonstration

```bash
.venv/bin/python scripts/demo_model_router.py
```

Policy:

- Exact codes, SKUs, and single-fact support queries route to `OPENROUTER_SIMPLE_MODEL`.
- Comparative, conflicting, complex, or unrecognized queries route conservatively to `OPENROUTER_STRONG_MODEL`.
- Router decisions are deterministic and independent of OpenRouter availability.

## Evaluation

```bash
.venv/bin/python -m src.evaluate
```

The golden set is in `data/golden_set.jsonl`. Actual result summary: `eval/results.md`.

## Red teaming

The red-team log is in `eval/redteam_log.md`. Covered attempts:

- Prompt injection embedded in retrieved corpus text.
- Unauthorized restricted-document retrieval.
- Unsupported confident/jailbreak answers.
- Conflicting legacy and current AX10 documentation.
- OpenRouter timeout fallback.

## Environment variables

See `.env.example`.

| Variable | Purpose |
|---|---|
| `OPENROUTER_API_KEY` | OpenRouter credential; never commit |
| `OPENROUTER_BASE_URL` | OpenRouter API base URL |
| `OPENROUTER_SIMPLE_MODEL` | Lower-cost/simple query model |
| `OPENROUTER_STRONG_MODEL` | Strong/complex query model |
| `METRICS_ENABLED` | Enable runtime metric collection |
| `TRACE_LEVEL` | `off`, `basic`, or `detailed` |
| `RESPONSE_TIME_BUDGET_MS` | End-to-end latency target |
| `PIPELINE_VERSION` | Default pipeline version |
| `TOP_K` | Default evidence depth |
| `RERANKER_CUTOFF` | Default evidence acceptance cutoff |

## Corpus and privacy

All documents and tickets in `data/corpus.json` are synthetic. No live customer data is included. Restricted-tier fixtures demonstrate access filtering only and are not real credentials or documents.
