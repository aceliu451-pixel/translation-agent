import json
import os
from openai import OpenAI

from tools.tm_search import tm_search
from tools.glossary_lookup import glossary_lookup
from tools.term_lookup import term_lookup
from prompts.translate import TRANSLATE_SYSTEM, build_translate_prompt
from prompts.quality_check import QUALITY_CHECK_SYSTEM, build_quality_check_prompt
from prompts.optimize import OPTIMIZE_SYSTEM, build_optimize_prompt


class TranslationAgent:
    def __init__(self, style_guide: str, glossary: dict):
        self.client = OpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        )
        self.model = os.getenv("MODEL_NAME", "deepseek-chat")
        self.temperature = 0.3
        self.style_guide = style_guide
        self.glossary = glossary
        self.tools = {
            "tm_search": tm_search,
            "glossary_lookup": glossary_lookup,
            "term_lookup": term_lookup,
        }
        self.state = {
            "source_text": None,
            "tm_match": None,
            "glossary_hits": None,
            "initial_translation": None,
            "quality_issues": None,
            "final_translation": None,
            "iterations": 0,
            "status": None,
        }
        self.max_iterations = 3

    def _call_llm(self, system: str, prompt: str) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        )
        return response.choices[0].message.content.strip()

    def initial_translate(self, source_text: str) -> str:
        print("📝 执行初始翻译节点...")

        # Step 1: TM search
        self.state["tm_match"] = self.tools["tm_search"](source_text)

        # Step 2: Glossary lookup
        glossary_result = self.tools["glossary_lookup"](source_text, self.glossary)

        # Step 3: Auto-lookup unknown terms
        if glossary_result["not_found"]:
            print(f"   🔍 术语表未命中 {len(glossary_result['not_found'])} 个词，启动自动查询...")
            lookup_result = self.tools["term_lookup"](
                terms=glossary_result["not_found"],
                glossary_path=os.path.join(os.path.dirname(__file__), "data", "glossary.json"),
            )
            # Merge results into glossary_hits
            glossary_result["found"].update(lookup_result["found"])
            glossary_result["found"].update(lookup_result["low_confidence"])

            if lookup_result["low_confidence"]:
                print(f"   ⚠️  低置信度术语（建议人工确认）：{list(lookup_result['low_confidence'].keys())}")

        self.state["glossary_hits"] = glossary_result["found"]

        # Step 4: Build prompt and call LLM
        prompt = build_translate_prompt(
            source_text=source_text,
            glossary_hits=self.state["glossary_hits"],
            tm_match=self.state["tm_match"],
        )
        self.state["initial_translation"] = self._call_llm(TRANSLATE_SYSTEM, prompt)
        return self.state["initial_translation"]

    def quality_check(self) -> list[dict]:
        prompt = build_quality_check_prompt(
            source_text=self.state["source_text"],
            translation=self.state["initial_translation"],
            glossary=self.glossary,
        )
        raw = self._call_llm(QUALITY_CHECK_SYSTEM, prompt)
        try:
            cleaned = raw.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
            self.state["quality_issues"] = json.loads(cleaned)
        except json.JSONDecodeError:
            print(f"⚠️ 质检结果解析失败：{raw}")
            self.state["quality_issues"] = []
        return self.state["quality_issues"]

    def optimize_translation(self) -> str:
        prompt = build_optimize_prompt(
            source_text=self.state["source_text"],
            current_translation=self.state["initial_translation"],
            quality_issues=self.state["quality_issues"],
        )
        self.state["initial_translation"] = self._call_llm(OPTIMIZE_SYSTEM, prompt)
        return self.state["initial_translation"]

    def _is_deliverable(self) -> bool:
        issues = self.state["quality_issues"]
        if issues is None:
            return False
        critical_count = sum(1 for i in issues if i["severity"] == "critical")
        return critical_count == 0

    def run(self, source_text: str) -> dict:
        self.state["source_text"] = source_text
        self.initial_translate(source_text)

        while self.state["iterations"] < self.max_iterations:
            self.quality_check()
            if self._is_deliverable():
                self.state["status"] = "passed"
                break
            self.optimize_translation()
            self.state["iterations"] += 1
        else:
            self.state["status"] = "needs_review"

        self.state["final_translation"] = self.state["initial_translation"]

        return {
            "source_text": self.state["source_text"],
            "final_translation": self.state["final_translation"],
            "status": self.state["status"],
            "iterations": self.state["iterations"],
            "critical_count": sum(
                1 for i in (self.state["quality_issues"] or [])
                if i["severity"] == "critical"
            ),
            "warning_count": sum(
                1 for i in (self.state["quality_issues"] or [])
                if i["severity"] == "warning"
            ),
        }
