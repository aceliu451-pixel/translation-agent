import csv
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def test_load_metrics_normalizes_human_label_aliases():
    from roi_report import load_metrics

    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "reviewed.csv")
        with open(path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["human_label"])
            writer.writeheader()
            writer.writerow({"human_label": "publishable"})
            writer.writerow({"human_label": "publishable with fix"})
            writer.writerow({"human_label": "need fix"})

        metrics = load_metrics(path)

    assert metrics.reviewed == 3
    assert metrics.publishable == 1
    assert metrics.publishable_with_polish == 1
    assert metrics.needs_fix == 1


def test_build_report_includes_roi_summary():
    from roi_report import ReviewMetrics, build_report

    report = build_report(
        metrics=ReviewMetrics(
            total=10,
            publishable=5,
            publishable_with_polish=3,
            needs_fix=2,
        ),
        monthly_units=1000,
        manual_cost_per_unit=0.30,
        ai_review_cost_per_unit=0.08,
        needs_fix_cost_per_unit=0.24,
        model_cost_per_unit=0.01,
        monthly_maintenance_cost=30.0,
    )

    assert "Monthly savings" in report
    assert "ROI" in report
