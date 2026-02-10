"""Image analyzer agent using vLLM multimodal API."""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from PIL import Image
import io

from utils.api_clients import vllm_multimodal_client
from config import config


@dataclass
class AnalysisResult:
    """Result of image analysis."""

    success: bool
    content: str
    summary: str
    key_points: List[str]
    analysis_type: str


class ImageAnalyzer:
    """Analyzer for flowchart and diagram images."""

    def __init__(self):
        self.default_analyzer = vllm_multimodal_client

    def analyze_image(
        self, image: Image.Image, prompt: str = "", analysis_type: str = "flowchart"
    ) -> AnalysisResult:
        """Analyze a single image."""
        full_prompt = self._build_prompt(prompt, analysis_type)
        result = self.default_analyzer.analyze_image(image, full_prompt)

        if result["success"]:
            content = result["content"]
            return AnalysisResult(
                success=True,
                content=content,
                summary=self._extract_summary(content),
                key_points=self._extract_key_points(content),
                analysis_type=analysis_type,
            )

        return AnalysisResult(
            success=False,
            content=result.get("error", "Unknown error"),
            summary="",
            key_points=[],
            analysis_type=analysis_type,
        )

    def analyze_multiple_images(
        self,
        images: List[Image.Image],
        prompt: str = "",
        analysis_type: str = "flowchart",
    ) -> List[AnalysisResult]:
        """Analyze multiple images."""
        results = []
        for image in images:
            result = self.analyze_image(image, prompt, analysis_type)
            results.append(result)
        return results

    def analyze_image_with_context(
        self, image: Image.Image, existing_content: str, analysis_type: str = "context"
    ) -> AnalysisResult:
        """Analyze an image with existing content context."""
        context_prompt = f"""Based on the following existing content, analyze the image and explain how it relates:

Existing Content:
{existing_content}

Analyze this image and describe its relationship to the existing content."""

        return self.analyze_image(image, context_prompt, analysis_type)

    def _build_prompt(self, custom_prompt: str, analysis_type: str) -> str:
        """Build the analysis prompt based on type."""
        base_prompts = {
            "flowchart": """请用中文描述这张流程图，仅描述图中显示的流程步骤和逻辑关系，不要引入图中不存在的概念。

要求：
1. 按照图中的实际流程顺序进行描述
2. 只描述图中明确显示的步骤和连接关系
3. 不要添加推断或假设的内容
4. 使用简洁清晰的中文描述整个流程""",
            "diagram": """请用中文描述这张图，仅描述图中显示的组件和它们之间的关系，不要引入图中不存在的概念。

要求：
1. 按照图中的实际结构进行描述
2. 只描述图中明确显示的组件和连接
3. 不要添加推断或假设的内容
4. 使用简洁清晰的中文描述整个结构""",
            "chart": """请用中文描述这张图表，仅描述图中显示的数据和趋势，不要引入图中不存在的概念。

要求：
1. 按照图中的实际数据进行描述
2. 只描述图中明确显示的数据、标签和趋势
3. 不要添加推断或假设的内容
4. 使用简洁清晰的中文描述数据内容""",
            "text_extraction": """提取图片中可见的所有文本，不要添加任何额外说明。

要求：
1. 完整提取所有文字内容
2. 保持原文格式和结构
3. 不要添加任何解释或推断""",
            "content_analysis": """请用中文描述这张图片，仅描述图中显示的内容，不要引入图中不存在的概念。

要求：
1. 按照图中的实际内容进行描述
2. 只描述图中明确显示的元素
3. 不要添加推断或假设的内容
4. 使用简洁清晰的中文描述""",
        }

        base_prompt = base_prompts.get(analysis_type, base_prompts["content_analysis"])

        if custom_prompt:
            return f"""{custom_prompt}

{base_prompt}"""

        return base_prompt

    def _extract_summary(self, content: str) -> str:
        """Extract a summary from the analysis content."""
        lines = content.strip().split("\n")
        if lines:
            return lines[0].strip()
        return content[:200]

    def _extract_key_points(self, content: str) -> List[str]:
        """Extract key points from the analysis content."""
        key_points = []
        lines = content.strip().split("\n")

        for line in lines:
            line = line.strip()
            if not line:
                continue

            if any(
                line.startswith(prefix)
                for prefix in ["1.", "2.", "3.", "4.", "5.", "6.", "-", "*", "•"]
            ):
                point = line[2:].strip() if len(line) > 2 else line
                key_points.append(point)

        if not key_points and lines:
            key_points = lines[:5]

        return key_points[:10]

    def analyze_document_images(
        self, images: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Analyze all images in a document."""
        results = []

        for img_info in images:
            try:
                image_data = img_info.get("blob", b"")
                if image_data:
                    image = Image.open(io.BytesIO(image_data))
                    result = self.analyze_image(image)

                    results.append(
                        {
                            "image_id": img_info.get("id", 0),
                            "caption": img_info.get("caption", ""),
                            "analysis": result.content if result.success else "",
                            "summary": result.summary,
                            "key_points": result.key_points,
                            "success": result.success,
                            "error": result.content if not result.success else "",
                        }
                    )
                else:
                    results.append(
                        {
                            "image_id": img_info.get("id", 0),
                            "caption": img_info.get("caption", ""),
                            "analysis": "",
                            "summary": "",
                            "key_points": [],
                            "success": False,
                            "error": "No image data available",
                        }
                    )

            except Exception as e:
                results.append(
                    {
                        "image_id": img_info.get("id", 0),
                        "caption": img_info.get("caption", ""),
                        "analysis": "",
                        "summary": "",
                        "key_points": [],
                        "success": False,
                        "error": str(e),
                    }
                )

        return results
