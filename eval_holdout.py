import csv
import json
import os
import shutil
import time
from datetime import datetime

from dotenv import load_dotenv

from agent import TranslationAgent
from audit import audit_translation

load_dotenv()

INPUT_PATH = os.path.join(os.path.dirname(__file__), "input", "holdout.csv")
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "output", "holdout_translated.csv")
GLOSSARY_PATH = os.path.join(os.path.dirname(__file__), "data", "glossary.json")
STYLE_GUIDE = "Microsoft Writing Style Guide"

OUTPUT_FIELDS = [
    "id", "source_text", "domain", "final_translation",
    "doc_type", "tone", "profile_confidence", "profile_source",
    "status", "iterations", "critical_count", "warning_count",
    "risk", "risk_reason",
    "human_label", "edit_reason", "human_revised_translation",
]


def main():
    with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
        glossary = json.load(f)

    sources = []
    with open(INPUT_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sources.append(row)

    agent = TranslationAgent(style_guide=STYLE_GUIDE, glossary=glossary)

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    if os.path.exists(OUTPUT_PATH):
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = OUTPUT_PATH.replace(".csv", f"_{ts}.csv")
        shutil.copy2(OUTPUT_PATH, backup)
        print(f"📦 旧文件已备份至 {os.path.basename(backup)}")

    out_file = open(OUTPUT_PATH, "w", encoding="utf-8", newline="")
    writer = csv.DictWriter(out_file, fieldnames=OUTPUT_FIELDS)
    writer.writeheader()
    out_file.flush()

    total = len(sources)
    passed = needs_review = failed = 0

    for i, row in enumerate(sources):
        sid = row["id"]
        source_text = row["source_text"]
        domain = row.get("domain", "general")

        print(f"[{i+1}/{total}] {sid} 翻译中...")

        try:
            agent.state = {
                "source_text": None,
                "tm_match": None,
                "glossary_hits": None,
                "initial_translation": None,
                "quality_issues": None,
                "final_translation": None,
                "iterations": 0,
                "status": None,
            }
            result = agent.run(
                source_text,
                task_id=sid,
                doc_type=row.get("doc_type", ""),
                metadata=row,
            )
            audit_result = audit_translation(source_text, result["final_translation"])

            record = {
                "id": sid,
                "source_text": source_text,
                "domain": domain,
                "final_translation": result["final_translation"],
                "doc_type": result["doc_type"],
                "tone": result["tone"],
                "profile_confidence": result["profile_confidence"],
                "profile_source": result["profile_source"],
                "status": result["status"],
                "iterations": result["iterations"],
                "critical_count": result["critical_count"],
                "warning_count": result["warning_count"],
                "risk": audit_result["risk"],
                "risk_reason": audit_result["risk_reason"],
                "human_label": "",
                "edit_reason": "",
                "human_revised_translation": "",
            }

            if result["status"] == "passed":
                passed += 1
            elif result["status"] == "needs_review":
                needs_review += 1

        except Exception as e:
            print(f"  ✗ 失败: {e}")
            failed += 1
            record = {
                "id": sid,
                "source_text": source_text,
                "domain": domain,
                "final_translation": "",
                "doc_type": "",
                "tone": "",
                "profile_confidence": "",
                "profile_source": "",
                "status": "failed",
                "iterations": 0,
                "critical_count": 0,
                "warning_count": 0,
                "risk": "skipped",
                "risk_reason": str(e),
                "human_label": "",
                "edit_reason": "",
                "human_revised_translation": "",
            }

        writer.writerow(record)
        out_file.flush()

        print(f"  → status={record['status']}  risk={record['risk']}")

        if i < total - 1:
            time.sleep(1)

    out_file.close()

    print(f"\n── Holdout 翻译完成 ──────────────────────")
    print(f"Total: {total} | Passed: {passed} | Needs Review: {needs_review} | Failed: {failed}")
    print(f"输出文件：{OUTPUT_PATH}")
    print(f"下一步：人工审校 output/holdout_translated.csv，填写 human_label / edit_reason / human_revised_translation")


if __name__ == "__main__":
    main()
