# 代码优化与重构实施计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 重构 Report Writer Workflow 以实现：(1)段落预览调整 MD 文档 (2)保留原文在图文后追加生成内容 (3)异步并发处理 (4)优化提示词 (5)综合生成连贯报告

**Architecture:** 
- 添加 Markdown 导出/导入功能用于段落预览调整
- 实现异步并发处理，并发数 4
- 重构各组件提示词：图片分析只描述流程、文本处理只润色不扩展
- 添加综合生成 Agent 将所有内容整合为连贯报告

**Tech Stack:** Python, LangGraph, python-docx, AsyncIO

---

## Task 1: 修改 parser.py 改进段落提取并添加 Markdown 导出功能

**Files:**
- Modify: `document/parser.py:220-238` - 添加 `save_as_markdown` 方法
- Create: `document/markdown_converter.py` - 新建 Markdown 转换工具

**Step 1: 修改 parser.py 添加 Markdown 导出方法**

在 `DocumentParser` 类末尾添加：

```python
def save_as_markdown(self, content: DocumentContent, output_path: str) -> None:
    """将解析的内容保存为 Markdown 格式用于预览调整。"""
    lines = []
    lines.append(f"# {content.title}")
    lines.append("")
    
    for heading in content.headings:
        lines.append(f"{'#' * heading.level} {heading.text}")
        lines.append("")
    
    for para in content.paragraphs:
        if para.images:
            for img in para.images:
                lines.append(f"![{img.caption}](image_{img.id}.png)")
                lines.append("")
        lines.append(para.text)
        lines.append("")
    
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
```

**Step 2: 创建 Markdown 转换工具**

创建 `document/markdown_converter.py`：

```python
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
                lines.append(f"![Image {img.get('id', 0)}](image_{img.get('id', 0)}.png)")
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
```

**Step 3: 修改 report_writer.py 集成 Markdown 导出**

在 `_parse_document` 方法中添加：

```python
markdown_path = input_file.replace(".docx", "_preview.md")
self.parser.save_as_markdown(content, markdown_path)
if args.verbose:
    print(f"Markdown preview saved to: {markdown_path}")
```

**Step 4: 验证**

```bash
python main.py "/home/aixz/data/hxf/bigmodel/word_writer/东方激光专有AI模型建设方案-20260209.docx" -o test_output.docx -v
```

Expected: 生成 `*_preview.md` 文件且格式正确

**Step 5: 提交**

```bash
git add document/parser.py document/markdown_converter.py workflows/report_writer.py
git commit -m "feat: 添加 Markdown 导出功能用于段落预览调整"
```

---

## Task 2: 修改 image_analyzer.py 更新提示词为中文

**Files:**
- Modify: `agents/image_analyzer.py:80-126`

**Step 1: 修改 `_build_prompt` 方法**

```python
def _build_prompt(self, custom_prompt: str, analysis_type: str) -> str:
    """Build the analysis prompt based on type."""
    base_prompts = {
        "flowchart": """请分析这张流程图，仅描述图中显示的流程步骤和逻辑关系，不要引入图中不存在的概念。

要求：
1. 按照图中的实际流程顺序进行描述
2. 只描述图中明确显示的步骤和连接关系
3. 不要添加推断或假设的内容
4. 使用简洁清晰的语言描述整个流程""",
        "diagram": """请分析这张图，仅描述图中显示的组件和它们之间的关系，不要引入图中不存在的概念。

要求：
1. 按照图中的实际结构进行描述
2. 只描述图中明确显示的组件和连接
3. 不要添加推断或假设的内容
4. 使用简洁清晰的语言描述整个结构""",
        "chart": """请分析这张图表，仅描述图中显示的数据和趋势，不要引入图中不存在的概念。

要求：
1. 按照图中的实际数据进行描述
2. 只描述图中明确显示的数据、标签和趋势
3. 不要添加推断或假设的内容
4. 使用简洁清晰的语言描述数据内容""",
        "text_extraction": """提取图片中可见的所有文本，不要添加任何额外说明。

要求：
1. 完整提取所有文字内容
2. 保持原文格式和结构
3. 不要添加任何解释或推断""",
        "content_analysis": """请分析这张图片，仅描述图中显示的内容，不要引入图中不存在的概念。

要求：
1. 按照图中的实际内容进行描述
2. 只描述图中明确显示的元素
3. 不要添加推断或假设的内容
4. 使用简洁清晰的语言描述"""
    }

    base_prompt = base_prompts.get(analysis_type, base_prompts["content_analysis"])

    if custom_prompt:
        return f"""{custom_prompt}

{base_prompt}"""

    return base_prompt
```

