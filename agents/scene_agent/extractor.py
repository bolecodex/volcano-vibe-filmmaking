"""
🔍 场景提取器

核心场景提取逻辑：
- 使用 LLM 从章节内容提取场景
- 并发处理多个章节
- 合并相似场景
"""

import re
import json
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

from langsmith import traceable
from langchain_core.messages import HumanMessage, SystemMessage

from core.state import OutputManager, ArtifactType
from core.domain import (
    EnvironmentScene,
    SceneState,
)
from .prompts import (
    SCENE_EXTRACTION_PROMPT,
    SCENE_MERGE_PROMPT,
)


class SceneExtractor:
    """场景提取器"""
    
    def __init__(self, output_manager: OutputManager, llm: Any = None, style: str = ""):
        """
        初始化场景提取器
        
        Args:
            output_manager: 统一输出管理器
            llm: LLM 实例
            style: 用户指定的风格
        """
        self.output_manager = output_manager
        self.llm = llm
        self.state = SceneState()
        self.state.style = style
        
        # 配置
        self.max_chapter_chars = 8000  # 章节内容最大字符数
    
    def set_llm(self, llm: Any):
        """设置 LLM 实例"""
        self.llm = llm
    
    def set_style(self, style: str):
        """设置风格"""
        self.state.style = style
    
    def _ensure_llm(self):
        """确保 LLM 已设置"""
        if self.llm is None:
            raise ValueError("LLM 未设置，请先调用 set_llm()")
    
    # ========================================================================
    # 章节加载
    # ========================================================================
    
    def load_chapters_from_project(self) -> Dict[str, Any]:
        """从当前项目加载章节目录"""
        chapters_dir = self.output_manager.root_dir / "phase1_analysis" / "chapters"
        
        if not chapters_dir.exists():
            raise ValueError(f"章节目录不存在: {chapters_dir}")
        
        return self.load_chapters_dir(str(chapters_dir))
    
    def load_chapters_dir(self, chapters_dir: str) -> Dict[str, Any]:
        """加载章节目录"""
        path = Path(chapters_dir)
        if not path.exists():
            raise ValueError(f"目录不存在: {chapters_dir}")
        
        # 支持 .txt 和 .md 两种格式
        chapter_files = sorted(path.glob("chapter_*.txt"))
        if not chapter_files:
            chapter_files = sorted(path.glob("chapter_*.md"))
        if not chapter_files:
            raise ValueError(f"未找到章节文件: {chapters_dir}")
        
        self.state.chapters_dir = str(path)
        self.state.chapter_count = len(chapter_files)
        
        return {
            "chapters_dir": str(path),
            "chapter_count": len(chapter_files),
        }
    
    def read_chapter(self, chapter_index: int) -> Optional[str]:
        """读取单个章节内容"""
        if not self.state.chapters_dir:
            return None
        
        # 支持 .txt 和 .md 两种格式
        chapter_file = Path(self.state.chapters_dir) / f"chapter_{chapter_index:03d}.txt"
        if not chapter_file.exists():
            chapter_file = Path(self.state.chapters_dir) / f"chapter_{chapter_index:03d}.md"
        if not chapter_file.exists():
            return None
        
        with open(chapter_file, 'r', encoding='utf-8') as f:
            return f.read()
    
    def read_all_chapters(self) -> List[Tuple[int, str]]:
        """读取所有章节"""
        if not self.state.chapters_dir:
            return []
        
        chapters = []
        path = Path(self.state.chapters_dir)
        
        # 支持 .txt 和 .md 两种格式
        chapter_files = sorted(path.glob("chapter_*.txt"))
        if not chapter_files:
            chapter_files = sorted(path.glob("chapter_*.md"))
        for chapter_file in chapter_files:
            match = re.search(r'chapter_(\d+)\.(txt|md)', chapter_file.name)
            if match:
                index = int(match.group(1))
                with open(chapter_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                chapters.append((index, content))
        
        return chapters

    # ========================================================================
    # LLM 调用辅助
    # ========================================================================
    
    @traceable(name="SceneExtractor._call_llm", run_type="llm")
    def _call_llm(self, prompt: str, system_prompt: str = None) -> str:
        """调用 LLM 并返回响应文本"""
        self._ensure_llm()
        
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        
        response = self.llm.invoke(messages)
        return response.content
    
    def _parse_json_response(self, response: str) -> Any:
        """解析 LLM 返回的 JSON"""
        if response is None:
            return []
        
        if isinstance(response, (list, dict)):
            return response
        
        content = str(response).strip()
        if not content:
            return []
        
        try:
            # 提取 JSON 块
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            # 找到 JSON 对象或数组
            start_bracket = content.find('[')
            start_brace = content.find('{')
            
            if start_bracket >= 0 and (start_brace < 0 or start_bracket < start_brace):
                # JSON 数组
                end = content.rfind(']') + 1
                if end > start_bracket:
                    content = content[start_bracket:end]
            elif start_brace >= 0:
                # JSON 对象
                end = content.rfind('}') + 1
                if end > start_brace:
                    content = content[start_brace:end]
            
            return json.loads(content)
            
        except (json.JSONDecodeError, IndexError, ValueError) as e:
            # 尝试修复常见错误
            try:
                fixed = re.sub(r',(\s*[}\]])', r'\1', content)
                return json.loads(fixed)
            except Exception:
                raise ValueError(f"JSON 解析失败: {str(e)}")
    
    def _truncate_content(self, content: str, max_chars: int = None) -> str:
        """截断内容到指定长度"""
        if max_chars is None:
            max_chars = self.max_chapter_chars
            
        if len(content) <= max_chars:
            return content
        
        half = max_chars // 2
        return content[:half] + "\n\n... [内容过长已截断] ...\n\n" + content[-half:]
    
    # ========================================================================
    # 单章节场景提取
    # ========================================================================
    
    @traceable(name="extract_scenes_from_chapter", run_type="chain")
    def extract_scenes_from_chapter(self, chapter_index: int, content: str = None) -> Dict[str, Any]:
        """
        从单个章节提取场景
        
        Args:
            chapter_index: 章节索引
            content: 章节内容（可选）
            
        Returns:
            提取结果
        """
        if content is None:
            content = self.read_chapter(chapter_index)
            if not content:
                return {"error": f"无法读取章节 {chapter_index}"}
        
        truncated = self._truncate_content(content)
        style = self.state.style or "写实风格"
        
        prompt = SCENE_EXTRACTION_PROMPT.format(
            chapter_content=truncated,
            style=style
        )
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            # 解析场景列表
            scenes = []
            if isinstance(data, list):
                for item in data:
                    scene = EnvironmentScene(
                        scene_name=item.get("scene_name", "未命名场景"),
                        description=item.get("description", ""),
                        style=item.get("style", style),
                        chapter_index=chapter_index,
                    )
                    scenes.append(scene)
            
            self.state.add_chapter_scenes(chapter_index, scenes)
            
            return {
                "chapter_index": chapter_index,
                "success": True,
                "scene_count": len(scenes),
                "scenes": [s.to_dict() for s in scenes],
            }
            
        except Exception as e:
            self.state.errors.append(f"章节 {chapter_index} 场景提取失败: {str(e)}")
            return {
                "chapter_index": chapter_index,
                "success": False,
                "error": str(e),
            }
    
    # ========================================================================
    # 并发场景提取
    # ========================================================================
    
    def extract_all_scenes_concurrent(
        self, 
        max_concurrency: int = 50,
        max_retries: int = 3
    ) -> Dict[str, Any]:
        """
        并发从所有章节提取场景
        
        Args:
            max_concurrency: 最大并发数
            max_retries: 失败重试次数
            
        Returns:
            处理结果
        """
        chapters = self.read_all_chapters()
        if not chapters:
            return {"error": "没有章节可处理", "success": False}
        
        results = {
            "total_chapters": len(chapters),
            "processed": 0,
            "failed": 0,
            "total_scenes": 0,
            "failed_chapters": [],
        }
        
        def extract_with_retry(chapter_data, retries_left):
            """带重试的单章节场景提取"""
            index, content = chapter_data
            last_error = None
            
            for attempt in range(retries_left + 1):
                try:
                    result = self.extract_scenes_from_chapter(index, content)
                    if result.get("success"):
                        return index, result, attempt > 0
                    last_error = result.get("error", "未知错误")
                    
                    if attempt < retries_left:
                        time.sleep(1)
                        
                except Exception as e:
                    last_error = str(e)
                    if attempt < retries_left:
                        time.sleep(1)
            
            return index, {"error": last_error, "success": False}, False
        
        # 并发执行
        with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
            future_to_chapter = {
                executor.submit(extract_with_retry, (idx, content), max_retries): idx
                for idx, content in chapters
            }
            
            for future in as_completed(future_to_chapter):
                chapter_index = future_to_chapter[future]
                try:
                    index, result, was_retry = future.result()
                    if result.get("success"):
                        results["processed"] += 1
                        results["total_scenes"] += result.get("scene_count", 0)
                    else:
                        results["failed"] += 1
                        results["failed_chapters"].append(index)
                except Exception as e:
                    results["failed"] += 1
                    results["failed_chapters"].append(chapter_index)
        
        results["success"] = results["failed"] == 0
        return results
    
    # ========================================================================
    # 场景合并
    # ========================================================================
    
    @traceable(name="merge_similar_scenes", run_type="chain")
    def merge_similar_scenes(self) -> Dict[str, Any]:
        """
        合并相似场景
        
        Returns:
            合并结果
        """
        all_scenes = self.state.get_all_scenes()
        if not all_scenes:
            return {"error": "没有场景可合并", "success": False}
        
        # 构建场景 JSON
        scenes_data = []
        for scene in all_scenes:
            scenes_data.append({
                "scene_name": scene.scene_name,
                "description": scene.description,
                "style": scene.style,
                "chapter_index": scene.chapter_index,
            })
        
        style = self.state.style or "写实风格"
        
        prompt = SCENE_MERGE_PROMPT.format(
            scenes_json=json.dumps(scenes_data, ensure_ascii=False, indent=2),
            style=style
        )
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            # 解析合并后的场景
            merged_scenes = []
            merged_list = data.get("merged_scenes", [])
            
            for item in merged_list:
                scene = EnvironmentScene(
                    scene_name=item.get("scene_name", "未命名场景"),
                    description=item.get("description", ""),
                    style=item.get("style", style),
                    chapter_index=0,  # 合并后不跟踪单一章节
                )
                merged_scenes.append(scene)
            
            self.state.merged_scenes = merged_scenes
            
            return {
                "success": True,
                "original_count": len(all_scenes),
                "merged_count": len(merged_scenes),
                "merge_log": data.get("merge_log", []),
            }
            
        except Exception as e:
            self.state.errors.append(f"场景合并失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    # 保存结果
    # ========================================================================
    
    def save_results(self) -> Dict[str, Any]:
        """保存结果到文件"""
        # 准备输出数据
        scenes_to_save = self.state.merged_scenes if self.state.merged_scenes else self.state.get_all_scenes()
        
        output_data = {
            "style": self.state.style,
            "scene_count": len(scenes_to_save),
            "scenes": [s.to_dict() for s in scenes_to_save],
            "stats": self.state.get_stats(),
        }
        
        # 使用 OutputManager 统一保存
        artifact = self.output_manager.save_artifact(
            artifact_type=ArtifactType.SCENES,
            data=output_data,
            agent_name="scene_agent",
            metadata={
                "style": self.state.style,
                "scene_count": len(scenes_to_save),
            }
        )
        
        output_file = self.output_manager.root_dir / artifact.filepath
        self.state.output_file = str(output_file)
        
        return {
            "output_file": str(output_file),
            "scene_count": len(scenes_to_save),
            "style": self.state.style,
        }
