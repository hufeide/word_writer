"""Document formatter for content formatting and styling."""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
import re


@dataclass
class FormattingRules:
    """Formatting rules for content."""

    heading_style: Dict[int, str] = field(
        default_factory=lambda: {
            1: "Heading 1",
            2: "Heading 2",
            3: "Heading 3",
            4: "Heading 4",
        }
    )
    paragraph_style: str = "Body Text"
    list_style: str = "List Paragraph"
    image_caption_style: str = "Image Caption"
    code_block_style: str = "Code"
    quote_style: str = "Quote"


class DocumentFormatter:
    """Formatter for document content."""

    def __init__(self, rules: Optional[FormattingRules] = None):
        self.rules = rules or FormattingRules()

    def format_heading(self, level: int, text: str) -> Dict[str, Any]:
        """Format a heading."""
        style = self.rules.heading_style.get(level, "Heading 2")
        return {"type": "heading", "level": level, "text": text.strip(), "style": style}

    def format_paragraph(
        self, text: str, style: Optional[str] = None
    ) -> Dict[str, Any]:
        """Format a paragraph."""
        return {
            "type": "paragraph",
            "text": self._clean_text(text),
            "style": style or self.rules.paragraph_style,
        }

    def format_code_block(self, code: str, language: str = "python") -> Dict[str, Any]:
        """Format a code block."""
        return {
            "type": "code",
            "code": code,
            "language": language,
            "style": self.rules.code_block_style,
        }

    def format_list(self, items: List[str], ordered: bool = False) -> Dict[str, Any]:
        """Format a list."""
        return {
            "type": "list",
            "ordered": ordered,
            "items": [{"text": self._clean_text(item)} for item in items],
            "style": self.rules.list_style,
        }

    def format_table(
        self, data: List[List[str]], headers: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Format a table."""
        return {
            "type": "table",
            "headers": headers or [],
            "rows": data,
            "style": "Table Grid",
        }

    def format_image(
        self, image_info: Dict[str, Any], caption: str = ""
    ) -> Dict[str, Any]:
        """Format an image with caption."""
        return {
            "type": "image",
            "image_data": image_info.get("blob", ""),
            "caption": caption,
            "style": self.rules.image_caption_style,
        }

    def format_blockquote(self, text: str) -> Dict[str, Any]:
        """Format a blockquote."""
        return {
            "type": "blockquote",
            "text": self._clean_text(text),
            "style": self.rules.quote_style,
        }

    def merge_formatting(self, sections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Merge multiple formatting sections."""
        result = []
        for section in sections:
            if section:
                result.append(section)
        return result

    def _clean_text(self, text: str) -> str:
        """Clean and normalize text."""
        text = re.sub(r"\s+", " ", text)
        text = text.strip()
        return text

    def apply_styling(self, content: Dict[str, Any]) -> Dict[str, Any]:
        """Apply styling rules to content."""
        content_type = content.get("type", "")

        if content_type == "heading":
            content["style"] = self.rules.heading_style.get(
                content.get("level", 2), "Heading 2"
            )
        elif content_type == "paragraph":
            content["style"] = self.rules.paragraph_style
        elif content_type == "code":
            content["style"] = self.rules.code_block_style
        elif content_type == "list":
            content["style"] = self.rules.list_style
        elif content_type == "table":
            content["style"] = "Table Grid"

        return content

    def format_with_headings(
        self, text: str, headings: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Format text with associated headings."""
        sections = []

        for heading in headings:
            section = {
                "type": "section",
                "heading": self.format_heading(
                    heading.get("level", 1), heading.get("text", "")
                ),
                "content": [],
            }

            if heading.get("images"):
                for img in heading["images"]:
                    section["content"].append(
                        self.format_image(img, img.get("caption", ""))
                    )

            if heading.get("text"):
                section["content"].append(
                    self.format_paragraph(heading.get("text", ""))
                )

            sections.append(section)

        return sections
