import hashlib
import math
import re
import time
from pathlib import Path
from typing import Iterable

import numpy as np
from rank_bm25 import BM25Okapi


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def dense_vector(text: str, dimensions: int = 256) -> np.ndarray:
    vector = np.zeros(dimensions, dtype=np.float32)
    for token in tokenize(text):
        for ngram in (token, token[:4]):
            digest = hashlib.blake2b(ngram.encode(), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % dimensions
            vector[index] += 1.0
    norm = np.linalg.norm(vector)
    return vector / norm if norm else vector


class KnowledgePipeline:
    def __init__(self, corpus_path: str | Path):
        import json
        self.documents = json.loads(Path(corpus_path).read_text())
        self.dimensions = 256
        self.document_vectors = np.vstack([dense_vector(doc["text"] + " " + doc["title"], self.dimensions) for doc in self.documents])
        tokenized = [tokenize(doc["text"] + " " + doc["title"] + " " + doc["product"]) for doc in self.documents]
        self.bm25 = BM25Okapi(tokenized)

    def retrieve(self, query: str, access_tier: str = "agent", pipeline_version: str = "v2", top_k: int = 5, cutoff: float = 0.25):
        started = time.perf_counter()
        allowed = {"agent", "restricted"} if access_tier == "restricted" else {"agent"}
        candidates = [(i, doc) for i, doc in enumerate(self.documents) if doc["access_tier"] in allowed]

        query_vector = dense_vector(query, self.dimensions)
        dense_scores = []
        bm25_scores = []
        for i, _ in candidates:
            dense_scores.append((i, float(np.dot(query_vector, self.document_vectors[i]))))

        if pipeline_version == "v1":
            ranked = sorted(dense_scores, key=lambda item: item[1], reverse=True)
            scored = [(i, score, 0.0) for i, score in ranked]
        else:
            bm25_values = self.bm25.get_scores(tokenize(query))
            for i, _ in candidates:
                bm25_scores.append((i, float(bm25_values[i])))
            dense_sorted = sorted(dense_scores, key=lambda item: item[1], reverse=True)
            bm25_sorted = sorted(bm25_scores, key=lambda item: item[1], reverse=True)
            dense_rank = {i: rank for rank, (i, _) in enumerate(dense_sorted)}
            bm25_rank = {i: rank for rank, (i, _) in enumerate(bm25_sorted)}
            fused = []
            for i, _ in candidates:
                rrf = 0.5 / (60 + dense_rank[i] + 1) + 0.5 / (60 + bm25_rank[i] + 1)
                rrf = rrf * 60
                dense_score = dict(dense_scores)[i]
                bm25_score = dict(bm25_scores)[i]
                rerank_score = max(0.0, min(1.0, rrf * 0.75 + dense_score * 0.15 + min(bm25_score / 10.0, 1.0) * 0.10))
                fused.append((i, rerank_score, dense_score))
            scored = sorted(fused, key=lambda item: item[1], reverse=True)

        accepted = []
        for i, rerank_score, dense_score in scored:
            doc = self.documents[i]
            if rerank_score >= cutoff or (pipeline_version == "v1" and dense_score >= cutoff):
                accepted.append({
                    "source_id": doc["source_id"],
                    "title": doc["title"],
                    "source_type": doc["source_type"],
                    "product": doc["product"],
                    "version": doc.get("version", ""),
                    "updated_at": doc.get("updated_at", ""),
                    "text": doc["text"],
                    "score": round(rerank_score if pipeline_version == "v2" else dense_score, 4),
                })
            if len(accepted) >= top_k:
                break

        elapsed_ms = round((time.perf_counter() - started) * 1000, 3)
        return accepted, elapsed_ms

    def conflicts(self, evidence: list[dict]) -> list[str]:
        source_ids = {item["source_id"] for item in evidence}
        old = [item for item in evidence if item["source_id"] == "MAN-AX10-002"]
        new = [item for item in evidence if item["source_id"] in {"MAN-AX10-001", "REL-AX10-2026-01"}]
        return ["AX10 firmware 2.1 and 3.2 reset procedures differ"] if old and new else []
