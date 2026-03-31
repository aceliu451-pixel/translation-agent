import argparse
import csv
import os
from datetime import datetime

TM_PATH = os.path.join(os.path.dirname(__file__), "data", "tm.csv")
STATS_PATH = os.path.join(os.path.dirname(__file__), "output", "review_stats.csv")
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
    """Process reviewed rows. Returns (tm_entries, stats_dict)."""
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
            continue

        if label == "publishable_with_polish":
            publishable_with_polish += 1
            tm_entries.append({
                "source": source_text,
                "target": human_revised if human_revised else agent_translation,
                "domain": domain,
                "match_score": "1.0",
            })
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
