import csv
import json
import os

from dotenv import load_dotenv

from agent import TranslationAgent

load_dotenv()

INPUT_PATH = os.path.join(os.path.dirname(__file__), "input", "source.csv")
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "output", "translated.csv")
GLOSSARY_PATH = os.path.join(os.path.dirname(__file__), "data", "glossary.json")

STYLE_GUIDE = "Microsoft Writing Style Guide"


def main():
    # Load glossary
    with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
        glossary = json.load(f)

    # Load source sentences
    sources = []
    with open(INPUT_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sources.append(row)

    agent = TranslationAgent(style_guide=STYLE_GUIDE, glossary=glossary)

    results = []
    passed = 0
    needs_review = 0
    failed = 0
    total_iterations = 0
    total_warnings = 0

    output_fields = [
        "id", "source_text", "final_translation", "status",
        "doc_type", "tone", "profile_confidence", "profile_source",
        "iterations", "critical_count", "warning_count",
        "force_submitted",
        "human_label", "edit_reason", "human_revised_translation",
    ]

    for row in sources:
        sid = row["id"]
        source_text = row["source_text"]
        print(f"\n[{sid}] 翻译中: {source_text[:40]}...")

        try:
            # Reset agent state for each sentence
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
            result["id"] = sid
            result["human_label"] = ""
            result["edit_reason"] = ""
            result["human_revised_translation"] = ""

            if result["status"] == "passed":
                passed += 1
            elif result["status"] == "needs_review":
                needs_review += 1

            total_iterations += result["iterations"]
            total_warnings += result["warning_count"]
            results.append(result)
            print(f"  → {result['status']} | iterations: {result['iterations']} | critical: {result['critical_count']} | warning: {result['warning_count']}")

        except Exception as e:
            print(f"  ✗ 翻译失败: {e}")
            failed += 1
            results.append({
                "id": sid,
                "source_text": source_text,
                "final_translation": "",
                "status": "failed",
                "doc_type": "",
                "tone": "",
                "profile_confidence": "",
                "profile_source": "",
                "iterations": 0,
                "critical_count": 0,
                "warning_count": 0,
                "force_submitted": False,
                "human_label": "",
                "edit_reason": "",
                "human_revised_translation": "",
            })

    # Write output CSV
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=output_fields)
        writer.writeheader()
        for r in results:
            writer.writerow({k: r.get(k, "") for k in output_fields})

    # Print summary
    total = len(sources)
    avg_iter = total_iterations / max(total - failed, 1)
    avg_warn = total_warnings / max(total - failed, 1)

    print(f"\n── 批量翻译完成 ──────────────────────")
    print(f"Total: {total} | Passed: {passed} | Needs Review: {needs_review} | Failed: {failed}")
    print(f"Avg Iterations: {avg_iter:.1f} | Avg Warnings: {avg_warn:.1f}")
    print(f"──────────────────────────────────────")
    print("下一步：人工审校 output/translated.csv，填写 human_label / edit_reason / human_revised_translation 后运行 python3 review.py")


if __name__ == "__main__":
    main()
