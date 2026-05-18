import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def test_profile_how_to_guide():
    from document_profile import profile_document

    profile = profile_document("在控制台中选择实例，然后单击创建安全组。")

    assert profile.doc_type == "how_to_guide"
    assert profile.tone == "direct_instructional"


def test_profile_api_reference():
    from document_profile import profile_document

    profile = profile_document("参数 instance_id 类型为 string，默认值为空。")

    assert profile.doc_type == "api_reference"
    assert profile.risk_level == "high"


def test_profile_warning_notice():
    from document_profile import profile_document

    profile = profile_document("WARNING: 该操作不可逆，否则数据将被永久删除。")

    assert profile.doc_type == "warning_notice"
    assert profile.risk_level == "high"


def test_profile_manual_override_wins():
    from document_profile import profile_document

    profile = profile_document("配置安全组规则。", manual_doc_type="concept")

    assert profile.doc_type == "concept"
    assert profile.source == "manual"
    assert profile.confidence == 1.0


def test_style_profiles_load_from_config():
    from document_profile import load_style_profiles

    profiles = load_style_profiles()

    assert "how_to_guide" in profiles
    assert profiles["how_to_guide"]["tone"] == "direct_instructional"


def test_translate_prompt_includes_document_profile():
    from document_profile import profile_document
    from prompts.translate import build_translate_prompt

    profile = profile_document("配置安全组规则。", manual_doc_type="how_to_guide")
    prompt = build_translate_prompt(
        source_text="配置安全组规则。",
        glossary_hits={},
        tm_match={},
        document_profile=profile,
    )

    assert "## Document Profile" in prompt
    assert "Type: how_to_guide" in prompt
    assert "Use imperative wording" in prompt


def test_quality_check_prompt_includes_document_profile():
    from document_profile import profile_document
    from prompts.quality_check import build_quality_check_prompt

    profile = profile_document("该操作不可逆。", manual_doc_type="warning_notice")
    prompt = build_quality_check_prompt(
        source_text="该操作不可逆。",
        translation="This operation cannot be undone.",
        glossary={},
        document_profile=profile,
    )

    assert "## Document Profile" in prompt
    assert "Type: warning_notice" in prompt
    assert "weakening risk" in prompt
