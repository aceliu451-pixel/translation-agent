from __future__ import annotations

import re
import json
import os
from dataclasses import dataclass, field
from functools import lru_cache


DOC_TYPES = {
    "concept",
    "how_to_guide",
    "api_reference",
    "warning_notice",
    "release_note",
}
BASE_DIR = os.path.dirname(__file__)
STYLE_PROFILES_PATH = os.path.join(BASE_DIR, "config", "style_profiles.json")


@dataclass
class DocumentProfile:
    doc_type: str
    tone: str
    style_rules: list[str] = field(default_factory=list)
    terminology_policy: str = "strict"
    risk_level: str = "medium"
    confidence: float = 0.5
    source: str = "rule"

    def as_dict(self) -> dict:
        return {
            "doc_type": self.doc_type,
            "tone": self.tone,
            "style_rules": self.style_rules,
            "terminology_policy": self.terminology_policy,
            "risk_level": self.risk_level,
            "confidence": self.confidence,
            "source": self.source,
        }


DEFAULT_PROFILE_RULES = {
    "how_to_guide": {
        "tone": "direct_instructional",
        "risk_level": "medium",
        "keywords": [
            "配置", "单击", "点击", "选择", "输入", "执行", "运行", "创建",
            "删除", "启用", "禁用", "设置", "指定", "确认后",
        ],
        "style_rules": [
            "Use imperative wording for direct user actions.",
            "Keep procedural steps concise and action-oriented.",
            "Do not over-explain concepts unless the source does so.",
        ],
    },
    "api_reference": {
        "tone": "precise_reference",
        "risk_level": "high",
        "keywords": [
            "参数", "字段", "返回值", "类型", "默认值", "取值", "枚举",
            "请求", "响应", "接口", "API",
        ],
        "style_rules": [
            "Preserve parameter names, field names, types, placeholders, and literals.",
            "Use short, precise descriptions.",
            "Do not rewrite API field semantics into broad marketing language.",
        ],
    },
    "warning_notice": {
        "tone": "risk_preserving",
        "risk_level": "high",
        "keywords": [
            "注意", "警告", "不可逆", "不可恢复", "风险", "限制", "禁止",
            "无法恢复", "必须", "否则", "失败", "WARNING", "CAUTION", "DANGER", "NOTE",
        ],
        "style_rules": [
            "Preserve the warning strength and any hard requirements.",
            "Do not soften risk, failure, irreversibility, or restriction wording.",
            "Keep warning labels such as WARNING, CAUTION, NOTE, and DANGER unchanged.",
        ],
    },
    "release_note": {
        "tone": "concise_change_log",
        "risk_level": "medium",
        "keywords": [
            "新增", "修复", "优化", "变更", "废弃", "升级", "发布",
            "版本", "兼容", "回滚",
        ],
        "style_rules": [
            "Describe changes concisely.",
            "Prefer outcome-focused wording for fixes, additions, and deprecations.",
            "Avoid adding implementation details that are not in the source.",
        ],
    },
    "concept": {
        "tone": "explanatory",
        "risk_level": "medium",
        "keywords": [
            "用于", "是指", "是一种", "通过", "原理", "架构", "能力",
            "基础", "概念", "支持", "包括",
        ],
        "style_rules": [
            "Use explanatory documentation tone.",
            "Avoid unnecessary imperative wording unless the source gives an instruction.",
            "Prioritize clear cause-effect and concept relationships.",
        ],
    },
}


def profile_document(
    source_text: str,
    manual_doc_type: str | None = None,
    metadata: dict | None = None,
) -> DocumentProfile:
    """Classify source content and return style constraints for translation."""
    if manual_doc_type:
        normalized = manual_doc_type.strip()
        if normalized in DOC_TYPES:
            return _build_profile(normalized, confidence=1.0, source="manual")

    metadata = metadata or {}
    metadata_doc_type = str(metadata.get("doc_type", "")).strip()
    if metadata_doc_type in DOC_TYPES:
        return _build_profile(metadata_doc_type, confidence=0.95, source="metadata")

    profile_rules = load_style_profiles()
    scores = {
        doc_type: _score_profile(source_text, rule["keywords"])
        for doc_type, rule in profile_rules.items()
    }
    best_type, best_score = max(scores.items(), key=lambda item: item[1])
    if best_score == 0:
        return _build_profile("concept", confidence=0.4, source="default")

    total = sum(scores.values())
    confidence = min(0.9, max(0.55, best_score / total if total else 0.55))
    return _build_profile(best_type, confidence=confidence, source="rule")


def _score_profile(source_text: str, keywords: list[str]) -> int:
    score = 0
    for keyword in keywords:
        if keyword in source_text:
            score += 1

    # API references often contain code-like tokens even when Chinese keywords are absent.
    if re.search(r"\b[A-Za-z_][A-Za-z0-9_]*\s*[:=]", source_text):
        score += 2
    if re.search(r"`[^`]+`", source_text):
        score += 1
    return score


def _build_profile(doc_type: str, confidence: float, source: str) -> DocumentProfile:
    rule = load_style_profiles()[doc_type]
    return DocumentProfile(
        doc_type=doc_type,
        tone=rule["tone"],
        style_rules=list(rule["style_rules"]),
        risk_level=rule["risk_level"],
        confidence=round(confidence, 2),
        source=source,
    )


@lru_cache(maxsize=1)
def load_style_profiles(path: str = STYLE_PROFILES_PATH) -> dict:
    if not os.path.exists(path):
        return DEFAULT_PROFILE_RULES
    with open(path, "r", encoding="utf-8") as f:
        profiles = json.load(f)
    return validate_style_profiles(profiles)


def validate_style_profiles(profiles: dict) -> dict:
    missing = DOC_TYPES - set(profiles)
    if missing:
        raise ValueError(f"Missing style profiles: {sorted(missing)}")
    for doc_type, rule in profiles.items():
        for field_name in ("tone", "risk_level", "keywords", "style_rules"):
            if field_name not in rule:
                raise ValueError(f"{doc_type}: missing '{field_name}'")
        if not isinstance(rule["keywords"], list):
            raise ValueError(f"{doc_type}: keywords must be a list")
        if not isinstance(rule["style_rules"], list):
            raise ValueError(f"{doc_type}: style_rules must be a list")
    return profiles


def format_document_profile(profile: DocumentProfile | dict | None) -> str:
    if profile is None:
        return "None"
    if isinstance(profile, DocumentProfile):
        profile = profile.as_dict()
    rules = profile.get("style_rules") or []
    rules_text = "\n".join(f"- {rule}" for rule in rules) if rules else "- None"
    return (
        f"Type: {profile.get('doc_type', 'unknown')}\n"
        f"Tone: {profile.get('tone', 'unknown')}\n"
        f"Terminology policy: {profile.get('terminology_policy', 'strict')}\n"
        f"Risk level: {profile.get('risk_level', 'medium')}\n"
        f"Style rules:\n{rules_text}"
    )
