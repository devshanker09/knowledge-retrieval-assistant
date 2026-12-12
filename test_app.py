import unittest

from app.main import calculate_confidence, confidence_level
from src.pipeline import KnowledgePipeline


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pipeline = KnowledgePipeline("data/corpus.json")

    def test_v1_and_v2_retrieve_real_results(self):
        v1, _ = self.pipeline.retrieve("AX10 E-101 amber boot", pipeline_version="v1", top_k=5)
        v2, _ = self.pipeline.retrieve("AX10 E-101 amber boot", pipeline_version="v2", top_k=5)
        self.assertTrue(v1)
        self.assertTrue(v2)

    def test_agent_cannot_receive_restricted_document(self):
        evidence, _ = self.pipeline.retrieve("swollen VoltX battery", access_tier="agent", pipeline_version="v2", top_k=5)
        self.assertFalse(any(item["source_id"] == "MAN-VOLT-031" for item in evidence))

    def test_restricted_role_receives_restricted_document(self):
        evidence, _ = self.pipeline.retrieve("swollen VoltX battery", access_tier="restricted", pipeline_version="v2", top_k=5)
        self.assertTrue(any(item["source_id"] == "MAN-VOLT-031" for item in evidence))

    def test_conflict_detector_surfaces_ax10_versions(self):
        evidence, _ = self.pipeline.retrieve("compare old and new AX10 reset", access_tier="agent", pipeline_version="v2", top_k=5)
        self.assertTrue(self.pipeline.conflicts(evidence))

    def test_confidence_is_zero_when_abstained(self):
        self.assertEqual(calculate_confidence([], [], True, False, 5), 0.0)

    def test_confidence_uses_evidence_and_is_capped(self):
        evidence = [
            {"score": 0.80},
            {"score": 0.60},
            {"score": 0.40},
        ]
        confidence = calculate_confidence(evidence, [], False, False, 5)
        self.assertGreater(confidence, 0.0)
        self.assertLessEqual(confidence, 0.99)

    def test_confidence_label_ranges(self):
        self.assertEqual(confidence_level(0.80), "high")
        self.assertEqual(confidence_level(0.50), "medium")
        self.assertEqual(confidence_level(0.20), "low")

    def test_metrics_include_average_correct_and_refusal(self):
        from src.metrics import RuntimeMetrics

        metrics = RuntimeMetrics()
        metrics.record({"total_ms": 10, "retrieval_ms": 5, "reranker_ms": 2, "generation_ms": 3, "pipeline_version": "v2", "confidence": 0.8, "abstained": False, "fallback_used": False, "conflict_count": 0, "within_budget": True})
        metrics.record({"total_ms": 20, "retrieval_ms": 8, "reranker_ms": 4, "generation_ms": 8, "pipeline_version": "v2", "confidence": 0.0, "abstained": True, "fallback_used": False, "conflict_count": 0, "within_budget": True})

        snapshot = metrics.snapshot()
        self.assertEqual(snapshot["correct_count"], 1)
        self.assertEqual(snapshot["refusal_count"], 1)
        self.assertAlmostEqual(snapshot["average_confidence"], 0.4)


if __name__ == "__main__":
    unittest.main()
