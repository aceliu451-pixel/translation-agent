from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Optional

TERMBASE_PATH = os.path.join(os.path.dirname(__file__), "config", "termbase.json")

# Placeholder patterns: {var}, {{key}}, %s, %d, $(var)
_PLACEHOLDER_RE = re.compile(r'\{\{[^{}]+\}\}|\{[^{}]+\}|%[sd]|\$\([^)]+\)')

# Markdown markers counted individually
_MARKDOWN_RE = re.compile(r'\*\*|#+|`')

# Admonition keywords that must be preserved verbatim
_ADMONITION_RE = re.compile(r'\b(WARNING|CAUTION|NOTE|DANGER)\b')

# Fenced code blocks (``` ... ```)
_CODE_BLOCK_RE = re.compile(r'```[\s\S]*?```')


@dataclass
class QAResult:
    passed: bool
    error_type: Optional[str]
    constraints: list = field(default_factory=list)


class QAGuard:
    """Pure rule-based QA gate (S4). No LLM calls."""

    def __init__(self):
        self._termbase: Optional[dict] = None

    @property
    def termbase(self) -> dict:
        if self._termbase is None:
            if os.path.exists(TERMBASE_PATH):
                with open(TERMBASE_PATH, "r", encoding="utf-8") as f:
                    self._termbase = json.load(f)
            else:
                self._termbase = {}
        return self._termbase

    # ── Rule 1: Placeholder integrity ────────────────────────────────────────

    def _check_placeholders(self, source: str, translation: str) -> list[str]:
        src_hits = _PLACEHOLDER_RE.findall(source)
        tgt_hits = _PLACEHOLDER_RE.findall(translation)

        # Track counts so duplicates are handled correctly
        from collections import Counter
        src_counts = Counter(src_hits)
        tgt_counts = Counter(tgt_hits)

        issues = []
        for ph, count in src_counts.items():
            if tgt_counts[ph] < count:
                missing = count - tgt_counts[ph]
                issues.append(
                    f"Placeholder integrity: '{ph}' appears {count}x in source "
                    f"but {tgt_counts[ph]}x in translation"
                )
        return issues

    # ── Rule 2: Term consistency ──────────────────────────────────────────────

    @staticmethod
    def _term_present(preferred: str, translation: str) -> bool:
        """Return True if preferred (or any inflected form sharing its 5-char stem)
        appears as a whole word in translation.

        Uses the first 5 characters of the preferred term as the stem, then
        matches stem + any trailing word characters. This covers common inflections:
          deploy  → deployable, deployments, deployed
          configure → configuring, configured
          instance → instances
        """
        stem = preferred[:5] if len(preferred) >= 5 else preferred
        pattern = r"\b" + re.escape(stem) + r"\w*"
        return bool(re.search(pattern, translation, re.IGNORECASE))

    def _check_terminology(
        self, source: str, translation: str, retrieved_terms: dict
    ) -> list[str]:
        issues = []
        for zh_term, en_fallback in retrieved_terms.items():
            if zh_term not in source:
                continue
            tb_entry = self.termbase.get(zh_term)
            preferred = (
                tb_entry["preferred"]
                if isinstance(tb_entry, dict) and "preferred" in tb_entry
                else en_fallback
            )
            if not self._term_present(preferred, translation):
                issues.append(
                    f"Terminology: '{zh_term}' must be translated as '{preferred}'; "
                    f"not found in translation"
                )
        return issues

    # ── Rule 3: Forbidden words ───────────────────────────────────────────────

    def _check_forbidden(self, source: str, translation: str) -> list[str]:
        """Only check forbidden translations for zh_terms that appear in source."""
        issues = []
        for zh_term, entry in self.termbase.items():
            if not isinstance(entry, dict):
                continue
            if zh_term not in source:
                continue
            preferred = entry.get("preferred", "")
            for forbidden in entry.get("forbidden", []):
                base = r"\b" + re.escape(forbidden) + r"\b"
                # When forbidden is a leading phrase of preferred (e.g. "elastic IP"
                # inside "Elastic IP Address"), add a negative lookahead so the
                # preferred form itself is not flagged.
                if (preferred.lower().startswith(forbidden.lower())
                        and len(preferred) > len(forbidden)):
                    continuation = preferred[len(forbidden):].strip()
                    cont_stem = continuation[:4] if len(continuation) >= 4 else continuation
                    pattern = base + r"(?!\s+" + re.escape(cont_stem) + r"\w*\b)"
                else:
                    pattern = base
                if re.search(pattern, translation, re.IGNORECASE):
                    issues.append(
                        f"Forbidden term: '{forbidden}' used for '{zh_term}'; "
                        f"use '{preferred}' instead"
                    )
        return issues

    # ── Rule 4: Format preservation ──────────────────────────────────────────

    def _check_format(self, source: str, translation: str) -> list[str]:
        issues = []

        # 4a. Markdown marker count
        src_md = _MARKDOWN_RE.findall(source)
        tgt_md = _MARKDOWN_RE.findall(translation)
        if len(src_md) != len(tgt_md):
            issues.append(
                f"Format: Markdown marker count mismatch "
                f"(source {len(src_md)}, translation {len(tgt_md)})"
            )

        # 4b. Admonition keywords
        src_adm = set(_ADMONITION_RE.findall(source))
        tgt_adm = set(_ADMONITION_RE.findall(translation))
        for kw in src_adm - tgt_adm:
            issues.append(f"Format: admonition keyword '{kw}' missing from translation")

        # 4c. Code blocks must be unchanged
        src_blocks = _CODE_BLOCK_RE.findall(source)
        tgt_blocks = _CODE_BLOCK_RE.findall(translation)
        if src_blocks != tgt_blocks:
            issues.append("Format: code block content was modified or removed")

        return issues

    # ── Public API ────────────────────────────────────────────────────────────

    def check(
        self,
        source: str,
        translation: str,
        retrieved_terms: dict,
    ) -> QAResult:
        """
        Run all four rule checks and return a QAResult.

        Args:
            source:          Original Chinese source text.
            translation:     Current English translation candidate.
            retrieved_terms: {zh_term: en_term} dict from glossary lookup.

        Returns:
            QAResult(passed, error_type, constraints)
            constraints is a list of human-readable problem strings
            suitable for injection into the next translation prompt.
        """
        constraints: list = []
        error_type: Optional[str] = None

        # Collect format issues first (UI Format)
        fmt = self._check_placeholders(source, translation) + self._check_format(
            source, translation
        )
        if fmt:
            constraints.extend(fmt)
            error_type = "UI Format"

        # Collect terminology issues
        term = self._check_terminology(
            source, translation, retrieved_terms
        ) + self._check_forbidden(source, translation)
        if term:
            constraints.extend(term)
            if error_type is None:
                error_type = "Terminology"

        return QAResult(
            passed=len(constraints) == 0,
            error_type=error_type,
            constraints=constraints,
        )