**Step 2: 验证**

检查提示词是否已更新且只描述流程

**Step 3: 提交**

```bash
git add agents/image_analyzer.py
git commit -m "refactor: 更新图片分析提示词为中文，只描述流程不引入新概念"
```

---

## Task 3: 修改 content_expander.py 改为润色而非扩展

**Files:**
- Modify: `agents/content_expander.py:134-154`

**Step 1: 修改 `_build_expansion_prompt` 方法**

```python
def _build_expansion_prompt(
    self, existing_text: str, image_analysis: Optional[str], context: Optional[str]
) -> str:
    """Build the expansion prompt."""
    system_prompt = """你是一位资深内容润色专家。请结合段落内容和图片描述（如果有），对现有文本进行润色整理。

执行指令：
1. 保持原文的核心信息和观点不变
2. 只对文本进行润色和逻辑整理，不要扩展新内容
3. 确保衔接自然平滑，语句通顺
4. 如果有图片描述，将图片内容与文本内容有机融合
5. 修复逻辑不一致的地方，但不要添加新观点"""

    user_parts = [""]
    user_parts.append(f"原文内容:\n{existing_text}")

    if image_analysis:
        user_parts.append(f"图片描述:\n{image_analysis}")

    if context:
        user_parts.append(f"额外上下文:\n{context}")

    user_parts.append("\n请对文本进行润色整理，保持原意不变。")

    return f"{system_prompt}\n\n{''.join(user_parts)}"
```

**Step 2: 修改返回结果逻辑**

将 `expand_content` 方法中的 `result.expanded_content` 改为：如果图像分析成功则将图像描述融入原文，否则保持原文不变

**Step 3: 验证**

检查润色功能是否正常工作

**Step 4: 提交**

```bash
git add agents/content_expander.py
git commit -m "refactor: 内容处理改为润色模式，只整理不扩展"
```

---

## Task 4: 修改 content_refiner.py 更新提示词

**Files:**
- Modify: `agents/content_refiner.py:119-158`

**Step 1: 修改 `_build_refinement_system_prompt` 方法**

```python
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

```

**Step 2: 验证**

检查提示词是否聚焦于润色

**Step 3: 提交**

```bash
git add agents/content_refiner.py
git commit -m "refactor: 更新内容精炼提示词，专注于文本润色"
```

---

## Task 5: 修改 report_writer.py 实现异步并发和综合生成

**Files:**
- Modify: `workflows/report_writer.py` - 全面重构

**Step 1: 添加异步并发的图片分析和内容处理**

```python
import asyncio
from typing import Dict, Any, List, Optional
import asyncio

async def _analyze_images_async(self, images: List[Dict[str, Any]]) -> Dict[int, Dict[str, Any]]:
    """异步分析图片。"""
    analyses = {}
    
    async def analyze_single_image(idx: int, img_info: Dict[str, Any]):
        try:
            image_data = img_info.get("blob", b"")
            if image_data:
                from PIL import Image
                import io
                image = Image.open(io.BytesIO(image_data))
                result = self.image_analyzer.analyze_image(image)
                analyses[idx] = {
                    "image_id": img_info.get("id", idx),
                    "caption": img_info.get("caption", ""),
                    "analysis": result.content if result.success else "",
                    "summary": result.summary,
                    "key_points": result.key_points,
                    "success": result.success,
                    "error": result.content if not result.success else "",
                }
            else:
                analyses[idx] = {
                    "image_id": img_info.get("id", idx),
                    "caption": img_info.get("caption", ""),
                    "success": False,
                    "error": "No image data",
                }
        except Exception as e:
            analyses[idx] = {
                "image_id": img_info.get("id", idx),
                "caption": img_info.get("caption", ""),
                "success": False,
                "error": str(e),
            }
    
    tasks = [
        analyze_single_image(idx, img_info)
        for idx, img_info in enumerate(images)
    ]
    
    await asyncio.gather(*tasks, return_exceptions=True)
    return analyses
```

**Step 2: 修改 content expansion 为异步并发**

