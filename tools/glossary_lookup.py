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

TERM_EXTRACT_SYSTEM = """You are a technical terminology extractor.
Extract all technical terms (nouns/noun phrases only) from the given Chinese text.
Only extract terms that would appear in a technical glossary — product names, service names, technical concepts, industry-standard abbreviations.
Do NOT extract verbs, adjectives, common words, or full sentences.
Output a JSON array of strings. No markdown, no explanation."""


def glossary_lookup(source_text: str, glossary: dict) -> dict:
    """Scan source text for glossary terms and return matches + not_found."""
    found = {}
    not_found = []

    # Match known glossary terms
    for zh_term, en_term in glossary.items():
        if zh_term in source_text:
            found[zh_term] = en_term

    # Remove substring hits: if term A is a substring of a longer matched term B, drop A
    hit_terms = list(found.keys())
    for term in hit_terms:
        if any(term != other and term in other for other in hit_terms):
            del found[term]

    # Use LLM to extract technical terms from source text
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": TERM_EXTRACT_SYSTEM},
                {"role": "user", "content": source_text},
            ],
            temperature=0.0,
        )
        raw = response.choices[0].message.content.strip()
        cleaned = raw.lstrip("```json").lstrip("```").rstrip("```").strip()
        extracted = json.loads(cleaned)

        # Find terms that are NOT in glossary
        found_terms_set = set(found.keys())
        for term in extracted:
            if not isinstance(term, str) or len(term) < 2:
                continue
            # Skip if already matched or is a substring of a matched term
            if term in found_terms_set:
                continue
            if any(term in ft or ft in term for ft in found_terms_set):
                continue
            not_found.append(term)

    except Exception as e:
        print(f"   ⚠️ 术语提取失败: {e}")

    # Deduplicate
    not_found = list(dict.fromkeys(not_found))

    return {"found": found, "not_found": not_found}
