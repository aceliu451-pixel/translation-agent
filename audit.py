import argparse
import csv
import json
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
)
MODEL = os.getenv("MODEL_NAME", "deepseek-chat")

AUDIT_SYSTEM = """You are a senior technical writing auditor specializing in subject-predicate logic validation.
Your job is to identify sentences where the grammatical subject cannot logically perform the predicate action in technical reality.
You must output pure JSON only. No markdown, no explanation, no preamble."""

AUDIT_PROMPT = """## Task

Audit the following English translation for subject-predicate logic violations.
Focus ONLY on whether each grammatical subject can logically perform its predicate action in technical reality.
Do NOT check terminology, style, or other dimensions.

## Source (Chinese original)
{source_text}

## Translation (English, under audit)
{translation}

---

## Subject Classification Rules

Classify each grammatical subject into one of four types:

- AGENT: user, system, service, process — CAN actively perform actions
- EVENT: request, session, call, configuration action — CANNOT perform actions, can only trigger or result in actions
  HIGH RISK: gerund phrases as subjects (Configuring..., Running..., Setting..., Enabling...)
- TOOL: SDK, API, library, module — CANNOT perform human actions (exception: interface capability descriptions e.g. "The API provides...")
- ARTIFACT: document, string, code, config file — can only be described with static verbs (states/describes/illustrates/specifies)

---

## Flag as violation if ANY of the following appear:

- Gerund phrase as subject + active verb: "Configuring X detects...", "Setting Y creates..."
- EVENT noun as active agent: "The request performs...", "The session manages...", "The call executes..."
- TOOL performing human actions: "The SDK creates...", "The API manages..." (not "provides/returns/accepts")
- ARTIFACT as active agent: "The config executes...", "The document creates..."

---

## Output Format

If violations found:
[
  {{
    "sentence": "exact sentence from translation",
    "subject": "the problematic subject",
    "subject_type": "EVENT | TOOL | ARTIFACT",
    "violation": "简述为什么这个主语不能执行该动作（中文）",
    "suggestion": "Suggested rewrite in English"
  }}
]

If no violations found:
[]

---

## Few-shot Examples

### Example 1 — violation found

Source: 配置工具会自动检测后端实例的健康状态。
Translation: Configuring the tool automatically detects the health status of backend instances.

Output:
[
  {{
    "sentence": "Configuring the tool automatically detects the health status of backend instances.",
    "subject": "Configuring the tool",
    "subject_type": "EVENT",
    "violation": "动名词短语'Configuring the tool'是事件类主语，无法主动执行'detects'这个动作，逻辑执行者应为工具本身或系统",
    "suggestion": "When you configure the tool, it automatically detects the health status of backend instances."
  }}
]

### Example 2 — no violation

Source: 用户可以在控制台中查看实例的运行状态。
Translation: Users can view the running status of instances in the console.

Output:
[]
"""


def audit_translation(source_text: str, translation: str) -> dict:
    """对单条译文做主谓逻辑审查。"""
    prompt = AUDIT_PROMPT.format(
        source_text=source_text,
        translation=translation,
    )
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": AUDIT_SYSTEM},
            {"role": "user", "content": prompt},
        ],
        temperature=0.1,
    )
    raw = response.choices[0].message.content.strip()

    try:
        cleaned = raw.lstrip("```json").lstrip("```").rstrip("```").strip()
        violations = json.loads(cleaned)
    except json.JSONDecodeError:
        return {"risk": "yes", "risk_reason": f"[审查结果解析失败，建议人工复核] 原始输出：{raw[:100]}"}

    if not violations:
        return {"risk": "no", "risk_reason": ""}

    reasons = []
    for v in violations:
        reasons.append(f"{v.get('subject', '')}：{v.get('violation', '')} → {v.get('suggestion', '')}")
    return {"risk": "yes", "risk_reason": " | ".join(reasons)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Path to translated.csv")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    total = 0
    risk_count = 0
    skipped = 0

    for row in rows:
        if row.get("status") == "failed":
            row["risk"] = "skipped"
            row["risk_reason"] = ""
            skipped += 1
            continue

        total += 1
        print(f"🔍 审查 id={row['id']}...")

        try:
            result = audit_translation(
                source_text=row["source_text"],
                translation=row["final_translation"],
            )
            row["risk"] = result["risk"]
            row["risk_reason"] = result["risk_reason"]
            if result["risk"] == "yes":
                risk_count += 1
                print(f"   ⚠️  发现风险：{result['risk_reason'][:80]}...")
            else:
                print(f"   ✅ 无风险")
        except Exception as e:
            row["risk"] = "yes"
            row["risk_reason"] = f"[审查异常：{str(e)}]"
            risk_count += 1

    # 写回 CSV
    fieldnames = list(rows[0].keys())
    if "risk" not in fieldnames:
        fieldnames += ["risk", "risk_reason"]

    with open(args.input, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    # 打印统计
    safe_count = total - risk_count
    risk_rate = (risk_count / total * 100) if total > 0 else 0
    print(f"""
── 深度审查完成 ──────────────────────
审查总数: {total} | 无风险: {safe_count} | 有风险: {risk_count} | 跳过: {skipped}
风险率: {risk_rate:.1f}%
──────────────────────────────────────
下一步：人工只需审校 output/translated.csv 中 risk=yes 的行
    """)


if __name__ == "__main__":
    main()
