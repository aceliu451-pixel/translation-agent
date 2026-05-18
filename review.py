import argparse
import csv
import difflib
import json
import os
from datetime import datetime

from review_feedback import (
    RULE_SUGGESTIONS_PATH,
    analyze_review_feedback,
    append_rule_suggestions,
)

TM_PATH = os.path.join(os.path.dirname(__file__), "data", "tm.csv")
STATS_PATH = os.path.join(os.path.dirname(__file__), "output", "review_stats.csv")
PROMPT_DIFF_LOG_PATH = os.path.join(os.path.dirname(__file__), "data", "prompt_diff_log.jsonl")
QA_MISSED_LOG_PATH = os.path.join(os.path.dirname(__file__), "data", "qa_missed_log.jsonl")
VALID_LABELS = {"publishable", "publishable_with_polish", "needs_fix"}


def build_domain_map(source_path: str) -> dict:
    """Load source domain mapping from source CSV."""
    domain_map = {}
    with open(source_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            domain_map[row["id"]] = row.get("domain", "general")
    return domain_map


def normalize_label(row: dict) -> str:
    label = row.get("human_label", "").strip().lower()
    if label in VALID_LABELS:
        return label

    legacy_approved = row.get("human_approved", "").strip().lower()
    if legacy_approved == "yes":
        return "publishable"
    if legacy_approved == "no":
        return "needs_fix"
    return ""


def process_review_rows(rows: list, domain_map: dict) -> tuple:
    """Process reviewed rows. Returns (tm_entries, stats_dict).
    Side effects: appends to prompt_diff_log.jsonl and qa_missed_log.jsonl.
    """
    total = len(rows)
    publishable = 0
    publishable_with_polish = 0
    needs_fix = 0
    unlabeled = 0
    tm_entries = []

    for row in rows:
        label = normalize_label(row)
        human_revised = row.get("human_revised_translation", "").strip()
        source_text = row.get("source_text", "")
        agent_translation = row.get("final_translation", "")
        domain = domain_map.get(str(row.get("id", "")), "general")
        task_id = str(row.get("id", ""))
        force_submitted = str(row.get("force_submitted", "")).lower() in ("true", "1", "yes")

        if not label:
            unlabeled += 1
            continue

        if label == "publishable":
            publishable += 1
            tm_entries.append({
                "source": source_text,
                "target": agent_translation,
                "domain": domain,
                "match_score": "1.0",
            })
            # No human revision on publishable rows — no diff to log
            continue

        if label == "publishable_with_polish":
            publishable_with_polish += 1
            final_target = human_revised if human_revised else agent_translation
            tm_entries.append({
                "source": source_text,
                "target": final_target,
                "domain": domain,
                "match_score": "1.0",
            })
            # Prompt diff log: human made a revision
            if human_revised and human_revised != agent_translation:
                append_prompt_diff_log(
                    log_path=PROMPT_DIFF_LOG_PATH,
                    task_id=task_id,
                    source_text=source_text,
                    auto_translation=agent_translation,
                    human_revision=human_revised,
                    doc_type=row.get("doc_type", ""),
                    edit_reason=row.get("edit_reason", ""),
                )
                append_review_rule_suggestions(
                    task_id=task_id,
                    source_text=source_text,
                    auto_translation=agent_translation,
                    human_revision=human_revised,
                    doc_type=row.get("doc_type", ""),
                    edit_reason=row.get("edit_reason", ""),
                )
                # QA missed log: rule QA let this through but human still revised
                if force_submitted:
                    append_qa_missed_log(
                        log_path=QA_MISSED_LOG_PATH,
                        task_id=task_id,
                        auto=agent_translation,
                        human=human_revised,
                    )
            continue

        if label == "needs_fix":
            needs_fix += 1

    reviewed = publishable + publishable_with_polish + needs_fix
    zero_edit_rate = (publishable / reviewed * 100) if reviewed > 0 else 0.0
    acceptable_rate = ((publishable + publishable_with_polish) / reviewed * 100) if reviewed > 0 else 0.0
    needs_fix_rate = (needs_fix / reviewed * 100) if reviewed > 0 else 0.0

    stats = {
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total": total,
        "reviewed": reviewed,
        "unlabeled": unlabeled,
        "publishable": publishable,
        "publishable_with_polish": publishable_with_polish,
        "needs_fix": needs_fix,
        "zero_edit_rate": f"{zero_edit_rate:.1f}%",
        "acceptable_rate": f"{acceptable_rate:.1f}%",
        "needs_fix_rate": f"{needs_fix_rate:.1f}%",
    }
    return tm_entries, stats


def append_to_tm(tm_entries: list):
    """Append reviewed entries to TM CSV."""
    if not tm_entries:
        return 0
    file_exists = os.path.exists(TM_PATH)
    with open(TM_PATH, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["source", "target", "domain", "match_score"])
        if not file_exists:
            writer.writeheader()
        writer.writerows(tm_entries)
    return len(tm_entries)


def write_review_stats(stats: dict):
    """Append review stats to stats CSV."""
    fieldnames = [
        "date", "total", "reviewed", "unlabeled",
        "publishable", "publishable_with_polish", "needs_fix",
        "zero_edit_rate", "acceptable_rate", "needs_fix_rate",
    ]
    stats_exists = os.path.exists(STATS_PATH)
    rewrite_file = False

    if stats_exists:
        with open(STATS_PATH, "r", encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            header = next(reader, [])
            if header != fieldnames:
                rewrite_file = True

    if rewrite_file:
        existing_rows = []
        with open(STATS_PATH, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                existing_rows.append({
                    "date": row.get("date", ""),
                    "total": row.get("total", ""),
                    "reviewed": row.get("approved", row.get("reviewed", "")),
                    "unlabeled": row.get("unlabeled", ""),
                    "publishable": row.get("approved", row.get("publishable", "")),
                    "publishable_with_polish": row.get("publishable_with_polish", ""),
                    "needs_fix": row.get("needs_review_count", row.get("needs_fix", "")),
                    "zero_edit_rate": row.get("approval_rate", row.get("zero_edit_rate", "")),
                    "acceptable_rate": row.get("approval_rate", row.get("acceptable_rate", "")),
                    "needs_fix_rate": row.get("needs_fix_rate", ""),
                })
        with open(STATS_PATH, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for row in existing_rows:
                writer.writerow(row)
            writer.writerow(stats)
        return

    with open(STATS_PATH, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not stats_exists:
            writer.writeheader()
        writer.writerow(stats)


def _diff_summary(auto: str, human: str) -> str:
    """Generate a compact unified-diff summary between two strings."""
    auto_lines = auto.splitlines(keepends=True)
    human_lines = human.splitlines(keepends=True)
    diff = list(difflib.unified_diff(auto_lines, human_lines, lineterm=""))
    return "".join(diff) if diff else ""


def _infer_error_category(auto: str, human: str) -> str:
    """Heuristically infer the error category from the diff."""
    import re
    diff = _diff_summary(auto, human)
    if re.search(r'\{[^{}]+\}|\{\{[^{}]+\}\}|%[sd]|\$\([^)]+\)', diff):
        return "UI Format"
    if re.search(r'```', diff):
        return "UI Format"
    if re.search(r'\b(WARNING|CAUTION|NOTE|DANGER)\b', diff):
        return "UI Format"
    return "Terminology"


def append_prompt_diff_log(
    log_path: str,
    task_id: str,
    source_text: str,
    auto_translation: str,
    human_revision: str,
    doc_type: str = "",
    edit_reason: str = "",
) -> None:
    """Append one prompt diff record to the JSONL log (create if absent)."""
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    record = {
        "task_id": task_id,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source_text": source_text,
        "doc_type": doc_type,
        "edit_reason": edit_reason,
        "auto_translation": auto_translation,
        "human_revision": human_revision,
        "diff_summary": _diff_summary(auto_translation, human_revision),
    }
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def append_review_rule_suggestions(
    task_id: str,
    source_text: str,
    auto_translation: str,
    human_revision: str,
    doc_type: str = "",
    edit_reason: str = "",
) -> int:
    suggestions = analyze_review_feedback(
        task_id=task_id,
        source_text=source_text,
        auto_translation=auto_translation,
        human_revision=human_revision,
        doc_type=doc_type,
        edit_reason=edit_reason,
    )
    return append_rule_suggestions(RULE_SUGGESTIONS_PATH, suggestions)


def append_qa_missed_log(
    log_path: str,
    task_id: str,
    auto: str,
    human: str,
) -> None:
    """Append one QA missed record to the JSONL log (create if absent)."""
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    record = {
        "task_id": task_id,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "error_category": _infer_error_category(auto, human),
        "auto": auto,
        "human": human,
    }
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_review(translated_path: str, source_path: str):
    domain_map = build_domain_map(source_path)

    rows = []
    with open(translated_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)

    tm_entries, stats = process_review_rows(rows, domain_map)
    tm_writes = append_to_tm(tm_entries)
    write_review_stats(stats)

    print("\n审校批次统计：")
    print(
        f"总条数: {stats['total']} | 已标注: {stats['reviewed']} | 未标注: {stats['unlabeled']} | "
        f"免修: {stats['publishable']} ({stats['zero_edit_rate']}) | "
        f"可发布但可优化: {stats['publishable_with_polish']} | "
        f"需修订: {stats['needs_fix']} ({stats['needs_fix_rate']}) | "
        f"可发布率: {stats['acceptable_rate']} | 写入TM库: {tm_writes} 条"
    )


def main():
    parser = argparse.ArgumentParser(description="Human review processor")
    parser.add_argument("--input", required=True, help="Path to translated.csv")
    parser.add_argument("--source", required=True, help="Path to source.csv")
    args = parser.parse_args()
    run_review(args.input, args.source)


if __name__ == "__main__":
    main()
