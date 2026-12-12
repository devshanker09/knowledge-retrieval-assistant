import json
import os
from pathlib import Path
from typing import Any, cast

import httpx
import pandas as pd
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

st.set_page_config(page_title="Support Knowledge Copilot", page_icon="🛠️", layout="wide")

st.markdown("""
<style>
:root {
    --copilot-blue: #2563eb;
    --copilot-purple: #7c3aed;
    --copilot-cyan: #06b6d4;
    --panel-border: rgba(148, 163, 184, 0.20);
}

[data-testid="stAppViewContainer"] {
    background:
        radial-gradient(circle at 85% 10%, rgba(124,58,237,0.09), transparent 28%),
        linear-gradient(135deg, #f8fafc 0%, #eef2ff 55%, #f8fafc 100%);
}

[data-testid="stSidebar"] {
    min-width: 220px;
    max-width: 220px;
    background: rgba(248,250,252,0.94);
    border-right: 1px solid var(--panel-border);
}

[data-testid="stSidebar"] > div:first-child {
    padding-top: 1rem;
}

[data-testid="stHeader"] {
    background: transparent;
}

.block-container {
    max-width: 1180px;
    padding-top: 1.25rem;
    padding-bottom: 3rem;
}

h1 {
    letter-spacing: -0.035em;
}

[data-testid="stTextArea"] textarea {
    min-height: 112px;
    border: 1.5px solid transparent;
    border-radius: 18px;
    background:
        linear-gradient(#ffffff, #ffffff) padding-box,
        linear-gradient(120deg, var(--copilot-blue), var(--copilot-purple), var(--copilot-cyan)) border-box;
    box-shadow: 0 12px 32px rgba(37, 99, 235, 0.10);
    padding: 16px 18px;
    font-size: 1rem;
}

[data-testid="stTextArea"] textarea:focus {
    box-shadow: 0 14px 38px rgba(124, 58, 237, 0.16);
}

[data-testid="stButton"] > button {
    min-height: 42px;
    border-radius: 12px;
    border: 1px solid rgba(148, 163, 184, 0.28);
    font-weight: 650;
    transition: transform 160ms ease, box-shadow 160ms ease, border-color 160ms ease;
}

[data-testid="stButton"] > button:hover {
    transform: translateY(-1px);
    border-color: rgba(37, 99, 235, 0.45);
    box-shadow: 0 8px 20px rgba(37, 99, 235, 0.10);
}

[data-testid="stButton"] > button[kind="primary"] {
    color: white;
    border: none;
    background: linear-gradient(120deg, var(--copilot-blue), var(--copilot-purple));
    box-shadow: 0 8px 20px rgba(37, 99, 235, 0.18);
}

[data-testid="stMetric"] {
    background: rgba(255,255,255,0.78);
    border: 1px solid var(--panel-border);
    border-radius: 14px;
    padding: 12px 14px;
    box-shadow: 0 6px 18px rgba(15, 23, 42, 0.05);
}

[data-testid="stDataFrame"] {
    border: 1px solid var(--panel-border);
    border-radius: 14px;
    overflow: hidden;
    background: white;
}

[data-testid="stExpander"] {
    border: 1px solid var(--panel-border);
    border-radius: 14px;
    background: rgba(255,255,255,0.76);
}

[data-testid="stTabs"] [role="tablist"] {
    gap: 8px;
}

[data-testid="stTabs"] [role="tab"] {
    border-radius: 10px 10px 0 0;
    padding: 8px 14px;
}

[data-testid="stAlert"] {
    border-radius: 14px;
}
</style>
""", unsafe_allow_html=True)

if "last_result" not in st.session_state:
    st.session_state.last_result = None

st.markdown("""
<div style="display:flex;align-items:center;gap:10px;margin-bottom:-4px">
  <div style="width:38px;height:38px;border-radius:12px;background:linear-gradient(135deg,#2563eb,#7c3aed);display:flex;align-items:center;justify-content:center;font-size:20px;color:white;box-shadow:0 8px 18px rgba(37,99,235,.16)">✦</div>
  <div>
    <div style="font-size:1.55rem;font-weight:760;letter-spacing:-.025em">Support Knowledge Copilot</div>
    <div style="color:#64748b;font-size:.88rem">Grounded evidence · Agent review · No unsupported claims</div>
  </div>
</div>
""", unsafe_allow_html=True)

with st.container(border=True):
    st.markdown("#### Ask a support question")
    query = st.text_area(
        "Support question",
        value="",
        label_visibility="collapsed",
        placeholder="Ask a support question… Try “AX10 amber boot light and E-101”",
        height=108,
    )

button_col, clear_col, spacer = st.columns([0.9, 0.9, 5.2])
with button_col:
    submitted = st.button("Draft answer", type="primary", width="stretch")

with clear_col:
    if st.button("Clear", width="stretch"):
        st.session_state.last_result = None
        st.rerun()

