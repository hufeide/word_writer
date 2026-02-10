"""Markdown 转换工具，用于段落预览和调整。"""

from typing import List, Dict, Any
from pathlib import Path


class MarkdownConverter:
    """将 Word 文档转换为 Markdown 格式用于预览调整。"""

    @staticmethod
    def to_markdown(parsed_content: Dict[str, Any]) -> str:
        """将解析的内容转换为 Markdown 格式。"""
        lines = []
        lines.append(f"# {parsed_content.get('title', 'Document')}")
        lines.append("")

        for heading in parsed_content.get("headings", []):
            level = heading.get("level", 1)
            lines.append(f"{'#' * level} {heading.get('text', '')}")
            lines.append("")

        for para in parsed_content.get("paragraphs", []):
            text = para.get("text", "")
            if text:
                lines.append(text)
                lines.append("")

            for img in para.get("images", []):
                lines.append(
                    f"![Image {img.get('id', 0)}](image_{img.get('id', 0)}.png)"
                )
                lines.append("")

        return "\n".join(lines)

    @staticmethod
    def save_to_file(parsed_content: Dict[str, Any], output_path: str) -> None:
        """将解析的内容保存为 Markdown 文件。"""
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        markdown_content = MarkdownConverter.to_markdown(parsed_content)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(markdown_content)
