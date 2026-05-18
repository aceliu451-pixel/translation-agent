import csv
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def test_build_structured_termbase_merges_glossary_and_rules():
    from tools.term_assets import build_structured_termbase

    structured = build_structured_termbase(
        glossary={
            "实例": "instance",
            "后端服务器组": "Backend Server Group [待确认]",
        },
        rule_termbase={
            "实例": {
                "preferred": "instance",
                "forbidden": ["server instance"],
            }
        },
    )

    assert structured["实例"]["preferred"] == "instance"
    assert structured["实例"]["forbidden"] == ["server instance"]
    assert structured["实例"]["review_status"] == "confirmed"
    assert structured["后端服务器组"]["preferred"] == "Backend Server Group"
    assert structured["后端服务器组"]["confidence"] == "medium"
    assert structured["后端服务器组"]["review_status"] == "pending_review"


def test_pending_terms_returns_confirmation_queue_rows():
    from tools.term_assets import build_structured_termbase, pending_terms

    structured = build_structured_termbase(
        glossary={"召回质量": "recall quality [待确认]"},
        rule_termbase={},
    )
    rows = pending_terms(structured)

    assert len(rows) == 1
    assert rows[0]["term"] == "召回质量"
    assert rows[0]["status"] == "pending"


def test_append_term_review_queue_deduplicates_pending_terms():
    from tools.term_assets import append_term_review_queue

    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "term_review_queue.csv")
        first = append_term_review_queue(
            queue_path=path,
            term="召回质量",
            suggested_translation="recall quality",
            confidence="medium",
            lookup_source="test",
            reason="unit test",
        )
        second = append_term_review_queue(
            queue_path=path,
            term="召回质量",
            suggested_translation="recall quality",
            confidence="medium",
            lookup_source="test",
            reason="unit test",
        )

        with open(path, "r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))

    assert first is True
    assert second is False
    assert len(rows) == 1
