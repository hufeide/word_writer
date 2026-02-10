"""API clients for external services."""

import requests
import base64
from typing import List, Dict, Any, Optional
from PIL import Image
import io

from config import config


class NemotronClient:
    """Client for NVIDIA Nemotron API."""

    def __init__(self):
        self.api_key = config.VLLM_MULTIMODAL_BASE_URL
        self.model = "default"
        self.base_url = config.VLLM_MULTIMODAL_BASE_URL
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }


class VLLMMultimodalClient:
    """Client for vLLM multimodal API."""

    def __init__(self):
        self.base_url = config.VLLM_MULTIMODAL_BASE_URL
        self.headers = {"Content-Type": "application/json"}

    def _encode_image(self, image: Image.Image) -> str:
        """Encode PIL Image to base64 string."""
        buffered = io.BytesIO()
        image.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode("utf-8")

    def analyze_image(
        self,
        image: Image.Image,
        prompt: str = "Analyze this image and describe the flowchart in detail.",
    ) -> Dict[str, Any]:
        """Analyze an image using vLLM multimodal."""
        for attempt in range(config.MAX_RETRIES):
            try:
                base64_image = self._encode_image(image)

                payload = {
                    "model": "",
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:image/png;base64,{base64_image}"
                                    },
                                },
                            ],
                        }
                    ],
                    "temperature": 0.1,
                    "max_tokens": 2048,
                }

                response = requests.post(
                    f"{self.base_url}/chat/completions",
                    headers=self.headers,
                    json=payload,
                    timeout=60,
                )
                response.raise_for_status()

                result = response.json()
                return {
                    "success": True,
                    "content": result["choices"][0]["message"]["content"],
                    "usage": result.get("usage", {}),
                }

            except requests.RequestException as e:
                if attempt == config.MAX_RETRIES - 1:
                    return {
                        "success": False,
                        "error": f"Image analysis failed after {config.MAX_RETRIES} attempts: {str(e)}",
                    }

        return {"success": False, "error": "Max retries exceeded"}

    def analyze_multiple_images(
        self, images: List[Image.Image], prompt: str = "Analyze these images."
    ) -> List[Dict[str, Any]]:
        """Analyze multiple images in parallel."""
        results = []
        for image in images:
            result = self.analyze_image(image, prompt)
            results.append(result)
        return results


class VLLMClient:
    """Client for vLLM API."""

    def __init__(self):
        self.base_url = config.VLLM_BASE_URL
        self.headers = {"Content-Type": "application/json"}

    def generate_text(
        self, prompt: str, max_tokens: int = 2048, temperature: float = 0.7
    ) -> Dict[str, Any]:
        """Generate text using vLLM."""
        for attempt in range(config.MAX_RETRIES):
            try:
                payload = {
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                    "top_p": 0.9,
                    "stop": ["</s>", "User:", "Assistant:"],
                }

                response = requests.post(
                    f"{self.base_url}/v1/chat/completions",
                    headers=self.headers,
                    json=payload,
                    timeout=120,
                )
                response.raise_for_status()

                result = response.json()
                # result = ""
                return {
                    "success": True,
                    "content": result["choices"][0]["message"]["content"]
                    if "choices" in result
                    else result.get("text", ""),
                    "usage": result.get("usage", {}),
                }

            except requests.RequestException as e:
                if attempt == config.MAX_RETRIES - 1:
                    return {
                        "success": False,
                        "error": f"Text generation failed after {config.MAX_RETRIES} attempts: {str(e)}",
                    }

        return {"success": False, "error": "Max retries exceeded"}

    def expand_content(
        self, context: str, existing_text: str, max_tokens: int = 3000
    ) -> Dict[str, Any]:
        """Expand content based on context and existing text."""
        system_prompt = """你是一位资深资料整体助手。请通过分析提供的上下文内容,将现有文本进行完善,确保衔接自然平滑。将图片的内容和已有文本内容进行整合,保持逻辑一致性，写作成专业的报告式文本，修复逻辑不一致，不要添加无关内容。"""

        user_prompt = f"""上下文内容:
{context}

Existing text:
{existing_text}

."""

        return self.generate_text(
            f"{system_prompt}\n\n{user_prompt}", max_tokens=max_tokens
        )

    def refine_content(self, content: str, feedback: str = "") -> Dict[str, Any]:
        """Refine content for consistency and accuracy."""
        system_prompt = """你是一位资深编辑。请针对以下维度对提供的内容进行精炼润色：
1. 术语和风格的一致性
2. 信息的准确性
3. 表达的清晰度与易读性
4. 格式的规范化

在提升内容质量的同时，请务必保持原有的文档结构。"""

        user_prompt = f"""待润色内容：
{content}

补充意见：
{feedback}

请根据上述准则对内容进行精炼润色。"""

        return self.generate_text(f"{system_prompt}\n\n{user_prompt}")


nemotron_client = NemotronClient()
vllm_client = VLLMClient()
vllm_multimodal_client = VLLMMultimodalClient()
