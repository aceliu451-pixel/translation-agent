import csv
import os
from difflib import SequenceMatcher

TM_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "tm.csv")


def tm_search(source_text: str) -> dict:
    """Search translation memory for a similar source sentence."""
    best_match = {"match": "", "score": 0.0}

    if not os.path.exists(TM_PATH):
        return best_match

    with open(TM_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ratio = SequenceMatcher(None, source_text, row["source"]).ratio()
            if ratio > best_match["score"]:
                best_match = {"match": row["target"], "score": round(ratio, 4)}

    if best_match["score"] < 0.85:
        return {"match": "", "score": 0.0}

    return best_match