with st.sidebar:
    st.markdown("### Retrieval controls")
    pipeline_version = st.selectbox("Pipeline version", ["v2", "v1"], help="v1 is dense retrieval; v2 adds BM25, fusion, and reranking.")
    access_tier = st.selectbox("Agent access tier", ["agent", "restricted"])
    top_k = st.slider("Evidence chunks", 1, 10, 5)
    cutoff = st.slider("Relevance cutoff", 0.0, 1.0, 0.25, 0.05)
    simulate_fallback = st.toggle("Simulate fallback", value=False)

    st.divider()
    st.markdown("### Live systems")
    try:
        health = httpx.get(f"{API_URL}/health", timeout=3).json()
        st.success("API connected")
        st.caption("Pipelines: " + ", ".join(health["pipelines"]))
    except Exception:
        st.error("API unavailable")

if submitted:
    if not query.strip():
        st.warning("Enter a support question.")
    else:
        with st.spinner("Retrieving evidence and drafting the answer..."):
            try:
                response = httpx.post(
                    f"{API_URL}/ask",
                    params={"simulate_fallback": str(simulate_fallback).lower()},
                    json={"query": query, "access_tier": access_tier, "pipeline_version": pipeline_version, "top_k": top_k, "reranker_cutoff": cutoff},
                    timeout=20,
                )
                response.raise_for_status()
                st.session_state.last_result = response.json()
            except httpx.TimeoutException:
                st.error("The API timed out. Retry or enable simulated fallback.")
            except httpx.HTTPError as exc:
                st.error(f"The API returned an error: {exc}")
            except Exception as exc:
                st.error(f"Cannot reach the API at {API_URL}: {exc}")

result = st.session_state.last_result
if result:
    status_col, route_col, pipeline_col, confidence_col = st.columns(4)
    status_col.metric("Answer status", "Abstained" if result["abstained"] else "Review required")
    route_col.metric("Pipeline", result["pipeline_version"])
    pipeline_col.metric("Model", result["model"] or "evidence fallback")
    confidence_score = result.get("confidence_score")
    if confidence_score is None:
        confidence_score = round(result.get("confidence", 0.0) * 100, 1)
    confidence_col.metric(
        "Confidence",
        f'{confidence_score:.1f}%' if isinstance(confidence_score, (int, float)) else str(confidence_score),
        result.get("confidence_label", "").title() if result.get("confidence_label") else None,
    )

    if result["abstained"]:
        st.warning("I don't know from the available sources. Human review is required.")
    else:
        st.markdown("### Agent draft")
        st.markdown(result["answer"])

    citation_col, conflict_col = st.columns(2)
    with citation_col:
        st.markdown("### Citations")
        if result["citations"]:
            for citation in result["citations"]:
                st.markdown(f"- `{citation}`")
        else:
            st.caption("No citations; evidence was insufficient.")

    with conflict_col:
        st.markdown("### Conflicts")
        if result["conflicts"]:
            for conflict in result["conflicts"]:
                st.warning(conflict)
        else:
            st.caption("No conflicting versions detected.")

    st.markdown("### Retrieved evidence")
    if result["evidence"]:
        evidence_rows = [{
            "Source": item["source_id"],
            "Title": item["title"],
            "Type": item["source_type"],
            "Version": item["version"] or "—",
            "Score": item["score"],
        } for item in result["evidence"]]
        st.dataframe(pd.DataFrame(evidence_rows), width="stretch", hide_index=True)
    else:
        st.info("No evidence passed the access and relevance filters.")

    with st.expander("Routing and runtime trace"):
        st.write({
            "route_reason": result["route_reason"],
            "fallback_used": result["fallback_used"],
            "latency_ms": result["latency"],
            "trace": result["trace"],
        })

st.divider()
metric_col, router_col = st.columns([1.4, 1])

with metric_col:
    if st.button("Refresh runtime metrics", width="stretch"):
        try:
            st.session_state.live_metrics = httpx.get(f"{API_URL}/metrics", timeout=5).json()
        except Exception as exc:
            st.error(f"Could not load metrics: {exc}")

with router_col:
    if st.button("Show router decision", width="stretch"):
        try:
            sample = httpx.get(f"{API_URL}/router/simulate", params={"query": query or "AX10 E-101 error"}, timeout=5).json()
            st.info(f"Model: `{sample['model']}` — {sample['reason']}")
        except Exception as exc:
            st.error(f"Could not load router decision: {exc}")

if "live_metrics" not in st.session_state:
    try:
        st.session_state.live_metrics = httpx.get(f"{API_URL}/metrics", timeout=5).json()
    except Exception:
        st.session_state.live_metrics = {"request_count": 0}

