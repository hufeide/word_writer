"""Document parser for Word documents with support for headings and images."""

from docx import Document
from docx.shared import Inches
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field, asdict
from PIL import Image
import io
import re
import os


@dataclass
class Heading:
    """Represents a heading in the document."""

    level: int
    text: str
    style: str


@dataclass
class ImageInfo:
    """Represents an image in the document."""

    id: int
    caption: str
    width: float
    height: float
    blob: bytes
    inline: bool = True


@dataclass
class ParagraphInfo:
    """Represents a paragraph with its properties."""

    text: str
    style: str
    level: int = 0
    images: List[ImageInfo] = field(default_factory=list)


@dataclass
class DocumentContent:
    """Complete document content."""

    title: str
    headings: List[Heading] = field(default_factory=list)
    paragraphs: List[ParagraphInfo] = field(default_factory=list)
    images: List[ImageInfo] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class DocumentParser:
    """Parser for Word documents."""

    def __init__(self):
        self.image_counter = 0

    def parse(self, file_path: str) -> DocumentContent:
        """Parse a Word document and extract its content."""
        doc = Document(file_path)

        title = self._extract_title(doc)
        headings, paragraphs, images = self._extract_body(doc)

        return DocumentContent(
            title=title,
            headings=headings,
            paragraphs=paragraphs,
            images=images,
            metadata={
                "source_file": file_path,
                "headings_count": len(headings),
                "paragraphs_count": len(paragraphs),
                "images_count": len(images),
            },
        )

    def _extract_title(self, doc: Document) -> str:
        """Extract the title from the document."""
        # Check first paragraph
        if doc.paragraphs:
            first_para = doc.paragraphs[0]
            if first_para.style.name.startswith("Heading 1"):
                return first_para.text.strip()

        # Look for first non-empty paragraph as title
        for para in doc.paragraphs:
            if para.text.strip():
                return para.text.strip()

        return "Untitled Document"

    def _extract_body(self, doc: Document) -> tuple:
        """Extract headings, paragraphs, and images from the document body."""
        headings = []
        paragraphs = []
        images = []

        for element in doc.element.body:
            if element.tag.endswith("p"):
                para = self._process_paragraph(element, doc)
                if para:
                    if para.level > 0 and para.text.strip():
                        headings.append(
                            Heading(
                                level=para.level,
                                text=para.text.strip(),
                                style=para.style,
                            )
                        )
                        paragraphs.append(para)
                        images.extend(para.images)
                    elif para.text.strip() or para.images:
                        paragraphs.append(para)
                        images.extend(para.images)

            elif element.tag.endswith("tbl"):
                pass

        self.image_counter = 0
        return headings, paragraphs, images

    def _process_paragraph(self, element, doc: Document) -> Optional[ParagraphInfo]:
        """Process a paragraph element."""
        text_parts = []
        images_in_para = []
        processed_runs = set()

        for child in element.iter():
            if child.tag.endswith("t"):
                if child.text and child not in processed_runs:
                    text_parts.append(child.text)
                    processed_runs.add(child)
            elif child.tag.endswith("drawing"):
                img_info = self._extract_image_from_drawing(child, doc)
                if img_info and img_info not in images_in_para:
                    images_in_para.append(img_info)
            elif child.tag.endswith("r"):
                run_text = child.find(".//{urn:schemas-microsoft-com:office:office}t")
                if run_text is None:
                    run_text = child.find(
                        ".//{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"
                    )
                if (
                    run_text is not None
                    and run_text.text
                    and run_text not in processed_runs
                ):
                    text_parts.append(run_text.text)
                    processed_runs.add(run_text)

        if not text_parts and not images_in_para:
            return None

        text = " ".join(text_parts).strip()
        if not text and not images_in_para:
            return None

        style_name = self._get_paragraph_style(element)
        level = self._extract_heading_level(style_name)

        return ParagraphInfo(
            text=text, style=style_name, level=level, images=images_in_para
        )

    def _get_paragraph_style(self, element) -> str:
        """Get the style name of a paragraph."""
        style_elem = element.find(
            ".//{http://schemas.openxmlformats.org/wordprocessingml/2006/main}pStyle"
        )
        if style_elem is not None:
            return style_elem.get(
                "{http://schemas.openxmlformats.org/wordprocessingML/2006/main}val",
                "Normal",
            )
        return "Normal"

    def _extract_heading_level(self, style_name: str) -> int:
        """Extract heading level from style name."""
        match = re.search(r"Heading\s*(\d)", style_name, re.IGNORECASE)
        if match:
            return int(match.group(1))
        return 0

    def _extract_image_from_drawing(
        self, drawing_elem, doc: Document
    ) -> Optional[ImageInfo]:
        """Extract image from a drawing element."""
        self.image_counter += 1

        embedded_image = drawing_elem.find(
            ".//{http://schemas.openxmlformats.org/drawingml/2006/main}blip"
        )
        if embedded_image is not None:
            rId = embedded_image.get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
            )
            if rId:
                if rId in doc.part.rels:
                    target = doc.part.rels[rId].target_part
                    image_data = target.blob
                    try:
                        img = Image.open(io.BytesIO(image_data))
                        width, height = img.size
                        return ImageInfo(
                            id=self.image_counter,
                            caption=f"Image {self.image_counter}",
                            width=width,
                            height=height,
                            blob=image_data,
                            inline=True,
                        )
                    except Exception:
                        return ImageInfo(
                            id=self.image_counter,
                            caption=f"Image {self.image_counter}",
                            width=0,
                            height=0,
                            blob=image_data,
                            inline=True,
                        )

        return None

    def save_image(self, image_info: ImageInfo, output_dir: str) -> str:
        """Save an image to a file."""
        os.makedirs(output_dir, exist_ok=True)
        file_path = os.path.join(output_dir, f"image_{image_info.id}.png")
        with open(file_path, "wb") as f:
            f.write(image_info.blob)
        return file_path

    def save_as_markdown(
        self, content: DocumentContent, output_path: str, save_images: bool = False
    ) -> None:
        """将解析的内容保存为 Markdown 格式用于预览调整。"""
        lines = []
        lines.append(f"# {content.title}")
        lines.append("")
        lines.append("## 段落调整说明")
        lines.append("")
        lines.append("请在此Markdown文件中调整段落结构、标题层级和图片位置。")
        lines.append("调整完成后，系统将根据此文件组织最终报告。")
        lines.append("")
        lines.append("---")
        lines.append("")
        lines.append("### 原文内容（按实际段落显示）")
        lines.append("")

        for heading in content.headings:
            lines.append(f"{'#' * heading.level} {heading.text}")
            lines.append("")

        for para in content.paragraphs:
            if para.text.strip():
                lines.append(para.text.strip())
                lines.append("")

            if para.images:
                for img in para.images:
                    lines.append(f"![{img.caption}](image_{img.id}.png)")
                    lines.append("")
                    lines.append(f"*图 {img.caption}*")
                    lines.append("")

        if save_images:
            image_dir = os.path.dirname(output_path) or "."
            for para in content.paragraphs:
                for img in para.images:
                    self.save_image(img, image_dir)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    def load_from_content(self, content: DocumentContent) -> Dict[str, Any]:
        """Convert DocumentContent to a dictionary for workflow state."""
        return {
            "title": content.title,
            "headings": [asdict(h) for h in content.headings],
            "paragraphs": [
                {
                    "text": p.text,
                    "style": p.style,
                    "level": p.level,
                    "images": [asdict(img) for img in p.images],
                }
                for p in content.paragraphs
            ],
            "images": [asdict(img) for img in content.images],
            "metadata": content.metadata,
        }
