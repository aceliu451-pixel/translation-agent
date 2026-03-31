import streamlit as st
import pandas as pd
import json
import os
import csv
import io

from dotenv import load_dotenv
load_dotenv()

from agent import TranslationAgent
from audit import audit_translation
from review import build_domain_map, process_review_rows, append_to_tm, write_review_stats

BASE_DIR = os.path.dirname(__file__)
GLOSSARY_PATH = os.path.join(BASE_DIR, "data", "glossary.json")
DEFAULT_SOURCE = os.path.join(BASE_DIR, "input", "source.csv")
OUTPUT_PATH = os.path.join(BASE_DIR, "output", "translated.csv")
STYLE_GUIDE = "Microsoft Writing Style Guide"

st.set_page_config(page_title="Translation Agent", layout="wide")
st.title("Translation Agent")

# --- Session state init ---
if "stage" not in st.session_state:
    st.session_state["stage"] = 1
    st.session_state["source_df"] = None
    st.session_state["domain_map"] = {}
    st.session_state["results_df"] = None
    st.session_state["review_stats"] = None
    st.session_state["source_path"] = None

# --- Stage 1: Source Selection ---
if st.session_state["stage"] == 1:
    st.subheader("Step 1: Select Source File")

    source_option = st.radio(
        "Source file",
        ["Use default (input/source.csv)", "Upload CSV"],
        horizontal=True,
    )

    source_df = None
    if source_option == "Use default (input/source.csv)":
        if os.path.exists(DEFAULT_SOURCE):
            source_df = pd.read_csv(DEFAULT_SOURCE)
            st.session_state["source_path"] = DEFAULT_SOURCE
        else:
            st.error("Default source file not found.")
    else:
        uploaded = st.file_uploader("Upload source CSV", type=["csv"])
        if uploaded:
            source_df = pd.read_csv(uploaded)
            # Save uploaded file for domain_map lookup
            tmp_path = os.path.join(BASE_DIR, "input", "_uploaded_source.csv")
            source_df.to_csv(tmp_path, index=False)
            st.session_state["source_path"] = tmp_path

    if source_df is not None:
        st.dataframe(source_df.head(), use_container_width=True)
        if st.button("Start Translation", type="primary"):
            st.session_state["source_df"] = source_df
            st.session_state["domain_map"] = dict(
                zip(source_df["id"].astype(str), source_df.get("domain", "general"))
            )
            st.session_state["stage"] = 2
            st.rerun()

# --- Stage 2: Translation + Audit ---
elif st.session_state["stage"] == 2:
    st.subheader("Step 2: Translating & Auditing...")

    source_df = st.session_state["source_df"]
    total = len(source_df)

    with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
        glossary = json.load(f)

    agent = TranslationAgent(style_guide=STYLE_GUIDE, glossary=glossary)
    progress_bar = st.progress(0, text="Preparing...")
    status_text = st.empty()
    table_container = st.empty()

    results = []
    for i, (_, row) in enumerate(source_df.iterrows()):
        sid = str(row["id"])
        source_text = row["source_text"]

        progress_bar.progress((i) / total, text=f"Translating {i+1}/{total}...")
        status_text.text(f"Source: {source_text[:60]}...")

        agent.state = {
            "source_text": None, "tm_match": None, "glossary_hits": None,
            "initial_translation": None, "quality_issues": None,
            "final_translation": None, "iterations": 0, "status": None,
        }

        try:
            result = agent.run(source_text)
            audit_result = audit_translation(source_text, result["final_translation"])
            result.update(audit_result)
        except Exception as e:
            result = {
                "source_text": source_text, "final_translation": "",
                "status": "failed", "iterations": 0,
                "critical_count": 0, "warning_count": 0,
                "risk": "skipped", "risk_reason": str(e),
            }

        result["id"] = sid
        results.append(result)
        table_container.dataframe(pd.DataFrame(results)[
            ["id", "source_text", "final_translation", "status", "risk"]
        ], use_container_width=True)

    progress_bar.progress(1.0, text="Complete!")
    status_text.empty()

    results_df = pd.DataFrame(results)
    results_df["human_approved"] = "yes"
    results_df["human_revised_translation"] = ""
    st.session_state["results_df"] = results_df
    st.session_state["stage"] = 3
    st.rerun()
# --- Stage 3: Review + Submit ---
elif st.session_state["stage"] == 3:
    st.subheader("Step 3: Review & Submit")

    results_df = st.session_state["results_df"]

    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total", len(results_df))
    col2.metric("Passed", len(results_df[results_df["status"] == "passed"]))
    col3.metric("Needs Review", len(results_df[results_df["status"] == "needs_review"]))
    col4.metric("Risk", len(results_df[results_df["risk"] == "yes"]))

    st.markdown("---")
    st.caption("Edit the **Approve** and **Revised Translation** columns, then click Submit.")

    edited_df = st.data_editor(
        results_df[["id", "source_text", "final_translation", "status", "risk",
                     "risk_reason", "human_approved", "human_revised_translation"]],
        column_config={
            "id": st.column_config.TextColumn("ID", disabled=True),
            "source_text": st.column_config.TextColumn("Source", disabled=True, width="large"),
            "final_translation": st.column_config.TextColumn("Translation", disabled=True, width="large"),
            "status": st.column_config.TextColumn("Status", disabled=True),
            "risk": st.column_config.TextColumn("Risk", disabled=True),
            "risk_reason": st.column_config.TextColumn("Risk Reason", disabled=True),
            "human_approved": st.column_config.SelectboxColumn(
                "Approve", options=["yes", "no"], default="yes", required=True,
            ),
            "human_revised_translation": st.column_config.TextColumn(
                "Revised Translation", default="",
            ),
        },
        hide_index=True,
        use_container_width=True,
        num_rows="fixed",
    )

    col_submit, col_reset = st.columns([1, 1])

    with col_submit:
        if st.button("Submit Review", type="primary"):
            rows = edited_df.to_dict("records")
            domain_map = st.session_state["domain_map"]

            tm_entries, stats = process_review_rows(rows, domain_map)
            tm_writes = append_to_tm(tm_entries)
            write_review_stats(stats)

            # Save translated.csv
            os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
            edited_df.to_csv(OUTPUT_PATH, index=False)

            st.session_state["review_stats"] = {
                "total": stats["total"],
                "approved": stats["approved"],
                "approval_rate": stats["approval_rate"],
                "tm_writes": tm_writes,
            }
            st.session_state["stage"] = 4
            st.rerun()

    with col_reset:
        if st.button("Start New Batch"):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()

# --- Stage 4: Done ---
elif st.session_state["stage"] == 4:
    st.subheader("Done!")

    stats = st.session_state["review_stats"]
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total", stats["total"])
    col2.metric("Approved", stats["approved"])
    col3.metric("Approval Rate", stats["approval_rate"])
    col4.metric("Written to TM", stats["tm_writes"])

    # Download button
    results_df = st.session_state["results_df"]
    csv_data = results_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download translated.csv",
        data=csv_data,
        file_name="translated.csv",
        mime="text/csv",
    )

    if st.button("Start New Batch", type="primary"):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()
