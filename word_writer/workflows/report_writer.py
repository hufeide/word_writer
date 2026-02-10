"""Report Writer Workflow using LangGraph StateGraph."""

import asyncio
import os
import io
import sys
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
import re
from langgraph.graph import StateGraph, END

from document.parser import DocumentParser
from document.formatter import DocumentFormatter
from document.generator import DocumentGenerator
from agents.image_analyzer import ImageAnalyzer
from agents.content_expander import ContentExpander
from config import config


@dataclass
class WorkflowState:
    """State for the report writer workflow."""

    input_file: str = ""
    output_file: str = "output.docx"

    parsed_content: Dict[str, Any] = field(default_factory=dict)
    title: str = "Document"
    headings: List[Dict[str, Any]] = field(default_factory=list)
    paragraphs: List[Dict[str, Any]] = field(default_factory=list)
    images: List[Dict[str, Any]] = field(default_factory=list)

    expanded_headings: List[Dict[str, Any]] = field(default_factory=list)
    image_analyses: Dict[int, Dict[str, Any]] = field(default_factory=dict)

    formatted_content: List[Dict[str, Any]] = field(default_factory=list)
    output_path: str = ""
    success: bool = False
    errors: List[str] = field(default_factory=list)


class ReportWriterWorkflow:
    """Workflow for processing Markdown documents."""

    def __init__(self):
        self.parser = DocumentParser()
        self.formatter = DocumentFormatter()
        self.generator = DocumentGenerator()
        self.image_analyzer = ImageAnalyzer()
        self.content_expander = ContentExpander()

        self.graph = self._create_graph().compile()

    def _create_graph(self) -> StateGraph:
        """Create the workflow graph."""
        workflow = StateGraph(WorkflowState)

        workflow.add_node("parse_document", self._parse_document)
        workflow.add_node("wait_for_user", self._wait_for_user_adjustment)
        workflow.add_node("expand_content", self._expand_content)
        workflow.add_node("format_content", self._format_content)
        workflow.add_node("generate_document", self._generate_document)

        workflow.add_edge("parse_document", "wait_for_user")
        workflow.add_edge("wait_for_user", "expand_content")
        workflow.add_edge("expand_content", "format_content")
        workflow.add_edge("format_content", "generate_document")
        workflow.add_edge("generate_document", END)

        workflow.set_entry_point("parse_document")

        return workflow

    def _parse_document(self, state: WorkflowState) -> WorkflowState:
        """Parse the document and organize content by headings."""
        try:
            input_file = state.input_file

            if not os.path.exists(input_file):
                return WorkflowState(
                    input_file=input_file,
                    output_file=state.output_file,
                    success=False,
                    errors=[f"File not found: {input_file}"],
                )

            # 检查是否为docx文件
            if input_file.lower().endswith('.docx'):
                # 使用DocumentParser解析docx文件
                content = self.parser.parse(input_file)
                
                # 生成临时markdown文件路径
                temp_md_file = os.path.join(os.path.dirname(input_file), f"{os.path.splitext(os.path.basename(input_file))[0]}.md")
                
                # 保存为markdown并保存图片
                self.parser.save_as_markdown(content, temp_md_file, save_images=True)
                
                # 直接使用解析后的内容，而不是通过解析markdown文件来获取
                parsed_data = self.parser.load_from_content(content)
            else:
                # 直接读取markdown文件
                with open(input_file, "r", encoding="utf-8") as f:
                    markdown_content = f.read()

                parsed_data = self._parse_markdown(markdown_content, input_file)

            return WorkflowState(
                input_file=input_file,
                output_file=state.output_file,
                parsed_content=parsed_data,
                title=parsed_data.get("title", "Document"),
                headings=parsed_data.get("headings", []),
                paragraphs=parsed_data.get("paragraphs", []),
                images=parsed_data.get("images", []),
            )

        except Exception as e:
            return WorkflowState(
                input_file=state.input_file,
                output_file=state.output_file,
                success=False,
                errors=[f"Parse error: {str(e)}"],
            )

    def _parse_markdown(self, markdown_content: str, input_file: str = "") -> Dict[str, Any]:
        """Parse markdown content and organize by headings."""

        lines = markdown_content.split("\n")

        headings = []
        images = []
        paragraphs = []

        current_heading = None
        current_paragraph_text = []
        current_heading_level = 0
        image_counter = 0
        in_code_block = False
        code_block_lang = ""

        i = 0
        while i < len(lines):
            line = lines[i]
            stripped_line = line.strip()

            # 处理代码块
            if stripped_line.startswith("```") or stripped_line.startswith("~~~"):
                if in_code_block:
                    # 代码块结束
                    in_code_block = False
                    if current_heading:
                        current_paragraph_text.append(line)
                else:
                    # 代码块开始
                    in_code_block = True
                    code_block_lang = stripped_line[3:].strip()
                    if current_heading:
                        current_paragraph_text.append(line)
                i += 1
                continue

            # 处理标题
            heading_match = re.match(r"^(#{1,6})\s+(.+)$", stripped_line)
            if heading_match and not in_code_block:
                level = len(heading_match.group(1))
                text = heading_match.group(2).strip()

                # 保存当前标题及其内容
                if current_heading and current_paragraph_text:
                    headings.append(
                        {
                            "level": current_heading_level,
                            "text": current_heading,
                            "content": "\n".join(current_paragraph_text),
                            "paragraphs": [
                                {
                                    "text": "\n".join(current_paragraph_text),
                                    "style": "Body Text",
                                }
                            ],
                        }
                    )

                current_heading = text
                current_heading_level = level
                current_paragraph_text = []
                i += 1
                continue

            # 处理图片（无论是否有标题都能处理）
            if not in_code_block:
                img_match = re.match(r"^!\[(.*?)\]\((.*?)\)$", stripped_line)
                if img_match:
                    caption = img_match.group(1)
                    img_path = img_match.group(2)
                    image_counter += 1
                    
                    # 尝试查找图片文件，处理相对路径
                    img_full_path = img_path
                    if not os.path.exists(img_full_path):
                        # 尝试在当前工作目录查找
                        img_full_path = os.path.join(os.getcwd(), img_path)
                    if not os.path.exists(img_full_path) and input_file:
                        # 尝试在输入文件所在目录查找
                        img_full_path = os.path.join(os.path.dirname(input_file), img_path)
                    
                    if os.path.exists(img_full_path):
                        try:
                            with open(img_full_path, "rb") as f:
                                img_data = f.read()
                            images.append(
                                {
                                    "id": image_counter,
                                    "caption": caption,
                                    "blob": img_data,
                                    "path": img_full_path,
                                    "width": 600,
                                    "height": 400,
                                }
                            )
                            # 将图片添加到段落中
                            para_images = [
                                {
                                    "id": image_counter,
                                    "caption": caption,
                                    "blob": img_data,
                                    "width": 600,
                                    "height": 400,
                                }
                            ]
                            if current_heading:
                                # 如果有标题，将图片添加到当前段落文本
                                current_paragraph_text.append(line)
                            else:
                                # 如果没有标题，创建新段落
                                paragraphs.append(
                                    {
                                        "text": "",
                                        "style": "Body Text",
                                        "images": para_images,
                                    }
                                )
                        except Exception as e:
                            # 处理文件读取错误
                            if current_heading:
                                current_paragraph_text.append(line)
                            else:
                                paragraphs.append(
                                    {
                                        "text": f"![{caption}]({img_path})",
                                        "style": "Body Text",
                                        "images": [],
                                    }
                                )
                    else:
                        # 图片文件不存在
                        if current_heading:
                            current_paragraph_text.append(line)
                        else:
                            paragraphs.append(
                                {
                                    "text": f"![{caption}]({img_path})",
                                    "style": "Body Text",
                                    "images": [],
                                }
                            )
                else:
                    # 处理普通文本和其他元素
                    if current_heading:
                        current_paragraph_text.append(line)
                    else:
                        # 处理文档开头的内容（无标题部分）
                        if stripped_line:
                            paragraphs.append(
                                {
                                    "text": line,
                                    "style": "Body Text",
                                    "images": [],
                                }
                            )

            i += 1

        # 保存最后一个标题及其内容
        if current_heading and current_paragraph_text:
            headings.append(
                {
                    "level": current_heading_level,
                    "text": current_heading,
                    "content": "\n".join(current_paragraph_text),
                    "paragraphs": [
                        {
                            "text": "\n".join(current_paragraph_text),
                            "style": "Body Text",
                        }
                    ],
                }
            )

        return {
            "title": "Document",
            "headings": headings,
            "paragraphs": paragraphs,
            "images": images,
        }

    def _wait_for_user_adjustment(self, state: WorkflowState) -> WorkflowState:
        """Wait for user to adjust the markdown preview file."""
        if getattr(state, 'parsed_content', {}).get("skip_user_adjustment"):
            if getattr(state, 'parsed_content', {}).get("verbose"):
                print("Skipping user adjustment step (skip_user_adjustment=True)")
            return WorkflowState(
                input_file=state.input_file,
                output_file=state.output_file,
                parsed_content=getattr(state, "parsed_content", {}),
                title=getattr(state, "title", "Document"),
                headings=getattr(state, "headings", []),
                paragraphs=getattr(state, "paragraphs", []),
                images=getattr(state, "images", []),
                expanded_headings=getattr(state, "expanded_headings", []),
                image_analyses=getattr(state, "image_analyses", {}),
                formatted_content=getattr(state, "formatted_content", []),
                output_path=getattr(state, "output_path", ""),
                success=getattr(state, "success", False),
                errors=getattr(state, "errors", []),
            )

        print(f"\n{'=' * 60}")
        print(f"请手动编辑以下文件以调整段落结构和标题层级：")
        print(f"  {state.input_file}")
        print(f"\n调整完成后保存文件，然后按回车键继续...")
        print(f"{'=' * 60}\n")

        try:
            input("按回车键继续...")
        except (KeyboardInterrupt, EOFError):
            return WorkflowState(
                input_file=state.input_file,
                output_file=state.output_file,
                parsed_content=getattr(state, "parsed_content", {}),
                title=getattr(state, "title", "Document"),
                headings=getattr(state, "headings", []),
                paragraphs=getattr(state, "paragraphs", []),
                images=getattr(state, "images", []),
                expanded_headings=getattr(state, "expanded_headings", []),
                image_analyses=getattr(state, "image_analyses", {}),
                formatted_content=getattr(state, "formatted_content", []),
                output_path=getattr(state, "output_path", ""),
                success=False,
                errors=["User cancelled"],
            )

        return state

    def _expand_content(self, state: WorkflowState) -> WorkflowState:
        """Expand content based on image analysis."""
        try:
            from concurrent.futures import ThreadPoolExecutor

            headings = state.headings
            images = state.images

            expanded_headings = []
            image_analyses = {}

            def analyze_single_image(idx: int, img: Dict[str, Any]) -> tuple:
                try:
                    img_id = img.get("id", idx)
                    image_path = img.get("path", "")

                    if image_path and os.path.exists(image_path):
                        with open(image_path, "rb") as f:
                            img_data = f.read()

                        from PIL import Image
                        import io

                        image_obj = Image.open(io.BytesIO(img_data))
                        # 使用大模型对图片做流程解析
                        result = self.image_analyzer.analyze_image(image_obj)

                        return img_id, {
                            "id": img_id,
                            "caption": img.get("caption", f"Image {img_id}"),
                            "analysis": result.content if result.success else "",
                            "summary": result.summary,
                            "key_points": result.key_points,
                            "success": result.success,
                        }
                    else:
                        return img_id, {
                            "id": img_id,
                            "caption": img.get("caption", f"Image {img_id}"),
                            "success": False,
                            "error": "Image file not found",
                        }

                except Exception as e:
                    img_id = img.get("id", idx)
                    return img_id, {
                        "id": img_id,
                        "caption": img.get("caption", f"Image {img_id}"),
                        "success": False,
                        "error": str(e),
                    }

            def expand_single_heading(idx: int, heading: Dict[str, Any]) -> tuple:
                try:
                    heading_level = heading.get("level", 1)
                    heading_text = heading.get("text", "")
                    heading_content = heading.get("content", "")
                    paragraph_list = heading.get("paragraphs", [])

                    heading_images = []
                    for para in paragraph_list:
                        para_images = para.get("images", [])
                        heading_images.extend(para_images)
                        
                        # 从段落文本中提取图片引用
                        import re
                        text = para.get("text", "")
                        # 匹配markdown图片格式: ![caption](path)
                        img_matches = re.findall(r"!\[(.*?)\]\((.*?)\)", text)
                        for caption, img_path in img_matches:
                            # 提取图片id（如果路径包含id）
                            img_id_match = re.search(r"image_(\d+)\.png", img_path)
                            if img_id_match:
                                img_id = int(img_id_match.group(1))
                                # 创建图片对象并添加到heading_images
                                heading_images.append({
                                    "id": img_id,
                                    "caption": caption,
                                    "path": img_path,
                                    "width": 600,
                                    "height": 400
                                })

                    # 综合图片信息
                    image_context = ""
                    for img in heading_images:
                        img_id = img.get("id", 0)
                        # 从已经分析完成的image_analyses中获取结果
                        if img_id in image_analyses:
                            img_analysis = image_analyses[img_id]
                            if img_analysis.get("success"):
                                if img_analysis.get("analysis"):
                                    image_context += f"\n{img_analysis['analysis']}"
                                if img_analysis.get("key_points"):
                                    image_context += f"\n关键点: {', '.join(img_analysis['key_points'])}"
                                if img_analysis.get("summary"):
                                    image_context += f"\n摘要: {img_analysis['summary']}"

                    # 合并所有内容进行一次性重新整理
                    # 包括标题内容、所有段落内容和图片信息
                    combined_content = f"# {heading_text}\n\n{heading_content}\n\n"
                    for i, para in enumerate(paragraph_list):
                        para_text = para.get("text", "")
                        if para_text.strip():
                            combined_content += f"## 段落 {i+1}\n{para_text}\n\n"
                        
                        # 添加段落相关图片信息（从text中提取的图片）
                        import re
                        text = para.get("text", "")
                        img_matches = re.findall(r"!\[(.*?)\]\((.*?)\)", text)
                        for caption, img_path in img_matches:
                            img_id_match = re.search(r"image_(\d+)\.png", img_path)
                            if img_id_match:
                                img_id = int(img_id_match.group(1))
                                if img_id in image_analyses:
                                    img_analysis = image_analyses[img_id]
                                    if img_analysis.get("success"):
                                        combined_content += f"\n### 图片分析：{caption}\n"
                                        if img_analysis.get("summary"):
                                            combined_content += f"摘要: {img_analysis['summary']}\n"
                                        if img_analysis.get("key_points"):
                                            combined_content += f"关键点: {', '.join(img_analysis['key_points'])}\n"
                                        if img_analysis.get("analysis"):
                                            combined_content += f"详细分析: {img_analysis['analysis']}\n"
                        
                        # 添加段落相关图片信息（从images列表中获取的图片）
                        para_images = para.get("images", [])
                        for img in para_images:
                            img_id = img.get("id", 0)
                            if img_id in image_analyses:
                                img_analysis = image_analyses[img_id]
                                if img_analysis.get("success"):
                                    combined_content += f"\n### 图片分析：{img_analysis.get('caption', f'Image {img_id}')}\n"
                                    if img_analysis.get("summary"):
                                        combined_content += f"摘要: {img_analysis['summary']}\n"
                                    if img_analysis.get("key_points"):
                                        combined_content += f"关键点: {', '.join(img_analysis['key_points'])}\n"
                                    if img_analysis.get("analysis"):
                                        combined_content += f"详细分析: {img_analysis['analysis']}\n"

                    # 对所有内容进行一次性重新整理
                    result = self.content_expander.expand_content(
                        existing_text=combined_content,
                        image_analysis=image_context if image_context else None,
                    )

                    # 处理扩展结果
                    if result.success:
                        expanded_content = result.expanded_content
                        # 这里可以根据需要对扩展结果进行解析，分解回标题和段落结构
                        # 为了保持兼容性，我们仍然使用原始的段落结构，但更新内容
                        expanded_paragraphs = []
                        for para in paragraph_list:
                            para_text = para.get("text", "")
                            expanded_paragraphs.append(
                                {
                                    **para,
                                    "text": para_text,  # 保持原始段落文本
                                    "expanded": True,
                                }
                            )
                        
                        return idx, {
                            "level": heading_level,
                            "text": heading_text,
                            "content": expanded_content,  # 使用扩展后的完整内容
                            "paragraphs": expanded_paragraphs,
                            "expanded": True,
                        }
                    else:
                        # 如果扩展失败，保持原始内容
                        return idx, {
                            "level": heading_level,
                            "text": heading_text,
                            "content": heading_content,
                            "paragraphs": paragraph_list,
                            "expanded": False,
                        }

                except Exception as e:
                    return idx, {
                        **heading,
                        "expanded": False,
                        "error": str(e),
                    }

            # 第一步：先分析所有图片
            print("=== 开始分析图片 ===")
            with ThreadPoolExecutor(max_workers=4) as executor:
                image_futures = []
                for idx, image in enumerate(images):
                    image_futures.append(executor.submit(analyze_single_image, idx, image))

                for future in image_futures:
                    idx, result = future.result()
                    image_analyses[idx] = result
                    if result.get("success"):
                        print(f"✓ 图片 {result.get('id')} 分析完成")
                    else:
                        print(f"✗ 图片 {result.get('id')} 分析失败: {result.get('error')}")

            # 第二步：使用图片分析结果扩展内容
            print("\n=== 开始扩展内容 ===")
            with ThreadPoolExecutor(max_workers=4) as executor:
                heading_futures = []
                for idx, heading in enumerate(headings):
                    heading_futures.append(executor.submit(expand_single_heading, idx, heading))

                for future in heading_futures:
                    idx, result = future.result()
                    while len(expanded_headings) <= idx:
                        expanded_headings.append(None)
                    expanded_headings[idx] = result
                    print(f"✓ 标题 '{result.get('text')}' 内容扩展完成")

            expanded_headings = [h for h in expanded_headings if h is not None]

            return WorkflowState(
                input_file=state.input_file,
                output_file=state.output_file,
                parsed_content=state.parsed_content,
                title=state.title,
                headings=state.headings,
                paragraphs=state.paragraphs,
                images=state.images,
                expanded_headings=expanded_headings,
                image_analyses=image_analyses,
                formatted_content=state.formatted_content,
                output_path=state.output_path,
                success=state.success,
                errors=state.errors,
            )

        except Exception as e:
            return WorkflowState(
                input_file=state.input_file,
                output_file=state.output_file,
                parsed_content=state.parsed_content,
                title=state.title,
                headings=state.headings,
                paragraphs=state.paragraphs,
                images=state.images,
                expanded_headings=state.expanded_headings,
                image_analyses=state.image_analyses,
                formatted_content=state.formatted_content,
                output_path=state.output_path,
                success=False,
                errors=[f"Content expansion error: {str(e)}"],
            )

    def _format_content(self, state: WorkflowState) -> WorkflowState:
        """Format the content with LLM-based document reorganization."""
        try:
            # 直接用 \n 拼接 expanded_headings 的各个部分内容
            all_content = []
            
            # 遍历 expanded_headings
            for heading in state.expanded_headings:
                if isinstance(heading, dict):
                    # 添加标题
                    level = heading.get("level", 1)
                    text = heading.get("text", "")
                    all_content.append(f"{'#' * level} {text}")
                    
                    # 添加标题下的内容
                    content = heading.get("content", "")
                    if content:
                        all_content.append(content)
            
            # 拼接所有内容
            full_content = '\n\n'.join(all_content)
            
            # 准备图片信息
            image_info = []
            for i, img_data in enumerate(state.images):
                img_id = str(i + 1)
                image_info.append({
                    "id": img_id,
                    "caption": img_data.get("caption", f"图片 {img_id}"),
                    "description": img_data.get("description", "")
                })
            
            # 构建大模型提示
            prompt = f"""请对以下文档进行整理和润色，要求：
1. 保持原有的文章结构和目录层级，不要改变结构
2. 优化内容表达，提高可读性和流畅性
3. 确保图片正确插入到与其相关的内容附近
4. 保持原有的关键信息和数据，不要遗漏
5. 输出格式为：
   - 标题：使用 # 标记级别（保持原有层级）
   - 段落：正常文本
   - 图片：使用 ![图片描述](图片ID) 格式，其中图片ID为数字（1, 2, 3...）

重要要求：
- 保持原有的文章结构和标题层级不变
- 不要添加或删除标题，保持原有标题结构
- 图片引用必须严格使用上述格式，不要使用其他格式
- 每个图片ID必须对应下面提供的图片信息中的ID
- 图片应该插入到与其相关的内容附近，特别是在图片描述的附近
- 不要修改图片ID，保持与图片信息中的ID一致
- 确保每个图片都有对应的图片引用，不要遗漏任何图片

图片占位符使用说明：
- 请在需要插入图片的位置使用上述图片引用格式
- 每个图片必须引用一次，确保图片能够显示
- 图片描述应该简洁明了，反映图片内容
- 图片引用应该插入到图片描述的附近，例如："该流程图（见图1）展示了..." 后面应该紧跟图片引用

示例：
- 正确格式：![系统架构图](1)
- 正确格式：![数据流程图](2)
- 错误格式：<img src="image_1.png">
- 错误格式：![图片](image_1)

当前文档内容：
{full_content}

图片信息：
{chr(10).join([f"图片 {img['id']}: {img['caption']} - {img['description']}" for img in image_info])}

请按照上述要求对文档进行整理，确保保持原有结构的同时，正确插入图片引用，并且每个图片都有对应的引用。
"""
            
            # 调用 api_clients.py 中的 vllm_client 进行内容整理
            from word_writer.utils.api_clients import vllm_client
            result = vllm_client.generate_text(prompt, max_tokens=4096, temperature=0.1)
            
            # 检查大模型调用是否成功
            if not result.get("success", False):
                return WorkflowState(
                    input_file=state.input_file,
                    output_file=state.output_file,
                    success=False,
                    errors=[f"LLM generation failed: {result.get('error', 'Unknown error')}"],
                )
            
            # 解析大模型输出，重新组织内容
            formatted_content = []
            llm_response = result.get("content", "")
            
            # 按行处理大模型输出
            lines = llm_response.strip().split('\n')
            current_paragraph = []
            image_pattern = re.compile(r"!\[(.*?)\]\((.*?)\)")
            # import re

            # image_pattern = re.compile(r"!\[(.*?)\]\((.*?)\)")

            for line in lines:
                line = line.strip()
                if not line:
                    if current_paragraph:
                        formatted_content.append({
                            "type": "paragraph",
                            "text": ' '.join(current_paragraph),
                            "style": "Body Text"
                        })
                        current_paragraph = []
                    continue

                # ---------- 标题 ----------
                if line.startswith('#'):
                    if current_paragraph:
                        formatted_content.append({
                            "type": "paragraph",
                            "text": ' '.join(current_paragraph),
                            "style": "Body Text"
                        })
                        current_paragraph = []

                    heading_level = len(line.split(' ')[0])
                    heading_text = line[heading_level:].strip()
                    formatted_content.append({
                        "type": "heading",
                        "level": heading_level,
                        "text": heading_text
                    })
                    continue

                # ---------- 图片（可行内） ----------
                img_matches = list(image_pattern.finditer(line))
                if img_matches:
                    # 1️⃣ 先处理图片前的文字
                    text_before = image_pattern.split(line)[0].strip()
                    if text_before:
                        current_paragraph.append(text_before)

                    # 2️⃣ 结束当前段落
                    if current_paragraph:
                        formatted_content.append({
                            "type": "paragraph",
                            "text": ' '.join(current_paragraph),
                            "style": "Body Text"
                        })
                        current_paragraph = []

                    # 3️⃣ 逐个生成 image item
                    for match in img_matches:
                        caption = match.group(1)
                        img_ref = match.group(2)

                        # 提取图片 ID
                        img_id = None
                        num_match = re.search(r"(\d+)", img_ref)
                        if num_match:
                            img_id = num_match.group(1)

                        found_image = None
                        if img_id:
                            for img in state.images:
                                if str(img.get("id")) == img_id:
                                    found_image = img
                                    break

                        if not found_image and state.images:
                            found_image = state.images[0]

                        if found_image:
                            image_data = (
                                found_image.get("blob")
                                or found_image.get("image_data")
                                or found_image.get("data")
                            )

                            if image_data:
                                formatted_content.append({
                                    "type": "image",
                                    "image_data": image_data,
                                    "caption": caption,
                                    "width": found_image.get("width", 6.0)
                                })

                    # 4️⃣ 处理图片后的文字
                    text_after = image_pattern.split(line)[-1].strip()
                    if text_after:
                        current_paragraph.append(text_after)

                    continue

                # ---------- 普通文本 ----------
                current_paragraph.append(line)

            
            # 添加最后一个段落
            if current_paragraph:
                formatted_content.append({
                    "type": "paragraph",
                    "text": ' '.join(current_paragraph),
                    "style": "Body Text"
                })
            
            # 确保所有图片都被包含
            if state.images:
                # 检查哪些图片已经被添加
                added_image_ids = []
                for item in formatted_content:
                    if item.get("type") == "image":
                        # 尝试从图片数据中获取ID
                        for i, img_data in enumerate(state.images):
                            # 使用 image_data 字段进行比较
                            item_image_data = item.get("image_data", b"")
                            # 尝试从不同字段获取图片数据进行比较
                            img_data_blob = img_data.get("blob", b"")
                            img_data_image_data = img_data.get("image_data", b"")
                            img_data_data = img_data.get("data", b"")
                            
                            if (item_image_data == img_data_blob or 
                                item_image_data == img_data_image_data or 
                                item_image_data == img_data_data):
                                added_image_ids.append(i)
                                break
                
                # 添加未被包含的图片
                # 这样即使大模型没有生成图片引用，图片也会被添加
                for i, img_data in enumerate(state.images):
                    if i not in added_image_ids:
                        # 确保图片数据正确提取（从 blob 字段获取）
                        image_data = img_data.get("blob", b"")
                        if not image_data and isinstance(img_data, dict):
                            # 尝试从其他可能的字段获取图片数据
                            image_data = img_data.get("image_data", b"") or img_data.get("data", b"")
                        
                        # 添加图片项
                        formatted_content.append({
                            "type": "image",
                            "image_data": image_data,
                            "caption": img_data.get("caption", f"图片 {i+1}"),
                            "width": img_data.get("width", 6.0)
                        })
            
            return WorkflowState(
                input_file=state.input_file,
                output_file=state.output_file,
                title=state.title,
                parsed_content=state.parsed_content,
                formatted_content=formatted_content,
                images=state.images,
                output_path=state.output_path,
                success=True
            )

        except Exception as e:
            return WorkflowState(
                input_file=state.input_file,
                output_file=state.output_file,
                success=False,
                errors=[f"Formatting error: {str(e)}"],
            )

    def _generate_document(self, state: WorkflowState) -> WorkflowState:
        """生成最终文档
        
        针对高性能和调试环境优化的文档生成函数，处理格式化内容并保存为Word文档。
        
        Args:
            state: 工作流状态对象，包含格式化内容和输出路径等信息
        
        Returns:
            更新后的工作流状态对象，包含成功标志和错误信息（如果有）
        """
        try:
            # 1. 显式提取，减少对 state 对象的频繁属性访问
            formatted_content = state.formatted_content
            output_path = state.output_file
            document_title = getattr(state, "title", "东方激光报告")

            # 初始化文档
            self.generator.create_document(document_title)

            # 处理内容项
            for item in formatted_content:
                item_type = item.get("type")

                if item_type == "heading":
                    # 添加标题
                    self.generator.add_heading(
                        item.get("level", 1),
                        item.get("text", "")
                    )

                elif item_type == "paragraph":
                    # 添加段落
                    self.generator.add_paragraph(
                        item.get("text", ""),
                        item.get("style", "Body Text")
                    )

                elif item_type == "image":
                    image_data = item.get("image_data")
                    if not image_data or not isinstance(image_data, bytes):
                        continue

                    raw_width = item.get("width", 6.0)
                    calculated_width = raw_width / 300.0 if raw_width > 600 else raw_width

                    # ✅ 直接传 bytes
                    self.generator.add_image(
                        image_data,
                        item.get("caption", "图片说明"),
                        min(calculated_width, 6.0)
                    )

                    # ⚠️ 不要立刻 close
                    # 让 document.save() 完成后再由 GC 处理
                    # item["image_data"] = None

            # 保存文档
            self.generator.save(output_path)

            # 更新状态
            state.success = True
            return state

        except Exception as e:
            # 记录错误
            state.success = False
            state.errors = [f"文档生成失败: {str(e)}"]
            return state

    def run(self, input_file: str, output_file: str = "output.docx") -> Dict[str, Any]:
        """Run the workflow."""
        if not os.path.exists(input_file):
            return {
                "success": False,
                "errors": [f"Input file not found: {input_file}"],
                "input_file": input_file,
            }

        state = WorkflowState(input_file=input_file, output_file=output_file)

        result = self.graph.invoke(state)

        if isinstance(result, dict):
            return result

        return {
            "success": result.success,
            "output_file": result.output_file,
            "title": result.title,
            "errors": result.errors,
            "metadata": result.metadata,
        }

    def save_intermediate_results(self, state: WorkflowState, output_dir: str) -> None:
        """Save intermediate results for debugging."""
        os.makedirs(output_dir, exist_ok=True)

        if state.parsed_content:
            with open(os.path.join(output_dir, "parsed_content.txt"), "w") as f:
                f.write(str(state.parsed_content))

        if state.formatted_content:
            with open(os.path.join(output_dir, "formatted_content.txt"), "w") as f:
                for item in state.formatted_content:
                    f.write(str(item) + "\n")


def generate_document_with_sections(
    sections: List[Dict[str, Any]],
    title: str = "Document",
    output_path: str = "output.docx",
) -> bool:
    """Generate a document from sections."""
    generator = DocumentGenerator()
    generator.create_document(title)

    for section in sections:
        content = section.get("content", [])
        for item in content:
            generator._add_content_item(item)

    return generator.save(output_path)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Report Writer Workflow")
    parser.add_argument("input_file", help="Input markdown file")
    parser.add_argument("-o", "--output", default="output.docx", help="Output file")

    args = parser.parse_args()

    workflow = ReportWriterWorkflow()
    result = workflow.run(args.input_file, args.output)

    if result.get("success"):
        print(f"✓ Document generated: {result.get('output_file')}")
    else:
        print(f"✗ Errors: {result.get('errors')}")
