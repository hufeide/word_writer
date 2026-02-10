"""Content refiner agent using vLLM API."""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from utils.api_clients import vllm_client
from config import config


@dataclass
class RefinementResult:
    """Result of content refinement."""

    success: bool
    refined_content: str
    changes_made: List[str]
    issues_fixed: int


@dataclass
class AggregateResult:
    """Result of content aggregation/aggregate report generation."""

    success: bool
    content_items: List[Dict[str, Any]]
    error: Optional[str] = None


class ContentRefiner:
    """Refiner for document content to ensure consistency and accuracy."""

    def __init__(self):
        self.default_refiner = vllm_client

    def refine_content(
        self, content: str, feedback: str = "", focus_areas: Optional[List[str]] = None
    ) -> RefinementResult:
        """Refine content for consistency and accuracy."""
        if not content:
            return RefinementResult(
                success=False, refined_content="", changes_made=[], issues_fixed=0
            )

        system_prompt = self._build_refinement_system_prompt(focus_areas)
        result = self.default_refiner.refine_content(content, feedback)

        if result["success"]:
            refined = result["content"]
            return RefinementResult(
                success=True,
                refined_content=refined,
                changes_made=self._extract_changes(content, refined),
                issues_fixed=self._count_issues_fixed(refined),
            )

        return RefinementResult(
            success=False, refined_content=content, changes_made=[], issues_fixed=0
        )

    def refine_paragraph(self, paragraph: Dict[str, Any]) -> Dict[str, Any]:
        """Refine a single paragraph."""
        text = paragraph.get("text", "")

        result = self.refine_content(text)

        if result.success:
            return {
                **paragraph,
                "text": result.refined_content,
                "refined": True,
                "changes": result.changes_made,
                "issues_fixed": result.issues_fixed,
            }

        return paragraph

    def refine_section(self, section: Dict[str, Any]) -> Dict[str, Any]:
        """Refine a section of content."""
        heading = section.get("heading", {})
        content = section.get("content", [])

        new_content = []
        for item in content:
            if item.get("type") == "paragraph":
                refined = self.refine_paragraph(item)
                new_content.append(refined)
            else:
                new_content.append(item)

        return {"heading": heading, "content": new_content}

    def refine_for_consistency(
        self, content: str, style_guide: str = "", previous_content: str = ""
    ) -> RefinementResult:
        """Refine content for consistency with style guide and previous content."""
        feedback = ""
        if style_guide:
            feedback += f"Style Guide:\n{style_guide}\n\n"
        if previous_content:
            feedback += f"Previous Content for Consistency:\n{previous_content}\n\n"
        feedback += "Ensure consistency in terminology, style, and tone with the above guidelines."

        return self.refine_content(content, feedback, ["consistency"])

    def refine_for_accuracy(
        self, content: str, facts: Optional[List[str]] = None
    ) -> RefinementResult:
        """Refine content for accuracy based on known facts."""
        feedback = ""
        if facts:
            feedback += "Known Facts for Accuracy Verification:\n"
            for fact in facts:
                feedback += f"- {fact}\n"
            feedback += "\nVerify that the content is accurate based on these facts."

        return self.refine_content(content, feedback, ["accuracy"])

    def refine_multiple_sections(
        self, sections: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Refine multiple sections."""
        results = []
        for section in sections:
            refined = self.refine_section(section)
            results.append(refined)
        return results

    def _build_refinement_system_prompt(
        self, focus_areas: Optional[List[str]] = None
    ) -> str:
        """Build the refinement system prompt."""
        return """你是一位资深编辑和校对专家。请对提供的内容进行精炼润色，使其更加流畅、专业。

润色要求：
1. 保持原文的核心内容和观点不变
2. 只进行语言上的润色，不添加新内容
3. 改善句子结构和逻辑连贯性
4. 修正语法、标点和措辞问题
5. 确保专业术语使用准确一致
6. 保持文档的正式性和专业性"""

    def _extract_changes(self, original: str, refined: str) -> List[str]:
        """Extract the changes made during refinement."""
        changes = []

        original_words = set(original.lower().split())
        refined_words = set(refined.lower().split())

        added_words = refined_words - original_words
        removed_words = original_words - refined_words

        if added_words:
            changes.append(f"Added: {', '.join(list(added_words)[:5])}")
        if removed_words:
            changes.append(f"Removed: {', '.join(list(removed_words)[:5])}")

        if refined != original:
            if "consistent" in refined.lower():
                changes.append("Improved consistency")
            if "clar" in refined.lower() or "simpler" in refined.lower():
                changes.append("Enhanced clarity")
            if "correct" in refined.lower() or "fix" in refined.lower():
                changes.append("Fixed errors")

        return changes[:10]

    def _count_issues_fixed(self, content: str) -> int:
        """Count the number of issues fixed."""
        keywords = [
            "consistency",
            "accuracy",
            "clarity",
            "grammar",
            "punctuation",
            "spelling",
            "structure",
            "tone",
            "style",
            "format",
        ]

        count = 0
        content_lower = content.lower()

        for keyword in keywords:
            if keyword in content_lower:
                count += 1

        return min(count, 10)

    def aggregate_report(
        self,
        paragraphs: List[Dict[str, Any]],
        image_analyses: Dict[int, Dict[str, Any]],
        headings: List[Dict[str, Any]],
        title: str = "Document",
    ) -> AggregateResult:
        """Aggregate and write comprehensive report."""
        if not paragraphs:
            return AggregateResult(
                success=False,
                content_items=[],
                error="No paragraphs to aggregate",
            )

        system_prompt = """你是一位专业的报告撰写专家。请根据提供的段落内容和图片分析，综合撰写一份连贯、逻辑正确、主题鲜明的完整报告。

要求：
1. 保持原文的核心内容和观点不变
2. 只将现有信息重新组织和润色，不添加新内容
3. 确保报告结构清晰、逻辑连贯、过渡自然
4. 必须包含所有提供的图片分析和文字内容，不得遗失任何信息
5. 报告应围绕主题展开，突出重点
6. 使用正式、专业的语言风格
7. 图片描述用中文，仅描述图中显示的内容，不引入图中不存在的概念"""

        user_prompt = f"""请综合以下段落和图片分析，撰写一份完整的报告。

标题：{title}

段落内容：
"""
        for idx, para in enumerate(paragraphs):
            user_prompt += f"\n--- 段落 {idx + 1} ---\n"
            user_prompt += f"{para.get('text', '')}\n"
            if para.get("images"):
                user_prompt += f"[包含 {len(para['images'])} 张图片]\n"

        if image_analyses:
            user_prompt += "\n图片分析：\n"
            for img_id, analysis in image_analyses.items():
                if analysis.get("success") and analysis.get("analysis"):
                    user_prompt += f"\n[图片 {img_id}] {analysis.get('analysis')}\n"

        full_prompt = f"{system_prompt}\n\n{user_prompt}"

        result = self.default_refiner.expand_content(full_prompt, "")

        if result["success"]:
            content_items = []
            for idx, para in enumerate(paragraphs):
                content_items.append(
                    {
                        "type": "paragraph",
                        "style": para.get("style", "Body Text"),
                        "content": para.get("text", ""),
                    }
                )
                if para.get("images"):
                    for img in para["images"]:
                        img_id = img.get("id", 0)
                        if img_id in image_analyses:
                            content_items.append(
                                {
                                    "type": "image_analysis",
                                    "content": f"[Image Analysis: {image_analyses[img_id].get('analysis', '')}]"
                                    if image_analyses[img_id].get("success")
                                    else "",
                                }
                            )

            return AggregateResult(
                success=True,
                content_items=content_items,
            )

        return AggregateResult(
            success=False,
            content_items=[],
            error=result.get("error", "Unknown error"),
        )