```python
async def _expand_content_async(self, paragraphs: List[Dict[str, Any]], image_analyses: Dict[int, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """异步扩展内容。"""
    expanded_paragraphs = []
    
    async def expand_single_paragraph(idx: int, para: Dict[str, Any]):
        try:
            text = para.get("text", "")
            para_images = para.get("images", [])
            
            image_context = ""
            if para_images:
                for img in para_images:
                    img_id = img.get("id", 0)
                    analysis = image_analyses.get(img_id, {})
                    if analysis.get("success") and analysis.get("analysis"):
                        image_context += f"\n{analysis['analysis']}"
            
            result = self.content_expander.expand_content(
                existing_text=text,
                image_analysis=image_context if image_context else None,
            )
            
            return {
                **para,
                "text": result.expanded_content if result.success else text,
                "expanded": result.success,
                "added_points": result.added_points,
                "references_to_images": result.references_to_images,
            }
        except Exception as e:
            return {
                **para,
                "text": para.get("text", ""),
                "expanded": False,
                "error": str(e),
            }
    
    tasks = [
        expand_single_paragraph(idx, para)
        for idx, para in enumerate(paragraphs)
    ]
    
    results = await asyncio.gather(*tasks)
    return list(results)
```

**Step 3: 修改 report_writer.py Workflow 使用异步**

```python
async def run_async(self, input_file: str, output_file: str = "output.docx") -> Dict[str, Any]:
    """异步运行工作流。"""
    state = {
        "input_file": input_file,
        "output_file": output_file,
        "success": False,
        "errors": [],
    }
    
    # 解析文档
    state = await self._parse_document_async(state)
    if not state.get("success"):
        return state
    
    # 提取图片
    state = await self._extract_images_async(state)
    if not state.get("success"):
        return state
    
    # 异步分析图片
    state = await self._analyze_images_async_wrapper(state)
    if not state.get("success"):
        return state
    
    # 异步扩展内容
    state = await self._expand_content_async_wrapper(state)
    if not state.get("success"):
        return state
    
    # 精炼内容
    state = self._refine_content(state)
    if not state.get("success"):
        return state
    
    # 格式化内容
    state = self._format_content(state)
    if not state.get("success"):
        return state
    
    # 综合生成
    state = await self._generate_comprehensive_report_async(state)
    if not state.get("success"):
        return state
    
    # 生成文档
    state = self._generate_document(state)
    return state
```

**Step 4: 添加综合生成 Agent**

在 `agents/` 目录下创建 `comprehensive_writer.py`：

```python
"""综合撰写 agent，将所有内容组织为连贯的报告。"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from utils.api_clients import vllm_client
from config import config


@dataclass
class ComprehensiveWritingResult:
    """综合撰写结果。"""
    success: bool
    report_content: str
    structure: List[str]
    issues_fixed: int


class ComprehensiveWriter:
    """综合撰写器，将所有内容组织为连贯的报告。"""

    def __init__(self):
        self.default_writer = vllm_client

    def write_comprehensive_report(
        self,
        title: str,
        headings: List[Dict[str, Any]],
        paragraphs: List[Dict[str, Any]],
        image_analyses: Dict[int, Dict[str, Any]],
    ) -> ComprehensiveWritingResult:
        """撰写综合报告。"""
        system_prompt = """你是一位专业的报告撰写专家。请根据提供的标题、标题结构、段落内容和图片分析，撰写一份连贯、逻辑正确、主题鲜明的报告。

要求：
1. 完整保留所有原文内容和图片
2. 在每个段落后或图片后追加整理后的内容
3. 确保报告结构清晰、逻辑连贯
4. 使用专业、正式的语言风格
5. 确保主题鲜明，围绕核心主题展开
6. 不要遗失任何原始内容"""
        
        content_context = self._build_content_context(title, headings, paragraphs, image_analyses)
        
        user_prompt = f"""请根据以下内容撰写综合报告：

{content_context}

请输出完整的报告内容。
"""
        
        result = self.default_writer.generate_text(
            f"{system_prompt}\n\n{user_prompt}",
            max_tokens=4000
        )
        
        if result["success"]:
            return ComprehensiveWritingResult(
                success=True,
                report_content=result["content"],
                structure=self._extract_structure(result["content"]),
                issues_fixed=0
            )
        
        return ComprehensiveWritingResult(
            success=False,
            report_content="",
            structure=[],
            issues_fixed=0
        )

    def _build_content_context(
        self,
        title: str,
        headings: List[Dict[str, Any]],
        paragraphs: List[Dict[str, Any]],
        image_analyses: Dict[int, Dict[str, Any]],
    ) -> str:
        """构建内容上下文。"""
        lines = []
        lines.append(f"标题: {title}")
        lines.append("")
        
        lines.append("=== 标题结构 ===")
        for heading in headings:
            lines.append(f"{'#' * heading.get('level', 1)} {heading.get('text', '')}")
        lines.append("")
        
        lines.append("=== 段落内容 ===")
        for idx, para in enumerate(paragraphs):
            lines.append(f"段落 {idx + 1}: {para.get('text', '')[:200]}...")
            para_images = para.get("images", [])
            for img in para_images:
                img_id = img.get("id", 0)
                analysis = image_analyses.get(img_id, {})
                if analysis.get("success"):
                    lines.append(f"图片 {img_id} 分析: {analysis.get('analysis', '')[:200]}...")
        lines.append("")
        
        return "\n".join(lines)

    def _extract_structure(self, content: str) -> List[str]:
        """提取报告结构。"""
        structure = []
        lines = content.split("\n")
        for line in lines:
            if line.startswith("#"):
                structure.append(line)
        return structure
```

