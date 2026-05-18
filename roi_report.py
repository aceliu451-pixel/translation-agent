from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass


@dataclass
class ReviewMetrics:
    total: int
    publishable: int
    publishable_with_polish: int
    needs_fix: int

    @property
    def reviewed(self) -> int:
        return self.publishable + self.publishable_with_polish + self.needs_fix

    @property
    def zero_edit_rate(self) -> float:
        return self.publishable / self.reviewed if self.reviewed else 0.0

    @property
    def acceptable_rate(self) -> float:
        if not self.reviewed:
            return 0.0
        return (self.publishable + self.publishable_with_polish) / self.reviewed

    @property
    def needs_fix_rate(self) -> float:
        return self.needs_fix / self.reviewed if self.reviewed else 0.0


def load_metrics(path: str) -> ReviewMetrics:
    with open(path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"No rows found in {path}")

    total = len(rows)
    publishable = publishable_with_polish = needs_fix = 0
    for row in rows:
        label = normalize_label(row.get("human_label", ""))
        if label == "publishable":
            publishable += 1
        elif label == "publishable_with_polish":
            publishable_with_polish += 1
        elif label == "needs_fix":
            needs_fix += 1

    return ReviewMetrics(
        total=total,
        publishable=publishable,
        publishable_with_polish=publishable_with_polish,
        needs_fix=needs_fix,
    )


def normalize_label(label: str) -> str:
    normalized = label.strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "publishable": "publishable",
        "approved": "publishable",
        "yes": "publishable",
        "publishable_with_polish": "publishable_with_polish",
        "publishable_with_fix": "publishable_with_polish",
        "with_fix": "publishable_with_polish",
        "needs_fix": "needs_fix",
        "need_fix": "needs_fix",
        "needs_review": "needs_fix",
        "no": "needs_fix",
    }
    return aliases.get(normalized, "")


def money(value: float) -> str:
    return f"${value:,.2f}"


def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def build_report(
    metrics: ReviewMetrics,
    monthly_units: int,
    manual_cost_per_unit: float,
    ai_review_cost_per_unit: float,
    needs_fix_cost_per_unit: float,
    model_cost_per_unit: float,
    monthly_maintenance_cost: float,
) -> str:
    manual_baseline = monthly_units * manual_cost_per_unit

    publishable_units = monthly_units * metrics.zero_edit_rate
    polish_units = monthly_units * (
        metrics.publishable_with_polish / metrics.reviewed if metrics.reviewed else 0.0
    )
    fix_units = monthly_units * metrics.needs_fix_rate

    ai_review_cost = (publishable_units + polish_units) * ai_review_cost_per_unit
    rework_cost = fix_units * needs_fix_cost_per_unit
    model_cost = monthly_units * model_cost_per_unit
    workflow_cost = ai_review_cost + rework_cost + model_cost + monthly_maintenance_cost

    savings = manual_baseline - workflow_cost
    roi = savings / workflow_cost if workflow_cost else 0.0
    payback = workflow_cost / savings if savings > 0 else 0.0

    return f"""# Translation Agent ROI Report

## Input Metrics

- Reviewed rows: {metrics.reviewed} / {metrics.total}
- Zero-edit rate: {pct(metrics.zero_edit_rate)}
- Acceptable rate: {pct(metrics.acceptable_rate)}
- Needs-fix rate: {pct(metrics.needs_fix_rate)}
- Monthly translation units: {monthly_units:,}

## Cost Assumptions

- Manual baseline cost per unit: {money(manual_cost_per_unit)}
- AI-assisted review cost per acceptable unit: {money(ai_review_cost_per_unit)}
- Rework cost per needs-fix unit: {money(needs_fix_cost_per_unit)}
- Model cost per unit: {money(model_cost_per_unit)}
- Monthly maintenance cost: {money(monthly_maintenance_cost)}

## Monthly Cost Comparison

| Item | Cost |
| ---- | ----: |
| Manual baseline | {money(manual_baseline)} |
| AI review | {money(ai_review_cost)} |
| Needs-fix rework | {money(rework_cost)} |
| Model usage | {money(model_cost)} |
| Maintenance | {money(monthly_maintenance_cost)} |
| AI workflow total | {money(workflow_cost)} |

## ROI

- Monthly savings: {money(savings)}
- ROI: {pct(roi)}
- Payback ratio: {payback:.2f} months of workflow cost per month of savings

## Interpretation

The workflow creates ROI when the combined cost of AI generation, human review,
rework, and maintenance is lower than the full manual translation and review
baseline. The strongest long-term value is asset compounding: reviewed outputs
feed translation memory and human edits feed prompt/rule improvements, so later
batches should require less review effort if the domain stays consistent.
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Estimate translation workflow ROI.")
    parser.add_argument("--input", default="output/holdout_translated.csv")
    parser.add_argument("--monthly-units", type=int, default=10000)
    parser.add_argument("--manual-cost-per-unit", type=float, default=0.30)
    parser.add_argument("--ai-review-cost-per-unit", type=float, default=0.08)
    parser.add_argument("--needs-fix-cost-per-unit", type=float, default=0.24)
    parser.add_argument("--model-cost-per-unit", type=float, default=0.01)
    parser.add_argument("--monthly-maintenance-cost", type=float, default=300.0)
    parser.add_argument("--output", default="eval/roi-report.md")
    args = parser.parse_args()

    metrics = load_metrics(args.input)
    report = build_report(
        metrics=metrics,
        monthly_units=args.monthly_units,
        manual_cost_per_unit=args.manual_cost_per_unit,
        ai_review_cost_per_unit=args.ai_review_cost_per_unit,
        needs_fix_cost_per_unit=args.needs_fix_cost_per_unit,
        model_cost_per_unit=args.model_cost_per_unit,
        monthly_maintenance_cost=args.monthly_maintenance_cost,
    )

    with open(args.output, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"ROI report written to: {args.output}")


if __name__ == "__main__":
    main()
