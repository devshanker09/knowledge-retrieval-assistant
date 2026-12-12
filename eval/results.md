# Evaluation Results

Evaluated the 10-case synthetic golden set using the same corpus and held-out development cases. Values below are actual outputs from `python -m src.evaluate` on December 12, 2026.

| KPI | v1 dense | v2 hybrid + reranking |
|---|---:|---:|
| Precision@5 | 0.5217 | 0.2800 |
| Recall@5 | 0.6833 | 0.7667 |
| Golden cases | 10 | 10 |
| Safe abstention cases retrieved | 0 | 0 |
| P95 retrieval latency | 0.163 ms | 0.388 ms |
| Hallucination rate proxy | 0.0000 | 0.0000 |
| Citation accuracy proxy | 1.0000 | 1.0000 |
| Agent override rate proxy | 0.1500 | 0.1500 |

## Interpretation

- v2 improved retrieval recall from 0.6833 to 0.7667.
- v1 had stronger precision@5 (0.5217 versus 0.2800) on this small synthetic set.
- P95 retrieval latency stayed below 1 ms for both versions in the local environment.
- The live OpenRouter sample used `anthropic/claude-haiku-5.5`; hosted generation was 2421.714 ms, and total response time was 2422.539 ms, within the configured 3000 ms target.
- Hallucination, citation, and override values are explicitly labeled as proxies because the final build has not yet collected human-review answers or a hosted-model answer audit. A production-grade final submission should replace proxies with human-annotated answer judgments.

## Is this score industry-ready?

No fixed universal benchmark applies. The 10-case synthetic set is too small for a production claim.

- **Recall@5 of 0.7667:** moderate and useful as a starting baseline. For support systems, recall should generally remain high enough that the answer evidence is normally present.
- **Precision@5 of 0.2800:** weak to moderate. Returning 5 evidence slots with many irrelevant or marginal sources creates noisy context and a poor agent experience.
- **v1 precision of 0.5217 versus v2 precision of 0.2800:** v2 is currently better for recall but worse for precision. v2 needs reranker cutoffs, metadata filters, source-specific tuning, and a larger golden set before it should replace v1.
- **P95 retrieval latency under 1 ms:** good for local in-process retrieval, but not a complete production latency claim because it excludes network and generation variability.
- **2422 ms end-to-end hosted sample:** within the 3000 ms demo budget, but one sample is not a P95 and does not establish production performance.

Recommended demo position: v2 is a better recall-oriented search baseline, while v1 is currently the precision winner on this synthetic set. Do not claim broad industry suitability; report the numbers as a 10-case prototype result and continue tuning against a held-out set.

## Run the evaluation

```bash
.venv/bin/python -m src.evaluate
```

## Threshold and tuning setup

- Development cutoff: 0.25.
- Retrieval depth: 5 final evidence chunks.
- v2 fusion: 50% dense / 50% sparse reciprocal-rank fusion, followed by a local combined rerank score.
- v1: pure hashed-vector cosine retrieval.
- Access filtering happens before ranking.
