import time
from threading import Lock


class RuntimeMetrics:
    def __init__(self):
        self.lock = Lock()
        self.requests = []

    def record(self, record: dict):
        with self.lock:
            self.requests.append(record)

    def snapshot(self):
        with self.lock:
            records = list(self.requests)

        if not records:
            return {
                "request_count": 0,
                "average_latency_ms": 0,
                "p95_latency_ms": 0,
                "fallback_count": 0,
                "abstention_count": 0,
                "requests_within_budget": 0,
                "fallback_rate": 0,
                "abstention_rate": 0,
                "within_budget_rate": 0,
                "average_confidence": 0,
                "correct_count": 0,
                "refusal_count": 0,
                "correct_rate": 0,
                "refusal_rate": 0,
                "stage_latency": {"retrieval_avg_ms": 0, "reranker_avg_ms": 0, "generation_avg_ms": 0},
                "pipeline_breakdown": {},
                "history": [],
            }

        def percentile(values, percentile_value):
            ordered = sorted(float(value) for value in values)
            if not ordered:
                return 0
            index = max(0, math_ceil(len(ordered) * percentile_value) - 1)
            return ordered[index]

        total_latencies = [item.get("total_ms", 0) for item in records]
        retrieval_latencies = [item.get("retrieval_ms", 0) for item in records]
        generation_latencies = [item.get("generation_ms", 0) for item in records]
        reranker_latencies = [item.get("reranker_ms", 0) for item in records]

        pipeline_breakdown = {}
        for version in ("v1", "v2"):
            version_records = [item for item in records if item.get("pipeline_version") == version]
            if version_records:
                pipeline_breakdown[version] = {
                    "requests": len(version_records),
                    "average_total_ms": round(sum(item.get("total_ms", 0) for item in version_records) / len(version_records), 3),
                    "p95_total_ms": percentile([item.get("total_ms", 0) for item in version_records], 0.95),
                    "fallback_count": sum(bool(item.get("fallback_used")) for item in version_records),
                    "abstention_count": sum(bool(item.get("abstained")) for item in version_records),
                    "average_confidence": round(sum(float(item.get("confidence", 0.0)) for item in version_records) / len(version_records), 4),
                    "correct_count": sum(1 for item in version_records if not bool(item.get("abstained")) and not bool(item.get("fallback_used")) and not int(item.get("conflict_count", 0))),
                    "refusal_count": sum(bool(item.get("abstained")) for item in version_records),
                }

        count = len(records)
        fallback_count = sum(bool(item.get("fallback_used")) for item in records)
        abstention_count = sum(bool(item.get("abstained")) for item in records)
        within_budget_count = sum(bool(item.get("within_budget")) for item in records)
        confidence_values = [float(item.get("confidence", 0.0)) for item in records]
        average_confidence = round(sum(confidence_values) / count, 4)
        refusal_count = abstention_count
        correct_count = sum(
            1 for item in records
            if not bool(item.get("abstained"))
            and not bool(item.get("fallback_used"))
            and not int(item.get("conflict_count", 0))
        )

        history = []
        for index, item in enumerate(records, start=1):
            history.append({
                "request": index,
                "total_ms": round(float(item.get("total_ms", 0)), 3),
                "retrieval_ms": round(float(item.get("retrieval_ms", 0)), 3),
                "reranker_ms": round(float(item.get("reranker_ms", 0)), 3),
                "generation_ms": round(float(item.get("generation_ms", 0)), 3),
                "pipeline": item.get("pipeline_version", "unknown"),
                "fallback": bool(item.get("fallback_used")),
                "abstained": bool(item.get("abstained")),
                "confidence": round(float(item.get("confidence", 0.0)), 4),
                "correct": not bool(item.get("abstained")) and not bool(item.get("fallback_used")) and not int(item.get("conflict_count", 0)),
                "refusal": bool(item.get("abstained")),
            })

        return {
            "request_count": count,
            "average_latency_ms": round(sum(total_latencies) / count, 3),
            "p95_latency_ms": percentile(total_latencies, 0.95),
            "fallback_count": fallback_count,
            "abstention_count": abstention_count,
            "requests_within_budget": within_budget_count,
            "fallback_rate": round(fallback_count / count, 4),
            "abstention_rate": round(abstention_count / count, 4),
            "within_budget_rate": round(within_budget_count / count, 4),
            "average_confidence": average_confidence,
            "correct_count": correct_count,
            "refusal_count": refusal_count,
            "correct_rate": round(correct_count / count, 4),
            "refusal_rate": round(refusal_count / count, 4),
            "stage_latency": {
                "retrieval_avg_ms": round(sum(retrieval_latencies) / count, 3),
                "retrieval_p95_ms": percentile(retrieval_latencies, 0.95),
                "reranker_avg_ms": round(sum(reranker_latencies) / count, 3),
                "reranker_p95_ms": percentile(reranker_latencies, 0.95),
                "generation_avg_ms": round(sum(generation_latencies) / count, 3),
                "generation_p95_ms": percentile(generation_latencies, 0.95),
            },
            "pipeline_breakdown": pipeline_breakdown,
            "history": history,
        }


def math_ceil(value: float) -> int:
    return int(value) if value >= int(value) else int(value) + 1