**Step 5: 在 report_writer.py 中集成综合撰写**

添加 `_generate_comprehensive_report_async` 方法：

```python
async def _generate_comprehensive_report_async(self, state: Dict[str, Any]) -> Dict[str, Any]:
    """异步生成综合报告。"""
    try:
        from agents.comprehensive_writer import ComprehensiveWriter
        
        title = state.get("title", "Document")
        paragraphs = state.get("refined_paragraphs", [])
        image_analyses = state.get("image_analyses", {})
        
        writer = ComprehensiveWriter()
        result = writer.write_comprehensive_report(
            title=title,
            headings=state.get("headings", []),
            paragraphs=paragraphs,
            image_analyses=image_analyses,
        )
        
        if result.success:
            return {
                **state,
                "comprehensive_report": result.report_content,
                "report_structure": result.structure,
            }
        else:
            return self._add_error(state, "综合报告生成失败")
    
    except Exception as e:
        return self._add_error(state, f"综合报告生成错误: {str(e)}")
```

**Step 6: 修改 `_format_content` 方法**

```python
def _format_content(self, state: Dict[str, Any]) -> Dict[str, Any]:
    """格式化内容 - 在原文后追加生成内容。"""
    try:
        title = state.get("title", "Document")
        refined_paragraphs = state.get("refined_paragraphs", [])
        image_analyses = state.get("image_analyses", {})
        
        formatted = []
        
        for heading_info in state.get("headings", []):
            formatted.append(
                self.formatter.format_heading(
                    heading_info.get("level", 1), heading_info.get("text", "")
                )
            )
        
        if refined_paragraphs:
            for para in refined_paragraphs:
                original_text = para.get("text", "")
                formatted.append(
                    self.formatter.format_paragraph(
                        original_text, para.get("style", "Body Text")
                    )
                )
                
                para_images = para.get("images", [])
                for img in para_images:
                    img_id = img.get("id", 0)
                    if img_id in image_analyses:
                        analysis = image_analyses[img_id]
                        if analysis.get("success"):
                            analysis_text = analysis.get("analysis", "")
                            if analysis_text:
                                formatted.append(
                                    self.formatter.format_paragraph(
                                        f"[图片分析] {analysis_text}", "Body Text"
                                    )
                                )
        
        return {
            **state,
            "formatted_content": formatted,
            "output_path": state.get("output_file", "output.docx"),
        }
    
    except Exception as e:
        return self._add_error(state, f"格式化错误: {str(e)}")
```

**Step 7: 验证**

```bash
python main.py "/home/aixz/data/hxf/bigmodel/word_writer/东方激光专有AI模型建设方案-20260209.docx" -o test_output.docx -v
```

Expected: 并发处理、综合报告生成正常

**Step 8: 提交**

```bash
git add workflows/report_writer.py agents/comprehensive_writer.py
git commit -m "feat: 实现异步并发处理和综合撰写功能"
```

---

## Task 6: 修改 generator.py 支持在原文后追加内容

**Files:**
- Modify: `document/generator.py:166-183`

**Step 1: 修改 `_add_content_item` 方法**

