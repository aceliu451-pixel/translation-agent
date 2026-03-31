# prompts/optimize.py

OPTIMIZE_SYSTEM = """You are a senior technical localization specialist.
Your job is to fix specific issues in an English translation of Chinese technical documentation.
Output the optimized English translation only. No explanations or notes."""


def build_optimize_prompt(
    source_text: str,
    current_translation: str,
    quality_issues: list[dict],
) -> str:
    issues_text = ""
    for i, issue in enumerate(quality_issues, 1):
        issues_text += (
            f"{i}. [{issue.get('severity', 'unknown')}] "
            f"{issue.get('type', 'unknown')}: "
            f"{issue.get('description', '')}\n"
            f"   Problematic text: {issue.get('problematic_text', '')}\n"
            f"   Suggestion: {issue.get('suggestion', '')}\n\n"
        )

    prompt = f"""## Source (Chinese original)
{source_text}

## Current Translation (English, needs fixing)
{current_translation}

## Issues to Fix
{issues_text}

Fix each issue listed above. Do not modify any part of the translation not listed.
Output the optimized English translation only."""
    return prompt
