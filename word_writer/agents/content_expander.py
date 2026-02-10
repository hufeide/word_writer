"""Content expander agent using vLLM API."""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from utils.api_clients import vllm_client
from config import config


@dataclass
class ExpansionResult:
    """Result of content expansion."""

    success: bool
    expanded_content: str
    added_points: List[str]
    references_to_images: int


class ContentExpander:
    """Expander for document content based on images and existing text."""

    def __init__(self):
        self.default_expander = vllm_client

    def expand_content(
        self,
        existing_text: str,
        image_analysis: Optional[str] = None,
        context: Optional[str] = None,
    ) -> ExpansionResult:
        """Expand content using images and context."""
        if not existing_text:
            return ExpansionResult(
                success=False,
                expanded_content="",
                added_points=[],
                references_to_images=0,
            )

        context_prompt = self._build_expansion_prompt(
            existing_text, image_analysis, context
        )
        result = self.default_expander.expand_content(context_prompt, existing_text)

        if result["success"]:
            content = result["content"]
            return ExpansionResult(
                success=True,
                expanded_content=content,
                added_points=self._extract_added_points(content, existing_text),
                references_to_images=self._count_image_references(content),
            )

        return ExpansionResult(
            success=False,
            expanded_content=existing_text,
            added_points=[],
            references_to_images=0,
        )

    def expand_paragraph(
        self, paragraph: Dict[str, Any], image_analyses: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Expand a single paragraph."""
        text = paragraph.get("text", "")
        images = paragraph.get("images", [])

        image_context = ""
        if images and image_analyses:
            for img_analysis in image_analyses:
                if img_analysis.get("success") and img_analysis.get("analysis"):
                    image_context += f"\nImage Analysis: {img_analysis['analysis']}"

        result = self.expand_content(existing_text=text, image_analysis=image_context)

        if result.success:
            return {
                **paragraph,
                "text": result.expanded_content,
                "expanded": True,
                "added_points": result.added_points,
                "references_to_images": result.references_to_images,
            }

        return paragraph

    def expand_section(
        self, section: Dict[str, Any], image_analyses: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Expand a section of content."""
        heading = section.get("heading", {})
        content = section.get("content", [])

        heading_text = heading.get("text", "")

        new_content = []
        for item in content:
            if item.get("type") == "paragraph":
                expanded = self.expand_paragraph(item, image_analyses)
                new_content.append(expanded)
            else:
                new_content.append(item)

        return {"heading": heading, "content": new_content}

    def expand_with_images(
        self, text: str, image_analyses: List[Dict[str, Any]]
    ) -> ExpansionResult:
        """Expand text by incorporating image analyses."""
        image_context = ""
        for analysis in image_analyses:
            if analysis.get("success") and analysis.get("analysis"):
                image_context += f"\n\n{analysis.get('summary', '')}"
                image_context += (
                    f"\nKey points: {', '.join(analysis.get('key_points', [])[:3])}"
                )

        return self.expand_content(existing_text=text, image_analysis=image_context)

    def expand_documents_parallel(
        self,
        sections: List[Dict[str, Any]],
        image_analyses: Dict[int, List[Dict[str, Any]]],
    ) -> List[Dict[str, Any]]:
        """Expand multiple document sections in parallel."""
        results = []
        for section in sections:
            section_images = image_analyses.get(section.get("id", 0), [])
            expanded = self.expand_section(section, section_images)
            results.append(expanded)
        return results

    def _build_expansion_prompt(
        self, existing_text: str, image_analysis: Optional[str], context: Optional[str]
    ) -> str:
        """Build the refinement prompt."""
        system_prompt = """你是一位资深内容润色专家。请结合段落内容和图片描述（如果有），对现有文本进行整理和润色。

执行指令：
1. 保持原文的核心信息和观点不变
2. 仅对文本进行润色整理，不要扩展新内容
3. 确保衔接自然平滑，语句通顺
4. 如果有图片描述，将图片内容与文本内容有机融合
5. 修复逻辑不一致的地方，但不要添加新观点"""

        user_parts = [""]
        user_parts.append(f"原文内容:\n{existing_text}")

        if image_analysis:
            user_parts.append(f"图片描述:\n{image_analysis}")

        if context:
            user_parts.append(f"额外上下文:\n{context}")

        user_parts.append("\n请对文本进行整理和润色，保持原意不变。")

        return f"{system_prompt}\n\n{''.join(user_parts)}"

    def _extract_added_points(self, expanded: str, original: str) -> List[str]:
        """Extract points that were added during expansion."""
        added_points = []

        expanded_lines = set(expanded.lower().split("\n"))
        original_lines = set(original.lower().split("\n"))

        new_lines = expanded_lines - original_lines

        for line in new_lines:
            line = line.strip()
            if len(line) > 20 and any(
                keyword in line.lower()
                for keyword in [
                    "analysis",
                    "image",
                    "shows",
                    "indicates",
                    "demonstrates",
                    "example",
                    "detail",
                ]
            ):
                added_points.append(line)

        return added_points[:10]

    def _count_image_references(self, content: str) -> int:
        """Count references to images in the content."""
        keywords = [
            "image",
            "fig",
            "figure",
            "diagram",
            "chart",
            "visual",
            "as shown",
            "as depicted",
            "illustrates",
            "demonstrates",
            "mentioned",
            "referenced",
            "above",
            "below",
        ]

        count = 0
        content_lower = content.lower()

        for keyword in keywords:
            count += content_lower.count(keyword)

        return count
