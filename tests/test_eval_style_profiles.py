import csv
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def test_evaluate_cases_reports_accuracy():
    from eval_style_profiles import evaluate_cases

    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "cases.csv")
        with open(path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=["id", "source_text", "expected_doc_type"],
            )
            writer.writeheader()
            writer.writerow({
                "id": "s01",
                "source_text": "在控制台中选择实例，然后单击创建安全组。",
                "expected_doc_type": "how_to_guide",
            })

        rows, metrics = evaluate_cases(path)

    assert rows[0]["match"] is True
    assert metrics["accuracy"] == 1.0
