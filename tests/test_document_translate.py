import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def test_split_markdown_blocks_protects_code_and_tables():
    from document_translate import split_markdown_blocks

    markdown = """# 标题

请创建实例。

```bash
echo "{username}"
```

| 参数 | 说明 |
| ---- | ---- |
"""
    blocks = split_markdown_blocks(markdown)

    assert [b.kind for b in blocks] == [
        "text",
        "blank",
        "text",
        "blank",
        "code_fence",
        "blank",
        "protected",
        "protected",
    ]
    assert blocks[4].translatable is False
    assert blocks[6].translatable is False


def test_default_output_path_adds_en_before_extension():
    from document_translate import default_output_path

    assert default_output_path("docs/source.md") == "docs/source.en.md"

