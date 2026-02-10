"""Document generator for creating Word documents from formatted content."""

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from typing import List, Dict, Any, Optional
from PIL import Image
import io
import os
from docx.shared import Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
import io

class DocumentGenerator:
    """Generator for Word documents."""

    def __init__(self):
        self.document = None

    def create_document(self, title: str = "Document") -> None:
        """Create a new Word document."""
        self.document = Document()
        self._create_styles()
        self._add_title(title)

    def _create_styles(self) -> None:
        """Create custom styles for the document."""
        styles = self.document.styles

        if "Heading 1" not in styles:
            para_style = styles.add_style("Heading 1", WD_STYLE_TYPE.PARAGRAPH)
            para_style.base_style = styles["Normal"]
            font = para_style.font
            font.size = Pt(16)
            font.bold = True
            font.color.rgb = RGBColor(0, 0, 139)

        if "Heading 2" not in styles:
            para_style = styles.add_style("Heading 2", WD_STYLE_TYPE.PARAGRAPH)
            para_style.base_style = styles["Normal"]
            font = para_style.font
            font.size = Pt(14)
            font.bold = True
            font.color.rgb = RGBColor(25, 25, 112)

        if "Heading 3" not in styles:
            para_style = styles.add_style("Heading 3", WD_STYLE_TYPE.PARAGRAPH)
            para_style.base_style = styles["Normal"]
            font = para_style.font
            font.size = Pt(12)
            font.bold = True

        if "Body Text" not in styles:
            para_style = styles.add_style("Body Text", WD_STYLE_TYPE.PARAGRAPH)
            para_style.base_style = styles["Normal"]
            font = para_style.font
            font.size = Pt(11)

        if "Code" not in styles:
            para_style = styles.add_style("Code", WD_STYLE_TYPE.PARAGRAPH)
            para_style.base_style = styles["Normal"]
            font = para_style.font
            font.name = "Courier New"
            font.size = Pt(10)

        if "List Paragraph" not in styles:
            para_style = styles.add_style("List Paragraph", WD_STYLE_TYPE.PARAGRAPH)
            para_style.base_style = styles["Normal"]

        if "Image Caption" not in styles:
            para_style = styles.add_style("Image Caption", WD_STYLE_TYPE.PARAGRAPH)
            para_style.base_style = styles["Normal"]
            font = para_style.font
            font.italic = True

    def _add_title(self, title: str) -> None:
        """Add title to the document."""
        if self.document:
            heading = self.document.add_heading(title, 0)
            heading.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def add_heading(self, level: int, text: str) -> None:
        """Add a heading to the document."""
        if self.document:
            self.document.add_heading(text, level)

    def add_paragraph(self, text: str, style: Optional[str] = None) -> None:
        """Add a paragraph to the document."""
        if self.document:
            if style:
                self.document.add_paragraph(text, style)
            else:
                self.document.add_paragraph(text)

    def add_image(
        self, image_data: bytes, caption: str = "", width: float = 6.0
    ) -> None:
        if not self.document or not image_data:
            return

        try:
            # ✅ 只用一次 BytesIO
            image_stream = io.BytesIO(image_data)
            image_stream.seek(0)

            paragraph = self.document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

            run = paragraph.add_run()

            # ✅ width 单位修正
            run.add_picture(
                image_stream,
                width=Inches(min(width, 6.0))
            )

            if caption:
                caption_para = self.document.add_paragraph(
                    caption, "Image Caption"
                )
                caption_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        except Exception as e:
            self.add_paragraph(
                f"[Image: {caption} - Error loading image]", "Body Text"
            )

    def add_code_block(self, code: str, language: str = "python") -> None:
        """Add a code block to the document."""
        if self.document:
            para = self.document.add_paragraph(code, "Code")
            para_format = para.paragraph_format
            para_format.left_indent = Inches(0.5)

    def add_list(self, items: List[str], ordered: bool = False) -> None:
        """Add a list to the document."""
        if self.document:
            for item in items:
                if ordered:
                    self.document.add_paragraph(item, "List Number")
                else:
                    self.document.add_paragraph(item, "List Bullet")

    def add_table(
        self, data: List[List[str]], headers: Optional[List[str]] = None
    ) -> None:
        """Add a table to the document."""
        if self.document:
            rows = len(data)
            cols = len(data[0]) if data else 0

            table = self.document.add_table(rows=rows, cols=cols)
            table.style = "Table Grid"

            if headers:
                header_row = table.rows[0].cells
                for i, header in enumerate(headers):
                    header_row[i].text = header

            for i, row_data in enumerate(data):
                row = table.rows[i].cells
                for j, cell_data in enumerate(row_data):
                    row[j].text = cell_data

    def add_section(self, section: Dict[str, Any]) -> None:
        """Add a section (heading with content) to the document."""
        if self.document:
            heading = section.get("heading", {})
            if heading:
                self.add_heading(heading.get("level", 1), heading.get("text", ""))

            content = section.get("content", [])
            for item in content:
                self._add_content_item(item)

    def _add_content_item(self, item: Dict[str, Any]) -> None:
        """Add a content item based on its type."""
        item_type = item.get("type", "")

        if item_type == "heading":
            self.add_heading(item.get("level", 1), item.get("text", ""))
        elif item_type == "paragraph":
            self.add_paragraph(item.get("text", ""), item.get("style"))
        elif item_type == "code":
            self.add_code_block(item.get("code", ""), item.get("language", "python"))
        elif item_type == "list":
            self.add_list(
                [i["text"] for i in item.get("items", [])], item.get("ordered", False)
            )
        elif item_type == "image":
            self.add_image(item.get("image_data", b""), item.get("caption", ""), 6.0)
        elif item_type == "table":
            self.add_table(item.get("rows", []), item.get("headers", []))

    def save(self, file_path: str) -> bool:
        """Save the document to a file."""
        if self.document:
            try:
                self.document.save(file_path)
                return True
            except Exception as e:
                print(f"Error saving document: {e}")
                return False
        return False


def generate_document(
    content: List[Dict[str, Any]],
    title: str = "Document",
    output_path: str = "output.docx",
) -> bool:
    """Generate a complete document from content."""
    generator = DocumentGenerator()
    generator.create_document(title)

    for item in content:
        generator._add_content_item(item)

    return generator.save(output_path)


def generate_document_with_sections(
    sections: List[Dict[str, Any]],
    title: str = "Document",
    output_path: str = "output.docx",
) -> bool:
    """Generate a document with sections."""
    generator = DocumentGenerator()
    generator.create_document(title)

    for section in sections:
        generator.add_section(section)

    return generator.save(output_path)
