import csv
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def test_analyze_review_feedback_extracts_capitalization_rule():
    from review_feedback import analyze_review_feedback

    suggestions = analyze_review_feedback(
        task_id="h13",
        source_text="模型蒸馏通过让小模型学习大模型的输出分布。",
        auto_translation="Model Distillation reduces inference costs.",
        human_revision="Model distillation reduces inference costs.",
        doc_type="concept",
        edit_reason="大小写",
    )

    assert suggestions
    assert suggestions[0].issue_type == "capitalization"
    assert suggestions[0].target == "concept"
    assert "sentence case" in suggestions[0].suggested_rule


def test_append_rule_suggestions_deduplicates_records():
    from review_feedback import analyze_review_feedback, append_rule_suggestions

    suggestions = analyze_review_feedback(
        task_id="h25",
        source_text="密钥管理服务避免了将凭据硬编码在配置文件中的风险。",
        auto_translation="Key Management Service eliminates hardcoding Credentials.",
        human_revision="Key management service eliminates hardcoding credentials.",
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "rule_suggestions.jsonl")
        first = append_rule_suggestions(path, suggestions)
        second = append_rule_suggestions(path, suggestions)
        with open(path, "r", encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]

    assert first > 0
    assert second == 0
    assert len(rows) == first


def test_analyze_review_csv_writes_suggestions():
    from review_feedback import analyze_review_csv

    with tempfile.TemporaryDirectory() as tmpdir:
        input_path = os.path.join(tmpdir, "reviewed.csv")
        output_path = os.path.join(tmpdir, "rule_suggestions.jsonl")
        with open(input_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "id",
                    "source_text",
                    "final_translation",
                    "human_revised_translation",
                    "doc_type",
                    "edit_reason",
                ],
            )
            writer.writeheader()
            writer.writerow(
                {
                    "id": "h22",
                    "source_text": "在 CI 环境中执行测试时，推荐使用容器化的测试运行器。",
                    "final_translation": "Use a test runner across different Submits.",
                    "human_revised_translation": "Use a test runner across different commits.",
                    "doc_type": "how_to_guide",
                    "edit_reason": "术语",
                }
            )

        written = analyze_review_csv(input_path, output_path)

    assert written == 1