```python
def _add_content_item(self, item: Dict[str, Any]) -> None:
    """Add a content item based on its type."""
    item_type = item.get("type", "")
    
    if item_type == "heading":
        self.add_heading(item.get("level", 1), item.get("text", ""))
    elif item_type == "paragraph":
        text = item.get("text", "")
        if text:
            self.add_paragraph(text, item.get("style"))
        
        # 如果有追加内容，则在原文后追加
        if "append_content" in item:
            append_text = item.get("append_content", "")
            if append_text:
                self.add_paragraph(append_text, "Body Text")
    elif item_type == "code":
        self.add_code_block(item.get("code", ""), item.get("language", "python"))
    elif item_type == "list":
        self.add_list(
            [i["text"] for i in item.get("items", [])], item.get("ordered", False)
        )
    elif item_type == "image":
        self.add_image(item.get("image_data", b""), item.get("caption", ""), 6.0)
        
        # 如果图片有分析内容，则追加
        if "analysis_content" in item:
            analysis_text = item.get("analysis_content", "")
            if analysis_text:
                self.add_paragraph(f"[图片分析] {analysis_text}", "Body Text")
    elif item_type == "table":
        self.add_table(item.get("rows", []), item.get("headers", []))
```

**Step 2: 修改 `_format_content` 方法以添加 append_content**

在 `report_writer.py` 中修改：

```python
def _format_content(self, state: Dict[str, Any]) -> Dict[str, Any]:
    """格式化内容 - 在原文后追加生成内容。"""
    try:
        title = state.get("title", "Document")
        refined_paragraphs = state.get("refined_paragraphs", [])
        image_analyses = state.get("image_analyses", {})
        
        formatted = []
        
        for heading_info in state.get("headings", []):
            formatted.append(
                self.formatter.format_heading(
                    heading_info.get("level", 1), heading_info.get("text", "")
                )
            )
        
        if refined_paragraphs:
            for para in refined_paragraphs:
                original_text = para.get("text", "")
                formatted.append(
                    self.formatter.format_paragraph_with_append(
                        original_text, para.get("style", "Body Text"),
                        para.get("append_content", "")
                    )
                )
                
                para_images = para.get("images", [])
                for img in para_images:
                    img_id = img.get("id", 0)
                    if img_id in image_analyses:
                        analysis = image_analyses[img_id]
                        if analysis.get("success"):
                            analysis_text = analysis.get("analysis", "")
                            if analysis_text:
                                formatted.append(
                                    self.formatter.format_image_analysis(
                                        analysis_text
                                    )
                                )
        
        return {
            **state,
            "formatted_content": formatted,
            "output_path": state.get("output_file", "output.docx"),
        }
    
    except Exception as e:
        return self._add_error(state, f"格式化错误: {str(e)}")
```

**Step 3: 在 formatter.py 中添加新方法**

```python
def format_paragraph_with_append(self, text: str, style: str, append: str) -> Dict[str, Any]:
    """格式化段落并追加内容。"""
    return {
        "type": "paragraph",
        "text": text,
        "style": style,
        "append_content": append,
    }

def format_image_analysis(self, analysis: str) -> Dict[str, Any]:
    """格式化图片分析内容。"""
    return {
        "type": "paragraph",
        "text": f"[图片分析] {analysis}",
        "style": "Body Text",
    }
```

**Step 4: 验证**

```bash
python main.py "/home/aixz/data/hxf/bigmodel/word_writer/东方激光专有AI模型建设方案-20260209.docx" -o test_output.docx -v
```

Expected: 在原文后正确追加内容

**Step 5: 提交**

```bash
git add document/generator.py document/formatter.py
git commit -m "feat: 支持在原文后追加生成内容"
```

---

## Task 7: 测试和验证

**Files:**
- Test: 所有修改的文件

**Step 1: 运行完整测试**

```bash
python main.py "/home/aixz/data/hxf/bigmodel/word_writer/东方激光专有AI模型建设方案-20260209.docx" -o final_output.docx -v --save-intermediate test_results/
```

Expected: 生成 `final_output.docx` 且中间结果正确

**Step 2: 检查 Markdown 预览**

```bash
ls -la *preview.md
```

Expected: 存在预览文件

**Step 3: 检查输出内容**

```bash
python -c "from docx import Document; doc = Document('final_output.docx'); print('\\n'.join([p.text for p in doc.paragraphs[:50]]))"
```

Expected: 输出包含原文和追加内容

**Step 4: 性能测试**

```bash
time python main.py "/home/aixz/data/hxf/bigmodel/word_writer/东方激光专有AI模型建设方案-20260209.docx" -o final_output.docx
```

Expected: 比串行处理更快

**Step 5: 提交**

```bash
git add .
git commit -m "test: 添加完整测试"
```
