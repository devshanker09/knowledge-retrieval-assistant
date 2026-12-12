import os
import time
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Query
from pydantic import BaseModel

from src.metrics import RuntimeMetrics
from src.openrouter import OpenRouterClient
from src.pipeline import KnowledgePipeline

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

ROOT = Path(__file__).resolve().parent.parent
pipeline = KnowledgePipeline(ROOT / "data" / "corpus.json")
router = OpenRouterClient()
metrics_store = RuntimeMetrics()

app = FastAPI(title="Enterprise Knowledge Retrieval Assistant", version="1.0.0")


class AskRequest(BaseModel):
    query: str
    access_tier: str = "agent"
    pipeline_version: str = "v2"
    top_k: int = 5
    reranker_cutoff: float = 0.25


@app.get("/health")
def health():
    return {"status": "ok", "pipelines": ["v1", "v2"]}


@app.get("/metrics")
def metrics():
    return metrics_store.snapshot()


@app.post("/ask")
async def ask(request: AskRequest, simulate_fallback: bool = False):
    started = time.perf_counter()
    route_reason = "simulated fallback"
    pipeline_version = request.pipeline_version if request.pipeline_version in {"v1", "v2"} else "v2"
    evidence, retrieval_ms = pipeline.retrieve(
        request.query,
        access_tier=request.access_tier,
        pipeline_version=pipeline_version,
        top_k=request.top_k,
        cutoff=request.reranker_cutoff,
    )
    conflicts = pipeline.conflicts(evidence)

    if simulate_fallback:
        answer = {
            "answer": "Fallback answer: " + " ".join(item["text"] for item in evidence[:2]) if evidence else "I don't know from the available sources.",
            "citations": [item["source_id"] for item in evidence],
            "abstained": not bool(evidence),
            "generation_ms": 0.0,
            "model": "fallback-bm25",
            "fallback_used": True,
        }
    else:
        model, route_reason = router.route(request.query)
        answer = await router.generate(model, request.query, evidence, conflicts)

    fallback_used = answer.get("fallback_used", False) or simulate_fallback
    confidence = calculate_confidence(evidence, conflicts, answer["abstained"], fallback_used, request.top_k)

    total_ms = round((time.perf_counter() - started) * 1000, 3)
    budget = int(os.getenv("RESPONSE_TIME_BUDGET_MS", "3000"))
    record = {
        "request_id": str(uuid.uuid4()),
        "pipeline_version": pipeline_version,
        "retrieval_ms": retrieval_ms,
        "reranker_ms": retrieval_ms if pipeline_version == "v2" else 0.0,
        "generation_ms": answer.get("generation_ms", 0.0),
        "total_ms": total_ms,
        "within_budget": total_ms <= budget,
        "fallback_used": fallback_used,
        "abstained": answer["abstained"],
        "router_model": answer.get("model", "fallback-bm25"),
        "citation_count": len(answer["citations"]),
        "top_k": request.top_k,
        "reranker_cutoff": request.reranker_cutoff,
        "conflict_count": len(conflicts),
        "confidence": confidence,
        "confidence_score": round(confidence * 100, 1),
        "confidence_label": confidence_level(confidence),
    }
    metrics_store.record(record)

    return {
        "answer": answer["answer"],
        "citations": answer["citations"],
        "evidence": evidence,
        "conflicts": conflicts,
        "abstained": answer["abstained"],
        "pipeline_version": pipeline_version,
        "model": answer.get("model", ""),
        "route_reason": route_reason,
        "fallback_used": fallback_used,
        "latency": {"retrieval_ms": retrieval_ms, "generation_ms": answer.get("generation_ms", 0.0), "total_ms": total_ms},
        "trace": record,
        "confidence": confidence,
        "confidence_score": round(confidence * 100, 1),
        "confidence_label": confidence_level(confidence),
    }


@app.get("/router/simulate")
def router_simulate(query: str = Query(..., min_length=3)):
    model, reason = router.route(query)
    return {"query": query, "model": model, "reason": reason}


def confidence_level(score: float) -> str:
    if score >= 0.75:
        return "high"
    if score >= 0.45:
        return "medium"
    return "low"


def calculate_confidence(evidence: list[dict], conflicts: list[str], abstained: bool, fallback_used: bool, top_k: int) -> float:
    if abstained or not evidence:
        return 0.0

    scores = [max(0.0, min(1.0, float(item.get("score", 0.0)))) for item in evidence]
    top_score = max(scores)
    average_score = sum(scores) / len(scores)
    coverage = min(len(evidence) / max(top_k, 1), 1.0)

    confidence = top_score * 0.55 + average_score * 0.25 + coverage * 0.20
    if conflicts:
        confidence -= 0.18
    if fallback_used:
        confidence -= 0.12

    return round(max(0.05, min(0.99, confidence)), 3)