live_metrics = cast(dict[str, Any], st.session_state.live_metrics if isinstance(st.session_state.live_metrics, dict) else {"request_count": 0})
if live_metrics.get("request_count", 0) > 0:
    st.markdown("### Runtime performance")

    cards = st.columns(8)
    cards[0].metric("Requests", live_metrics["request_count"])
    cards[1].metric("Avg latency", f'{live_metrics["average_latency_ms"]:.1f} ms')
    cards[2].metric("P95 latency", f'{live_metrics["p95_latency_ms"]:.1f} ms')
    cards[3].metric("Within budget", f'{live_metrics["within_budget_rate"] * 100:.1f}%')
    cards[4].metric("Fallback rate", f'{live_metrics["fallback_rate"] * 100:.1f}%')
    cards[5].metric("Average confidence", f'{live_metrics.get("average_confidence", 0) * 100:.1f}%')
    cards[6].metric("Correct", f'{live_metrics.get("correct_count", 0)} ({live_metrics.get("correct_rate", 0) * 100:.1f}%)')
    cards[7].metric("Refusal", f'{live_metrics.get("refusal_count", 0)} ({live_metrics.get("refusal_rate", 0) * 100:.1f}%)')

    history = pd.DataFrame(live_metrics["history"])
    chart_col, stage_col = st.columns([2, 1])

    with chart_col:
        st.markdown("#### Response latency over time")
        st.line_chart(history.set_index("request")[["retrieval_ms", "generation_ms", "total_ms"]])

        outcome_df = pd.DataFrame({
            "Outcome": ["Average confidence", "Correct", "Refusal"],
            "Rate": [
                live_metrics.get("average_confidence", 0) * 100,
                live_metrics.get("correct_rate", 0) * 100,
                live_metrics.get("refusal_rate", 0) * 100,
            ],
        })
        st.markdown("#### Answer quality outcomes")
        st.bar_chart(outcome_df.set_index("Outcome"), y_label="Percent", horizontal=True)

    with stage_col:
        st.markdown("#### Average stage latency")
        stage = live_metrics["stage_latency"]
        stage_df = pd.DataFrame({
            "Stage": ["Retrieval", "Reranker", "Generation"],
            "Average ms": [stage["retrieval_avg_ms"], stage["reranker_avg_ms"], stage["generation_avg_ms"]],
            "P95 ms": [stage["retrieval_p95_ms"], stage["reranker_p95_ms"], stage["generation_p95_ms"]],
        })
        st.dataframe(stage_df, width="stretch", hide_index=True)
        st.bar_chart(stage_df.set_index("Stage")[["Average ms", "P95 ms"]])

    pipeline = live_metrics["pipeline_breakdown"]
    if pipeline:
        st.markdown("#### Pipeline comparison")
        pipeline_rows = []
        for name, values in pipeline.items():
            pipeline_rows.append({
                "Pipeline": name,
                "Requests": values["requests"],
                "Average ms": values["average_total_ms"],
                "P95 ms": values["p95_total_ms"],
                "Fallbacks": values["fallback_count"],
                "Abstentions": values["abstention_count"],
                "Average confidence": round(values.get("average_confidence", 0) * 100, 1),
                "Correct": values.get("correct_count", 0),
                "Refusal": values.get("refusal_count", 0),
            })
        pipeline_df = pd.DataFrame(pipeline_rows)
        st.dataframe(pipeline_df, width="stretch", hide_index=True)
        st.bar_chart(pipeline_df.set_index("Pipeline")[["Average ms", "P95 ms"]])

    st.markdown("#### Detailed request history")
    st.dataframe(history, width="stretch", hide_index=True)
else:
    st.info("No runtime requests yet. Submit a question to populate performance graphs.")

st.divider()
golden_tab, evaluation_tab = st.tabs(["Golden Dataset", "Evaluation Results"])

with golden_tab:
    st.markdown("### Golden evaluation dataset")
    golden_path = Path(__file__).resolve().parent.parent / "data" / "golden_set.jsonl"
    cases = []
    if golden_path.exists():
        for line in golden_path.read_text().splitlines():
            if line.strip():
                cases.append(json.loads(line))

    if cases:
        search = st.text_input("Search golden cases", placeholder="Query, source ID, access tier, or case ID")
        rows = []
        for case in cases:
            expected = ", ".join(case.get("expected_source_ids", [])) or "None"
            rows.append({
                "ID": case["id"],
                "Question": case["query"],
                "Expected sources": expected,
                "Access tier": case["access_tier"],
                "Abstention allowed": "Yes" if case["acceptable_abstention"] else "No",
            })

        golden_df = pd.DataFrame(rows)
        if search.strip():
            needle = search.strip().lower()
            golden_df = golden_df[
golden_df.apply(lambda row: needle in " ".join(row.astype(str)).lower(), axis=1)
            ]

        st.caption(f"Showing {len(golden_df)} of {len(cases)} golden cases")
        st.dataframe(golden_df, width="stretch", hide_index=True)

        selected_id = st.selectbox("Inspect case", [row["ID"] for row in rows])
        selected = next(case for case in cases if case["id"] == selected_id)
        st.json(selected)
    else:
        st.warning("Golden dataset file was not found.")

with evaluation_tab:
    st.markdown("### Held-out evaluation summary")
    results_path = Path(__file__).resolve().parent.parent / "eval" / "results.md"
    if results_path.exists():
        st.markdown(results_path.read_text())
    else:
        st.warning("Evaluation results file was not found.")
