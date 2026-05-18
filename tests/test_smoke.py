"""Smoke tests — run after each phase to verify no regressions."""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


# ── Phase 1: QAGuard ─────────────────────────────────────────────────────────

def test_qa_guard_passes_clean_translation():
    from qa_rules import QAGuard
    guard = QAGuard()
    result = guard.check(
        source="用户可以通过控制台创建实例。",
        translation="Users can create instances in the console.",
        retrieved_terms={"实例": "instance", "控制台": "console"},
    )
    assert result.passed, f"Expected pass, got constraints: {result.constraints}"
    assert result.error_type is None


def test_qa_guard_catches_missing_placeholder():
    from qa_rules import QAGuard
    guard = QAGuard()
    result = guard.check(
        source="请输入 {username} 和 {password}。",
        translation="Please enter the credentials.",
        retrieved_terms={},
    )
    assert not result.passed
    assert result.error_type == "UI Format"
    assert any("{username}" in c for c in result.constraints)


def test_qa_guard_catches_forbidden_term():
    from qa_rules import QAGuard
    guard = QAGuard()
    result = guard.check(
        source="请将镜像推送到镜像仓库。",
        translation="Push the image to the image repository.",
        retrieved_terms={"镜像仓库": "container registry"},
    )
    assert not result.passed
    assert result.error_type in ("UI Format", "Terminology")
    assert any("image repository" in c for c in result.constraints)


def test_qa_guard_catches_wrong_preferred_term():
    from qa_rules import QAGuard
    guard = QAGuard()
    result = guard.check(
        source="自动弹性伸缩策略已启用。",
        translation="The elastic scaling policy is now enabled.",
        retrieved_terms={"弹性伸缩": "auto scaling"},
    )
    assert not result.passed
    assert result.error_type == "Terminology"


def test_qa_guard_catches_missing_admonition():
    from qa_rules import QAGuard
    guard = QAGuard()
    result = guard.check(
        source="WARNING: 此操作不可逆。",
        translation="This action cannot be undone.",
        retrieved_terms={},
    )
    assert not result.passed
    assert result.error_type == "UI Format"
    assert any("WARNING" in c for c in result.constraints)


def test_qa_guard_catches_markdown_mismatch():
    from qa_rules import QAGuard
    guard = QAGuard()
    result = guard.check(
        source="请点击 **确认** 按钮。",
        translation="Click the Confirm button.",
        retrieved_terms={},
    )
    assert not result.passed
    assert result.error_type == "UI Format"


# ── Phase 2: PipelineContext ──────────────────────────────────────────────────

def test_pipeline_context_import():
    from agent import PipelineContext
    ctx = PipelineContext(task_id="t1", current_workflow="default")
    assert ctx.retry_count == 0
    assert ctx.last_qa_constraints == []
    assert ctx.force_submitted is False


# ── Phase 3: review log helpers ──────────────────────────────────────────────

def test_review_log_functions_importable():
    from review import append_prompt_diff_log, append_qa_missed_log
    # Just verify they're importable and callable with a no-op path
    import tempfile, json, os
    with tempfile.TemporaryDirectory() as tmpdir:
        log_path = os.path.join(tmpdir, "prompt_diff_log.jsonl")
        append_prompt_diff_log(
            log_path=log_path,
            task_id="t1",
            source_text="你好",
            auto_translation="hello world",
            human_revision="hello world!",
        )
        assert os.path.exists(log_path)
        with open(log_path) as f:
            record = json.loads(f.readline())
        assert record["task_id"] == "t1"

        missed_path = os.path.join(tmpdir, "qa_missed_log.jsonl")
        append_qa_missed_log(
            log_path=missed_path,
            task_id="t1",
            auto="hello world",
            human="hello world!",
        )
        assert os.path.exists(missed_path)
        with open(missed_path) as f:
            record = json.loads(f.readline())
        assert record["task_id"] == "t1"


if __name__ == "__main__":
    tests = [
        test_qa_guard_passes_clean_translation,
        test_qa_guard_catches_missing_placeholder,
        test_qa_guard_catches_forbidden_term,
        test_qa_guard_catches_wrong_preferred_term,
        test_qa_guard_catches_missing_admonition,
        test_qa_guard_catches_markdown_mismatch,
        test_pipeline_context_import,
        test_review_log_functions_importable,
    ]
    passed = failed = 0
    for t in tests:
        try:
            t()
            print(f"  ✓ {t.__name__}")
            passed += 1
        except Exception as e:
            print(f"  ✗ {t.__name__}: {e}")
            failed += 1
    print(f"\n{passed} passed, {failed} failed")
    sys.exit(0 if failed == 0 else 1)
