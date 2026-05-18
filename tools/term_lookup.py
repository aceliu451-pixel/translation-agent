import json
import os
from openai import OpenAI
from dotenv import load_dotenv

from tools.term_assets import append_term_review_queue

load_dotenv()

GLOSSARY_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "glossary.json")
TERM_REVIEW_QUEUE_PATH = os.path.join(
    os.path.dirname(__file__), "..", "data", "term_review_queue.csv"
)

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
)
MODEL = os.getenv("MODEL_NAME", "deepseek-chat")

TERM_LOOKUP_SYSTEM = """You are a technical terminology specialist.
Given a Chinese technical term, find its standard English translation used in official cloud provider documentation (AWS, Azure, GCP) or Microsoft Writing Style Guide.
Output ONLY a JSON object. No markdown, no explanation.
Format: {"term": "中文术语", "standard_translation": "Standard English Term", "source": "source name", "confidence": "high/medium/low"}
If no authoritative source found, set confidence to "low" and provide best guess."""

TERM_LOOKUP_USER = """Find the standard English translation for this Chinese technical term: {term}

Search priority:
1. AWS/Azure/GCP official documentation
2. Microsoft Writing Style Guide
3. General technical documentation conventions

Search queries to consider:
- "{term}" site:docs.aws.amazon.com OR site:docs.microsoft.com OR site:cloud.google.com English technical term
- "{term}" Microsoft Writing Style Guide technical documentation
- "{term}" cloud computing technical documentation standard English translation

Return JSON only."""


def _lookup_single_term(term: str) -> dict:
    """Look up a single term using LLM with web_search tool."""
    try:
        # Try with web_search tool first
        try:
            response = client.chat.completions.create(
                model=MODEL,
                tools=[{"type": "web_search_preview"}],
                messages=[
                    {"role": "system", "content": TERM_LOOKUP_SYSTEM},
                    {"role": "user", "content": TERM_LOOKUP_USER.format(term=term)},
                ],
                temperature=0.1,
            )
        except Exception:
            # Fallback: no web_search tool support, use LLM knowledge
            response = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": TERM_LOOKUP_SYSTEM},
                    {"role": "user", "content": TERM_LOOKUP_USER.format(term=term)},
                ],
                temperature=0.1,
            )

        raw = response.choices[0].message.content
        if not raw:
            return {"term": term, "standard_translation": term, "source": "none", "confidence": "low"}
        cleaned = raw.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
        return json.loads(cleaned)
    except Exception as e:
        print(f"   ⚠️ 术语查询失败 [{term}]: {e}")
        return {"term": term, "standard_translation": term, "source": "none", "confidence": "low"}


def write_to_glossary(term: str, translation: str, confidence: str, glossary_path: str):
    """Write a new term to glossary.json based on confidence level."""
    with open(glossary_path, "r", encoding="utf-8") as f:
        glossary = json.load(f)

    if term not in glossary:
        if confidence == "medium":
            glossary[term] = f"{translation} [待确认]"
        else:
            glossary[term] = translation

        with open(glossary_path, "w", encoding="utf-8") as f:
            json.dump(glossary, f, ensure_ascii=False, indent=2)

        print(f"   📝 新术语写入 glossary.json：{term} → {translation} ({confidence})")


def queue_for_review(
    term: str,
    translation: str,
    confidence: str,
    source: str,
    reason: str,
):
    queued = append_term_review_queue(
        queue_path=TERM_REVIEW_QUEUE_PATH,
        term=term,
        suggested_translation=translation,
        confidence=confidence,
        lookup_source=source,
        reason=reason,
    )
    if queued:
        print(f"   🧾 已加入术语人工确认队列：{term} → {translation}")


def term_lookup(terms: list[str], glossary_path: str = None) -> dict:
    """
    Look up unknown terms and write back to glossary.
    Returns: {"found": {...}, "not_found": [...], "low_confidence": {...}}
    """
    if glossary_path is None:
        glossary_path = GLOSSARY_PATH

    found = {}
    not_found = []
    low_confidence = {}

    for term in terms:
        print(f"   🔍 查询术语: {term}")
        result = _lookup_single_term(term)

        translation = result.get("standard_translation", term)
        confidence = result.get("confidence", "low")
        source = result.get("source", "unknown")

        print(f"      → {translation} (confidence={confidence}, source={source})")

        if confidence == "high":
            found[term] = translation
            write_to_glossary(term, translation, confidence, glossary_path)
        elif confidence == "medium":
            found[term] = translation
            write_to_glossary(term, translation, confidence, glossary_path)
            queue_for_review(
                term=term,
                translation=translation,
                confidence=confidence,
                source=source,
                reason="medium-confidence lookup written with confirmation marker",
            )
        else:
            # low confidence: use this time only, don't write back
            low_confidence[term] = translation
            queue_for_review(
                term=term,
                translation=translation,
                confidence=confidence,
                source=source,
                reason="low-confidence lookup not written to glossary",
            )
            print(f"   ⚠️ 低置信度，不写入 glossary.json，仅当次使用")

    return {"found": found, "not_found": not_found, "low_confidence": low_confidence}
