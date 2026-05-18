from __future__ import annotations

import argparse
import json
import os
import re
from dataclasses import dataclass

from dotenv import load_dotenv

from agent import TranslationAgent

load_dotenv()

BASE_DIR = os.path.dirname(__file__)
GLOSSARY_PATH = os.path.join(BASE_DIR, "data", "glossary.json")
STYLE_GUIDE = "Microsoft Writing Style Guide"


@dataclass
class MarkdownBlock:
    kind: str
    text: str
    translatable: bool


FENCE_RE = re.compile(r"^\s*(```|~~~)")
HTML_BLOCK_RE = re.compile(r"^\s*</?[\w-]+(?:\s|>|/>)")
TABLE_RE = re.compile(r"^\s*\|.*\|\s*$")
LINK_REF_RE = re.compile(r"^\s*\[[^\]]+\]:\s+\S+")
IMAGE_RE = re.compile(r"^\s*!\[[^\]]*\]\([^)]+\)\s*$")


def split_markdown_blocks(markdown: str) -> list[MarkdownBlock]:
    """Split Markdown into coarse blocks while protecting code and markup."""
    blocks: list[MarkdownBlock] = []
    paragraph: list[str] = []
    in_fence = False
    fence_lines: list[str] = []

    def flush_paragraph() -> None:
        if paragraph:
            blocks.append(MarkdownBlock("text", "\n".join(paragraph), True))
            paragraph.clear()

    for line in markdown.splitlines():
        if FENCE_RE.match(line):
            flush_paragraph()
            fence_lines.append(line)
            if in_fence:
                blocks.append(MarkdownBlock("code_fence", "\n".join(fence_lines), False))
                fence_lines.clear()
            in_fence = not in_fence
            continue

        if in_fence:
            fence_lines.append(line)
            continue

        if line.strip() == "":
            flush_paragraph()
            blocks.append(MarkdownBlock("blank", "", False))
            continue

        if _is_protected_line(line):
            flush_paragraph()
            blocks.append(MarkdownBlock("protected", line, False))
            continue

        paragraph.append(line)

    if fence_lines:
        blocks.append(MarkdownBlock("code_fence", "\n".join(fence_lines), False))
    flush_paragraph()
    return blocks


def _is_protected_line(line: str) -> bool:
    stripped = line.strip()
    return bool(
        TABLE_RE.match(line)
        or LINK_REF_RE.match(line)
        or IMAGE_RE.match(line)
        or HTML_BLOCK_RE.match(line)
        or stripped == "---"
    )


def translate_markdown(
    markdown: str,
    agent: TranslationAgent,
    doc_type: str | None = None,
) -> tuple[str, list[dict]]:
    blocks = split_markdown_blocks(markdown)
    translated_blocks: list[str] = []
    records: list[dict] = []

    for index, block in enumerate(blocks, start=1):
        if not block.translatable:
            translated_blocks.append(block.text)
            continue

        result = agent.run(block.text, task_id=f"md-{index}", doc_type=doc_type)
        translated_blocks.append(result["final_translation"])
        records.append(
            {
                "block_id": index,
                "source_text": block.text,
                "final_translation": result["final_translation"],
                "doc_type": result["doc_type"],
                "tone": result["tone"],
                "profile_confidence": result["profile_confidence"],
                "profile_source": result["profile_source"],
                "status": result["status"],
                "iterations": result["iterations"],
                "critical_count": result["critical_count"],
                "warning_count": result["warning_count"],
                "force_submitted": result["force_submitted"],
            }
        )

    return "\n".join(translated_blocks).rstrip() + "\n", records


def default_output_path(input_path: str) -> str:
    root, ext = os.path.splitext(input_path)
    return f"{root}.en{ext or '.md'}"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Translate a Markdown document while preserving protected blocks."
    )
    parser.add_argument("input", help="Path to the source Markdown file")
    parser.add_argument("--output", help="Path for translated Markdown")
    parser.add_argument(
        "--doc-type",
        choices=[
            "concept",
            "how_to_guide",
            "api_reference",
            "warning_notice",
            "release_note",
        ],
        help="Optional manual document type override",
    )
    parser.add_argument(
        "--log",
        help="Optional JSONL path for per-block translation records",
    )
    args = parser.parse_args()

    with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
        glossary = json.load(f)

    with open(args.input, "r", encoding="utf-8") as f:
        markdown = f.read()

    agent = TranslationAgent(style_guide=STYLE_GUIDE, glossary=glossary)
    translated, records = translate_markdown(markdown, agent, doc_type=args.doc_type)

    output_path = args.output or default_output_path(args.input)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(translated)

    if args.log:
        os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)
        with open(args.log, "w", encoding="utf-8") as f:
            for record in records:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"Translated Markdown written to: {output_path}")
    print(f"Translated blocks: {len(records)}")


if __name__ == "__main__":
    main()
