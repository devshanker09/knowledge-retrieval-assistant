import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.openrouter import OpenRouterClient

router = OpenRouterClient()
queries = [
    "What is AX10 error E-101?",
    "Compare the old and new AX10 reset procedures",
    "Why is NovaNet dropping packets after a move?",
]
print("=== Deterministic model-router simulation ===")
for query in queries:
    model, reason = router.route(query)
    print({"query": query, "model": model, "reason": reason})
