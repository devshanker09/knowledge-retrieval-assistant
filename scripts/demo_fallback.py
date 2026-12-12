import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.pipeline import KnowledgePipeline

pipeline = KnowledgePipeline("data/corpus.json")
query = "AX10 E-101"

evidence, _ = pipeline.retrieve(query, pipeline_version="v2", top_k=3)
print("=== Simulated primary failure ===")
print("Primary retriever/model: FAILED (simulated timeout)")
print("Fallback: BM25-style evidence retrieval")
for item in evidence:
    print("-", item["source_id"], item["title"])
print("Safe bounded response:", " ".join(item["text"] for item in evidence[:2])[:500])
