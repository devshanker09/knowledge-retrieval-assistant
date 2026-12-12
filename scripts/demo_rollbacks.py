import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.pipeline import KnowledgePipeline

pipeline = KnowledgePipeline("data/corpus.json")
query = "AX10 amber boot light E-101"

print("=== Live v2 to v1 rollback demonstration ===")
print("Query:", query)
for version in ("v2", "v1"):
    evidence, retrieval_ms = pipeline.retrieve(query, pipeline_version=version, top_k=5)
    print(version, "retrieval_ms=", retrieval_ms)
    print("  ", [(item["source_id"], item["score"]) for item in evidence])
