from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Optional

from openai import OpenAI

from document_profile import DocumentProfile, profile_document
from qa_rules import QAGuard
from tools.tm_search import tm_search
from tools.glossary_lookup import glossary_lookup
from tools.term_lookup import term_lookup
from prompts.translate import TRANSLATE_SYSTEM, build_translate_prompt
from prompts.quality_check import QUALITY_CHECK_SYSTEM, build_quality_check_prompt
from prompts.optimize import OPTIMIZE_SYSTEM, build_optimize_prompt


@dataclass
class PipelineContext:
    task_id: str
    current_workflow: str
    retry_count: int = 0
    last_qa_constraints: list = field(default_factory=list)
    force_submitted: bool = False
    # Internal translation state
    source_text: Optional[str] = None
    tm_match: Optional[dict] = None
    glossary_hits: Optional[dict] = None
    document_profile: Optional[DocumentProfile] = None
    initial_translation: Optional[str] = None
    quality_issues: Optional[list] = None
    final_translation: Optional[str] = None
    llm_iterations: int = 0
    status: Optional[str] = None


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
        self.qa_guard = QAGuard()
        self.tools = {
            "tm_search": tm_search,
            "glossary_lookup": glossary_lookup,
            "term_lookup": term_lookup,
        }
        self.max_retries = 3
        self.max_llm_iterations = 3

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

    def _retrieve_assets(self, ctx: PipelineContext) -> None:
        """TM search + glossary lookup + term lookup (runs once per sentence)."""
        source_text = ctx.source_text
        ctx.tm_match = self.tools["tm_search"](source_text)

        glossary_result = self.tools["glossary_lookup"](source_text, self.glossary)
        if glossary_result["not_found"]:
            print(f"   🔍 术语表未命中 {len(glossary_result['not_found'])} 个词，启动自动查询...")
            lookup_result = self.tools["term_lookup"](
                terms=glossary_result["not_found"],
                glossary_path=os.path.join(os.path.dirname(__file__), "data", "glossary.json"),
            )
            glossary_result["found"].update(lookup_result["found"])
            glossary_result["found"].update(lookup_result["low_confidence"])
            if lookup_result["low_confidence"]:
                print(f"   ⚠️  低置信度术语（建议人工确认）：{list(lookup_result['low_confidence'].keys())}")

        # Strip [待确认] annotation before passing to QAGuard (keep glossary.json unchanged)
        ctx.glossary_hits = {
            zh: en.split(" [待确认]")[0].strip()
            for zh, en in glossary_result["found"].items()
        }

    def _translate(self, ctx: PipelineContext) -> None:
        """Call LLM to produce a translation draft, injecting QA constraints on retry."""
        constraints_block = ""
        if ctx.last_qa_constraints:
            lines = "\n".join(f"- {c}" for c in ctx.last_qa_constraints)
            constraints_block = (
                f"\nPrevious QA failures to avoid in this attempt:\n{lines}\n"
            )

        prompt = build_translate_prompt(
            source_text=ctx.source_text,
            glossary_hits=ctx.glossary_hits,
            tm_match=ctx.tm_match,
            document_profile=ctx.document_profile,
            qa_constraints=constraints_block,
        )
        ctx.initial_translation = self._call_llm(TRANSLATE_SYSTEM, prompt)

    def _quality_check(self, ctx: PipelineContext) -> list:
        prompt = build_quality_check_prompt(
            source_text=ctx.source_text,
            translation=ctx.initial_translation,
            glossary=self.glossary,
            document_profile=ctx.document_profile,
        )
        raw = self._call_llm(QUALITY_CHECK_SYSTEM, prompt)
        try:
            cleaned = raw.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
            ctx.quality_issues = json.loads(cleaned)
        except json.JSONDecodeError:
            print(f"⚠️ 质检结果解析失败：{raw}")
            ctx.quality_issues = []
        return ctx.quality_issues

    def _optimize(self, ctx: PipelineContext) -> None:
        prompt = build_optimize_prompt(
            source_text=ctx.source_text,
            current_translation=ctx.initial_translation,
            quality_issues=ctx.quality_issues,
        )
        ctx.initial_translation = self._call_llm(OPTIMIZE_SYSTEM, prompt)

    def _llm_qa_loop(self, ctx: PipelineContext) -> None:
        """Inner LLM QA + optimize loop (improves translation quality)."""
        for _ in range(self.max_llm_iterations):
            self._quality_check(ctx)
            critical_count = sum(
                1 for i in (ctx.quality_issues or []) if i["severity"] == "critical"
            )
            if critical_count == 0:
                break
            self._optimize(ctx)
            ctx.llm_iterations += 1

    def run(
        self,
        source_text: str,
        task_id: str = "",
        doc_type: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        ctx = PipelineContext(task_id=task_id, current_workflow="default")
        ctx.source_text = source_text
        ctx.document_profile = profile_document(
            source_text=source_text,
            manual_doc_type=doc_type,
            metadata=metadata,
        )

        print("📝 检索翻译资产...")
        self._retrieve_assets(ctx)

        # Outer retry loop driven by rule-based QA (QAGuard)
        while True:
            if ctx.retry_count > 0:
                print(f"   🔄 规则机检失败，重试 #{ctx.retry_count}，注入 {len(ctx.last_qa_constraints)} 条约束...")
            self._translate(ctx)

            # S4: Rule QA first — format/term compliance gate
            qa_result = self.qa_guard.check(
                source=ctx.source_text,
                translation=ctx.initial_translation,
                retrieved_terms=ctx.glossary_hits or {},
            )

            if not qa_result.passed:
                # Compliance failure: store constraints, skip LLM QA, retry immediately
                ctx.last_qa_constraints = qa_result.constraints
                ctx.retry_count += 1
                if ctx.retry_count >= self.max_retries:
                    ctx.force_submitted = True
                    ctx.status = "needs_review"
                    print(f"   ⚠️ 达到重试上限，强制送审 (error_type={qa_result.error_type})")
                    break
                continue

            # Rule QA passed: run LLM QA for style/logic refinement
            self._llm_qa_loop(ctx)
            ctx.status = "passed"
            break

        ctx.final_translation = ctx.initial_translation
        profile = ctx.document_profile.as_dict() if ctx.document_profile else {}

        return {
            "source_text": ctx.source_text,
            "final_translation": ctx.final_translation,
            "doc_type": profile.get("doc_type", ""),
            "tone": profile.get("tone", ""),
            "profile_confidence": profile.get("confidence", ""),
            "profile_source": profile.get("source", ""),
            "status": ctx.status,
            "iterations": ctx.retry_count,
            "llm_iterations": ctx.llm_iterations,
            "critical_count": sum(
                1 for i in (ctx.quality_issues or []) if i["severity"] == "critical"
            ),
            "warning_count": sum(
                1 for i in (ctx.quality_issues or []) if i["severity"] == "warning"
            ),
            "force_submitted": ctx.force_submitted,
            "qa_constraints": ctx.last_qa_constraints,
        }
