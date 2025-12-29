"""
🔍 人物提取器 (LLM 驱动版)

核心提取逻辑：
- 使用 LLM 从章节内容中识别角色
- 智能合并同一角色的不同称呼
- 精炼整合多章节的描述片段
- 过滤一次性角色
"""

import re
import json
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime

from langsmith import traceable
from langchain_core.messages import HumanMessage, SystemMessage

from core.state import OutputManager, ArtifactType
from core.domain import (
    Character,
    Relationship,
    CharacterType,
    RelationType,
    CharacterState,
    ChapterCharacter,
    SnippetType,
    VisualProfile,
)
from .prompts import (
    CHAPTER_EXTRACT_PROMPT,
    CHARACTER_MERGE_PROMPT,
    CHARACTER_REFINE_PROMPT,
    FINAL_DEDUP_PROMPT,
    CLASSIFY_PROMPT,
    RELATIONSHIP_ANALYSIS_PROMPT,
)


class CharacterExtractor:
    """人物信息提取器 (LLM 驱动)"""
    
    def __init__(
        self, 
        output_manager: OutputManager, 
        llm: Any = None,
        progress_callback: Any = None
    ):
        """
        初始化提取器
        
        Args:
            output_manager: 统一输出管理器（必需）
            llm: LLM 实例（可选，后续可通过 set_llm 设置）
            progress_callback: 进度回调函数，签名为 callback({"progress": int, "message": str, "step": str})
        """
        self.output_manager = output_manager
        self.llm = llm
        self.progress_callback = progress_callback
        self.state = CharacterState()
        
        # Token 限制配置
        self.max_chapter_tokens = 6000  # 章节内容最大 token
        self.max_snippets_tokens = 3000  # 片段合并最大 token
    
    def _report_progress(
        self, 
        progress: int, 
        message: str, 
        step: str = "",
        detail: Dict[str, Any] = None
    ):
        """
        报告进度
        
        Args:
            progress: 进度百分比 (0-100)
            message: 进度消息
            step: 当前步骤标识
            detail: 详细信息字典，包含 current_chapter, total_chapters 等
        """
        if self.progress_callback:
            data = {
                "type": "progress",
                "phase": "analysis",
                "step": step or "characters",
                "agent_id": "characters",  # 标识当前 agent
                "message": message,
                "progress": progress
            }
            if detail:
                data["detail"] = detail
            self.progress_callback(data)
    
    def set_llm(self, llm: Any):
        """设置 LLM 实例"""
        self.llm = llm
    
    def _ensure_llm(self):
        """确保 LLM 已设置"""
        if self.llm is None:
            raise ValueError("LLM 未设置，请先调用 set_llm() 或在初始化时传入")
    
    # ========================================================================
    # 章节加载
    # ========================================================================
    
    def load_chapters_from_project(self) -> Dict[str, Any]:
        """
        从当前项目加载章节目录
        
        Returns:
            加载结果信息
        """
        chapters_dir = self.output_manager.root_dir / "phase1_analysis" / "chapters"
        
        if not chapters_dir.exists():
            raise ValueError(f"章节目录不存在: {chapters_dir}，请先使用 ChapterSplitterAgent 分割章节")
        
        return self.load_chapters_dir(str(chapters_dir))
    
    def load_chapters_dir(self, chapters_dir: str) -> Dict[str, Any]:
        """
        加载章节目录
        
        Args:
            chapters_dir: 章节目录路径
            
        Returns:
            加载结果信息
        """
        path = Path(chapters_dir)
        if not path.exists():
            raise ValueError(f"目录不存在: {chapters_dir}")
        
        # 支持 .txt 和 .md 两种格式
        chapter_files = sorted(path.glob("chapter_*.txt"))
        if not chapter_files:
            chapter_files = sorted(path.glob("chapter_*.md"))
        if not chapter_files:
            raise ValueError(f"未找到章节文件: {chapters_dir}")
        
        # 检查 metadata.json 或 index.json
        metadata_file = path / "metadata.json"
        index_file = path / "index.json"
        metadata = None
        
        if metadata_file.exists():
            with open(metadata_file, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
        elif index_file.exists():
            with open(index_file, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
        
        self.state.chapters_dir = str(path)
        self.state.chapter_count = len(chapter_files)
        
        return {
            "chapters_dir": str(path),
            "chapter_count": len(chapter_files),
            "has_metadata": metadata is not None,
            "metadata_chapters": len(metadata.get("chapters", [])) if metadata else 0,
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
    
    @traceable(name="CharacterExtractor._call_llm", run_type="llm")
    def _call_llm(self, prompt: str, system_prompt: str = None) -> str:
        """调用 LLM 并返回响应文本"""
        self._ensure_llm()

        try:
            from langchain_core.messages import HumanMessage, SystemMessage  # type: ignore
        except Exception as e:
            raise ImportError(
                "缺少依赖：langchain-core。请安装后再使用 LLM 能力（例如：pip install langchain-core）。"
            ) from e
        
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        
        response = self.llm.invoke(messages)
        return response.content
    
    def _parse_json_response(self, response) -> Any:
        """解析 LLM 返回的 JSON（健壮版本）"""
        # 处理 None 或空响应
        if response is None:
            return []
        
        # 如果已经是列表或字典，直接返回
        if isinstance(response, (list, dict)):
            return response
        
        # 确保是字符串
        if not isinstance(response, str):
            try:
                response = str(response)
            except Exception:
                return []
        
        content = response.strip()
        if not content:
            return []
        
        # 提取 JSON 块
        try:
            if "```json" in content:
                parts = content.split("```json")
                if len(parts) > 1:
                    content = parts[1].split("```")[0].strip()
            elif "```" in content:
                parts = content.split("```")
                if len(parts) > 1:
                    content = parts[1].split("```")[0].strip()
            
            # 尝试找到 JSON 数组或对象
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
            
            result = json.loads(content)
            return result if result is not None else []
            
        except (json.JSONDecodeError, IndexError, ValueError) as e:
            # 尝试修复常见的 JSON 错误
            try:
                # 尝试去除尾部逗号
                import re
                fixed = re.sub(r',(\s*[}\]])', r'\1', content)
                result = json.loads(fixed)
                return result if result is not None else []
            except Exception:
                raise ValueError(f"JSON 解析失败: {str(e)}, 内容: {content[:200]}...")
    
    def _truncate_content(self, content: str, max_chars: int = 8000) -> str:
        """截断内容到指定长度"""
        if len(content) <= max_chars:
            return content
        
        # 保留开头和结尾
        half = max_chars // 2
        return content[:half] + "\n\n... [内容过长已截断] ...\n\n" + content[-half:]
    
    # ========================================================================
    # Phase 2: LLM 章节角色提取
    # ========================================================================
    
    @traceable(name="extract_chapter", run_type="chain")
    def extract_chapter_characters(self, chapter_index: int, content: str = None) -> Dict[str, Any]:
        """
        使用 LLM 从单个章节提取角色
        
        Args:
            chapter_index: 章节索引
            content: 章节内容（可选，不提供则自动读取）
            
        Returns:
            提取结果
        """
        if content is None:
            content = self.read_chapter(chapter_index)
            if not content:
                return {"error": f"无法读取章节 {chapter_index}"}
        
        # 截断过长内容
        truncated_content = self._truncate_content(content)
        
        # 构建 prompt
        prompt = CHAPTER_EXTRACT_PROMPT.format(chapter_content=truncated_content)
        
        try:
            response = self._call_llm(prompt)
            characters_data = self._parse_json_response(response)
            
            if not isinstance(characters_data, list):
                characters_data = [characters_data]
            
            # 转换为 ChapterCharacter 对象
            chapter_characters = []
            for char_data in characters_data:
                if char_data.get("name"):
                    chapter_characters.append(ChapterCharacter.from_dict(char_data))
            
            # 合并到全局角色库
            merge_results = self._merge_chapter_characters(chapter_index, chapter_characters)
            
            self.state.processed_chapters += 1
            
            return {
                "chapter_index": chapter_index,
                "characters_found": len(chapter_characters),
                "new_characters": merge_results["new"],
                "merged_characters": merge_results["merged"],
                "characters": [c.to_dict() for c in chapter_characters]
            }
            
        except Exception as e:
            self.state.errors.append(f"章节 {chapter_index} 提取失败: {str(e)}")
            return {"error": str(e), "chapter_index": chapter_index}
    
    def _merge_chapter_characters(
        self, 
        chapter_index: int, 
        chapter_characters: List[ChapterCharacter]
    ) -> Dict[str, int]:
        """
        将章节角色合并到全局角色库
        
        Returns:
            {"new": 新增数量, "merged": 合并数量}
        """
        new_count = 0
        merged_count = 0
        
        for ch_char in chapter_characters:
            # 尝试匹配现有角色
            existing = self.state.get_character_by_name(ch_char.name)
            
            # 检查别名是否匹配
            if not existing:
                for alias in ch_char.aliases:
                    existing = self.state.get_character_by_name(alias)
                    if existing:
                        break
            
            if existing:
                # 合并到现有角色
                self._merge_to_existing_character(existing, ch_char, chapter_index)
                merged_count += 1
            else:
                # 检查是否可能是同一人（需要 LLM 判断）
                similar = self.state.find_similar_characters(ch_char.name)
                merged = False
                
                for sim_char in similar:
                    if self._should_merge_characters(ch_char, sim_char):
                        self._merge_to_existing_character(sim_char, ch_char, chapter_index)
                        # 添加别名
                        sim_char.add_alias(ch_char.name)
                        self.state.add_merge_log(
                            ch_char.name, sim_char.name, 
                            "LLM判断为同一人", chapter_index
                        )
                        merged = True
                        merged_count += 1
                        break
                
                if not merged:
                    # 创建新角色
                    new_char = self._create_character_from_chapter(ch_char, chapter_index)
                    self.state.add_character(new_char)
                    new_count += 1
        
        return {"new": new_count, "merged": merged_count}
    
    def _merge_to_existing_character(
        self, 
        existing: Character, 
        ch_char: ChapterCharacter, 
        chapter_index: int
    ):
        """将章节角色信息合并到现有角色"""
        # 记录出场
        existing.add_appearance(chapter_index)
        
        # 添加别名
        for alias in ch_char.aliases:
            existing.add_alias(alias)
        
        # 添加描述片段
        if ch_char.appearance:
            existing.add_snippet(chapter_index, SnippetType.APPEARANCE, ch_char.appearance)
        
        if ch_char.personality:
            for p in ch_char.personality:
                existing.add_snippet(chapter_index, SnippetType.PERSONALITY, p)
        
        if ch_char.actions:
            existing.add_snippet(chapter_index, SnippetType.ACTION, ch_char.actions)
        
        # 添加对白
        for dlg in ch_char.dialogues:
            existing.add_dialogue(dlg, chapter_index)
            existing.add_snippet(chapter_index, SnippetType.DIALOGUE, dlg)
        
        # 更新基本信息（如果之前为空）
        if not existing.gender and ch_char.gender:
            existing.gender = ch_char.gender
        if not existing.species and ch_char.species:
            existing.species = ch_char.species
    
    def _create_character_from_chapter(
        self, 
        ch_char: ChapterCharacter, 
        chapter_index: int
    ) -> Character:
        """从章节角色创建新角色"""
        char_id = self._generate_id(ch_char.name)
        
        char = Character(
            id=char_id,
            name=ch_char.name,
            aliases=ch_char.aliases.copy(),
            gender=ch_char.gender,
            species=ch_char.species,
        )
        
        # 记录出场
        char.add_appearance(chapter_index)
        
        # 添加描述片段
        if ch_char.appearance:
            char.add_snippet(chapter_index, SnippetType.APPEARANCE, ch_char.appearance)
        
        if ch_char.personality:
            for p in ch_char.personality:
                char.add_snippet(chapter_index, SnippetType.PERSONALITY, p)
        
        if ch_char.actions:
            char.add_snippet(chapter_index, SnippetType.ACTION, ch_char.actions)
        
        # 添加对白
        for dlg in ch_char.dialogues:
            char.add_dialogue(dlg, chapter_index)
            char.add_snippet(chapter_index, SnippetType.DIALOGUE, dlg)
        
        return char
    
    def _generate_id(self, name: str) -> str:
        """生成角色ID"""
        id_str = name.lower().replace(' ', '_')
        id_str = re.sub(r'[^\w\u4e00-\u9fff]', '', id_str)
        return id_str if id_str else f"char_{hash(name) % 10000}"
    
    def _should_merge_characters(
        self, 
        ch_char: ChapterCharacter, 
        existing: Character
    ) -> bool:
        """
        使用 LLM 判断是否应该合并两个角色
        
        简单规则先过滤，复杂情况才调用 LLM
        """
        # 快速规则判断
        # 规则1: 姓氏相同 + 老X/小X 模式
        if len(ch_char.name) >= 2 and len(existing.name) >= 2:
            if ch_char.name[0] == existing.name[0]:
                # "老X" 或 "小X" 模式
                if ch_char.name.startswith("老") or ch_char.name.startswith("小"):
                    if len(ch_char.name) == 2 and ch_char.name[1] == existing.name[0]:
                        return True
                if existing.name.startswith("老") or existing.name.startswith("小"):
                    if len(existing.name) == 2 and existing.name[1] == ch_char.name[0]:
                        return True
        
        # 规则2: 性别/种族不一致，肯定不是同一人
        if ch_char.gender and existing.gender:
            if ch_char.gender != existing.gender:
                return False
        if ch_char.species and existing.species:
            if ch_char.species != existing.species:
                return False
        
        # 复杂情况调用 LLM（可选，为了节省 token 可以跳过）
        # 这里简化处理，只用规则判断
        return False
    
    @traceable(name="check_same_character", run_type="chain")
    def check_same_character_llm(
        self, 
        char_a: Character, 
        char_b: Character
    ) -> Dict[str, Any]:
        """
        使用 LLM 判断两个角色是否是同一人
        
        Returns:
            {
                "same_person": bool,
                "confidence": float,
                "reason": str,
                "merged_name": str,
                "merged_aliases": list
            }
        """
        prompt = CHARACTER_MERGE_PROMPT.format(
            name_a=char_a.name,
            aliases_a=", ".join(char_a.aliases) or "无",
            gender_a=char_a.gender or "未知",
            species_a=char_a.species or "未知",
            chapters_a=str(char_a.appearance_chapters),
            description_a=char_a.appearance or "无描述",
            name_b=char_b.name,
            aliases_b=", ".join(char_b.aliases) or "无",
            gender_b=char_b.gender or "未知",
            species_b=char_b.species or "未知",
            chapters_b=str(char_b.appearance_chapters),
            description_b=char_b.appearance or "无描述",
        )
        
        try:
            response = self._call_llm(prompt)
            result = self._parse_json_response(response)
            return result
        except Exception as e:
            return {
                "same_person": False,
                "confidence": 0,
                "reason": f"LLM调用失败: {str(e)}",
                "merged_name": None,
                "merged_aliases": []
            }
    
    # ========================================================================
    # Phase 3: 过滤一次性角色
    # ========================================================================
    
    def filter_one_time_characters(
        self, 
        min_appearances: int = 2, 
        min_dialogues: int = 3
    ) -> Dict[str, Any]:
        """
        过滤一次性角色
        
        Args:
            min_appearances: 最小出场章节数
            min_dialogues: 最小对白数量
            
        Returns:
            过滤结果
        """
        before_count = len(self.state.characters)
        filtered_count = self.state.filter_one_time_characters(min_appearances, min_dialogues)
        after_count = len(self.state.characters)
        
        return {
            "before_count": before_count,
            "filtered_count": filtered_count,
            "after_count": after_count,
            "filtered_characters": [
                fc.to_dict() for fc in self.state.filtered_characters[-filtered_count:]
            ] if filtered_count > 0 else []
        }
    
    # ========================================================================
    # Phase 4: LLM 精炼角色描述
    # ========================================================================
    
    @traceable(name="refine_character", run_type="chain")
    def refine_character(self, character: Character) -> Dict[str, Any]:
        """
        使用 LLM 精炼单个角色的描述
        
        Args:
            character: 要精炼的角色
            
        Returns:
            精炼结果
        """
        if character.is_refined:
            return {"status": "already_refined", "name": character.name}
        
        # 收集所有片段
        snippets_text = character.get_all_snippets_text()
        
        if not snippets_text:
            # 没有片段，标记为已精炼但信息不足
            character.is_refined = True
            return {"status": "no_snippets", "name": character.name}
        
        # 截断过长片段
        if len(snippets_text) > self.max_snippets_tokens * 2:
            snippets_text = self._truncate_content(snippets_text, self.max_snippets_tokens * 2)
        
        prompt = CHARACTER_REFINE_PROMPT.format(
            name=character.name,
            aliases=", ".join(character.aliases) or "无",
            snippets=snippets_text
        )
        
        try:
            response = self._call_llm(prompt)
            refined_data = self._parse_json_response(response)
            
            # 更新角色信息
            if refined_data.get("appearance"):
                character.appearance = refined_data["appearance"]
            if refined_data.get("personality"):
                character.personality = refined_data["personality"]
            if refined_data.get("background"):
                character.background = refined_data["background"]
            if refined_data.get("abilities"):
                character.abilities = refined_data["abilities"]
            if refined_data.get("gender") and refined_data["gender"] != "未明确":
                character.gender = refined_data["gender"]
            if refined_data.get("species") and refined_data["species"] != "未明确":
                character.species = refined_data["species"]
            
            # 添加新别名
            if refined_data.get("aliases"):
                for alias in refined_data["aliases"]:
                    character.add_alias(alias)
            
            # 处理视觉档案
            if refined_data.get("visual_profile"):
                vp_data = refined_data["visual_profile"]
                character.visual_profile = VisualProfile.from_dict(vp_data)
                
                # 如果视觉档案非空，自动生成绘画提示词
                if not character.visual_profile.is_empty():
                    character.visual_profile.generate_portrait_prompt(
                        character.name, 
                        character.gender
                    )
                    character.visual_profile.generate_portrait_prompt_en(
                        character.name, 
                        character.gender
                    )
            
            character.is_refined = True
            
            return {
                "status": "refined",
                "name": character.name,
                "refined_data": refined_data
            }
            
        except Exception as e:
            self.state.errors.append(f"精炼角色 {character.name} 失败: {str(e)}")
            return {
                "status": "error",
                "name": character.name,
                "error": str(e)
            }
    
    @traceable(name="refine_all_characters", run_type="chain")
    def refine_all_characters(self, max_concurrency: int = 50) -> Dict[str, Any]:
        """
        并发精炼所有未精炼的角色
        
        Args:
            max_concurrency: 最大并发数（默认 50）
        
        Returns:
            精炼结果摘要
        """
        from concurrent.futures import ThreadPoolExecutor, as_completed
        import threading
        
        unrefined = self.state.get_unrefined_characters()
        total_count = len(unrefined)
        results = {
            "total": total_count,
            "refined": 0,
            "errors": 0,
            "skipped": 0,
            "mode": "concurrent",
            "max_concurrency": max_concurrency
        }
        
        if not unrefined:
            return results
        
        # 使用锁保护结果统计和进度计数
        lock = threading.Lock()
        processed_count = [0]  # 使用列表以便在闭包中修改
        refined_names = []  # 记录已精炼的角色名
        
        def refine_single(char: "Character") -> Dict[str, Any]:
            """精炼单个角色（线程安全）"""
            return self.refine_character(char)
        
        # 并发执行精炼
        with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
            future_to_char = {
                executor.submit(refine_single, char): char
                for char in unrefined
            }
            
            for future in as_completed(future_to_char):
                char = future_to_char[future]
                try:
                    result = future.result()
                    with lock:
                        processed_count[0] += 1
                        current_count = processed_count[0]
                        
                        if result["status"] == "refined":
                            results["refined"] += 1
                            refined_names.append(char.name)
                            status_icon = "✅"
                            status_text = "成功"
                        elif result["status"] == "error":
                            results["errors"] += 1
                            status_icon = "❌"
                            status_text = "失败"
                        else:
                            results["skipped"] += 1
                            status_icon = "⏭️"
                            status_text = "跳过"
                        
                        # 更新进度：精炼阶段占 60% - 80%，共 20% 进度空间
                        progress = 60 + int((current_count / total_count) * 20)
                        self._report_progress(
                            progress,
                            f"✨ 精炼角色 [{char.name}] {status_icon} ({current_count}/{total_count})",
                            "refine",
                            {
                                "current_character": char.name,
                                "processed_count": current_count,
                                "total_count": total_count,
                                "refined_count": results["refined"],
                                "errors_count": results["errors"],
                                "current_step": "refine_character"
                            }
                        )
                except Exception as e:
                    with lock:
                        processed_count[0] += 1
                        results["errors"] += 1
                        self.state.errors.append(f"精炼角色 {char.name} 异常: {str(e)}")
                        
                        progress = 60 + int((processed_count[0] / total_count) * 20)
                        self._report_progress(
                            progress,
                            f"❌ 精炼角色 [{char.name}] 异常 ({processed_count[0]}/{total_count})",
                            "refine",
                            {
                                "current_character": char.name,
                                "error": str(e)[:50],
                                "current_step": "refine_error"
                            }
                        )
        
        return results
    
    # ========================================================================
    # Phase 5: 最终去重检查
    # ========================================================================
    
    @traceable(name="final_dedup_check", run_type="chain")
    def final_dedup_check(self) -> Dict[str, Any]:
        """
        使用 LLM 进行最终去重检查
        
        Returns:
            去重结果
        """
        # 构建角色列表
        char_list = []
        for char in self.state.characters.values():
            char_list.append({
                "name": char.name,
                "aliases": char.aliases,
                "gender": char.gender,
                "species": char.species,
                "appearances": char.appearance_count,
                "brief": (char.appearance[:50] + "...") if char.appearance and len(char.appearance) > 50 else char.appearance
            })
        
        if len(char_list) < 2:
            return {"duplicates_found": 0, "merged": []}
        
        prompt = FINAL_DEDUP_PROMPT.format(
            character_list=json.dumps(char_list, ensure_ascii=False, indent=2)
        )
        
        try:
            response = self._call_llm(prompt)
            result = self._parse_json_response(response)
            
            merged_pairs = []
            
            if result.get("duplicates"):
                for dup in result["duplicates"]:
                    names = dup.get("names", [])
                    keep_name = dup.get("keep")
                    
                    if len(names) >= 2 and keep_name:
                        # 执行合并
                        keep_char = self.state.get_character_by_name(keep_name)
                        if keep_char:
                            for name in names:
                                if name != keep_name:
                                    other_char = self.state.get_character_by_name(name)
                                    if other_char and other_char.id != keep_char.id:
                                        self._merge_characters(keep_char, other_char)
                                        self.state.add_merge_log(
                                            name, keep_name,
                                            dup.get("reason", "最终去重检查")
                                        )
                                        merged_pairs.append({
                                            "from": name,
                                            "to": keep_name,
                                            "reason": dup.get("reason")
                                        })
            
            return {
                "duplicates_found": len(merged_pairs),
                "merged": merged_pairs
            }
            
        except Exception as e:
            self.state.errors.append(f"去重检查失败: {str(e)}")
            return {"error": str(e), "duplicates_found": 0, "merged": []}
    
    def _merge_characters(self, keep: Character, remove: Character):
        """合并两个角色（将 remove 合并到 keep）"""
        # 合并别名
        keep.add_alias(remove.name)
        for alias in remove.aliases:
            keep.add_alias(alias)
        
        # 合并出场
        for ch in remove.appearance_chapters:
            keep.add_appearance(ch)
        
        # 合并片段
        for snippet in remove.raw_snippets:
            keep.raw_snippets.append(snippet)
        
        # 合并对白
        keep.dialogue_count += remove.dialogue_count
        keep.key_dialogues.extend(remove.key_dialogues)
        
        # 补充信息
        if not keep.gender and remove.gender:
            keep.gender = remove.gender
        if not keep.species and remove.species:
            keep.species = remove.species
        if not keep.appearance and remove.appearance:
            keep.appearance = remove.appearance
        
        # 标记需要重新精炼
        keep.is_refined = False
        
        # 从状态中删除
        if remove.id in self.state.characters:
            del self.state.characters[remove.id]
    
    # ========================================================================
    # Phase 6: 角色分类
    # ========================================================================
    
    @traceable(name="classify_characters", run_type="chain")
    def classify_characters(self) -> Dict[str, Any]:
        """
        使用 LLM 对角色进行分类
        
        Returns:
            分类结果
        """
        # 构建角色列表
        char_list = []
        for char in sorted(
            self.state.characters.values(),
            key=lambda c: c.appearance_count,
            reverse=True
        ):
            char_list.append({
                "name": char.name,
                "appearances": char.appearance_count,
                "dialogues": char.dialogue_count,
                "gender": char.gender,
                "species": char.species,
                "background": char.background[:100] if char.background else None
            })
        
        prompt = CLASSIFY_PROMPT.format(
            character_list=json.dumps(char_list, ensure_ascii=False, indent=2)
        )
        
        try:
            response = self._call_llm(prompt)
            classifications = self._parse_json_response(response)
            
            classified_count = 0
            for item in classifications:
                name = item.get("name")
                char_type = item.get("type")
                
                if name and char_type:
                    char = self.state.get_character_by_name(name)
                    if char:
                        try:
                            char.character_type = CharacterType(char_type)
                            classified_count += 1
                        except ValueError:
                            pass
            
            return {
                "classified_count": classified_count,
                "classifications": classifications
            }
            
        except Exception as e:
            self.state.errors.append(f"分类失败: {str(e)}")
            return {"error": str(e), "classified_count": 0}
    
    # ========================================================================
    # 关系分析
    # ========================================================================
    
    @traceable(name="analyze_relationships", run_type="chain")
    def analyze_relationships(self) -> Dict[str, Any]:
        """
        分析角色关系
        
        Returns:
            关系分析结果
        """
        # 构建角色列表
        chars_info = []
        for char in list(self.state.characters.values())[:20]:  # 限制数量
            chars_info.append({
                "name": char.name,
                "type": char.character_type.value,
                "background": char.background
            })
        
        # 收集对白内容
        dialogues_content = []
        for char in self.state.characters.values():
            for dlg in char.key_dialogues[:3]:
                dialogues_content.append(f"{char.name}: {dlg['text']}")
        
        content = "\n".join(dialogues_content[:50])  # 限制内容
        
        prompt = RELATIONSHIP_ANALYSIS_PROMPT.format(
            characters_list=json.dumps(chars_info, ensure_ascii=False, indent=2),
            content=content
        )
        
        try:
            response = self._call_llm(prompt)
            relationships = self._parse_json_response(response)
            
            added_count = 0
            for rel_data in relationships:
                from_name = rel_data.get("from")
                to_name = rel_data.get("to")
                rel_type = rel_data.get("type")
                
                if from_name and to_name and rel_type:
                    from_char = self.state.get_character_by_name(from_name)
                    to_char = self.state.get_character_by_name(to_name)
                    
                    if from_char and to_char:
                        try:
                            self.state.add_relationship(Relationship(
                                from_character=from_char.id,
                                to_character=to_char.id,
                                relation_type=RelationType(rel_type),
                                description=rel_data.get("description"),
                                is_mutual=rel_data.get("is_mutual", False)
                            ))
                            added_count += 1
                        except ValueError:
                            pass
            
            return {
                "relationships_found": added_count,
                "relationships": [r.to_dict() for r in self.state.relationships]
            }
            
        except Exception as e:
            self.state.errors.append(f"关系分析失败: {str(e)}")
            return {"error": str(e), "relationships_found": 0}
    
    # ========================================================================
    # 完整提取流程
    # ========================================================================
    
    def extract_all(self) -> Dict[str, Any]:
        """
        执行完整的提取流程
        
        1. 逐章节 LLM 提取
        2. 过滤一次性角色
        3. 精炼角色描述
        4. 最终去重
        5. 分类
        
        Returns:
            提取结果摘要
        """
        # Phase 1: 加载章节
        self._report_progress(
            28, 
            "📂 正在加载章节文件...", 
            "load",
            {"current_step": "load"}
        )
        
        chapters = self.read_all_chapters()
        if not chapters:
            return {"error": "没有章节可处理"}
        
        total_chapters = len(chapters)
        results = {
            "phase1_load": {"chapter_count": total_chapters},
            "phase2_extract": {"processed": 0, "total_characters": 0},
            "phase3_filter": {},
            "phase4_refine": {},
            "phase5_dedup": {},
            "phase6_classify": {},
        }
        
        self._report_progress(
            30, 
            f"📖 开始提取角色，共 {total_chapters} 章节", 
            "extract",
            {"total_chapters": total_chapters, "current_step": "extract"}
        )
        
        # Phase 2: 逐章节提取 (30% - 55%)
        characters_found_total = 0
        for i, (index, content) in enumerate(chapters):
            # 计算进度: 30% + (当前进度 / 总章节) * 25%
            progress = 30 + int((i / total_chapters) * 25)
            
            # LLM 调用前的日志
            self._report_progress(
                progress, 
                f"⏳ [LLM] 正在分析第 {index} 章 ({i+1}/{total_chapters})...",
                "extract",
                {
                    "current_chapter": index,
                    "total_chapters": total_chapters,
                    "chapter_index": i + 1,
                    "characters_found": characters_found_total,
                    "current_step": "llm_extract"
                }
            )
            
            result = self.extract_chapter_characters(index, content)
            
            if "error" not in result:
                results["phase2_extract"]["processed"] += 1
                new_chars = result.get("new_characters", 0)
                merged_chars = result.get("merged_characters", 0)
                chapter_chars = result.get("characters_found", 0)
                characters_found_total = len(self.state.characters)
                
                # LLM 调用后的日志
                self._report_progress(
                    progress + 1, 
                    f"✅ 第 {index} 章完成，发现 {chapter_chars} 个角色 (新增 {new_chars}, 合并 {merged_chars})",
                    "extract",
                    {
                        "current_chapter": index,
                        "total_chapters": total_chapters,
                        "chapter_index": i + 1,
                        "characters_found": characters_found_total,
                        "new_characters": new_chars,
                        "merged_characters": merged_chars,
                        "current_step": "chapter_done"
                    }
                )
            else:
                self._report_progress(
                    progress, 
                    f"⚠️ 第 {index} 章处理出错: {result.get('error', '未知错误')[:50]}",
                    "extract",
                    {"current_chapter": index, "error": True}
                )
        
        results["phase2_extract"]["total_characters"] = len(self.state.characters)
        self._report_progress(
            55, 
            f"📊 章节提取完成，共发现 {len(self.state.characters)} 个角色",
            "extract",
            {"characters_found": len(self.state.characters), "current_step": "extract_done"}
        )
        
        # Phase 3: 过滤一次性角色 (55% - 60%)
        before_filter = len(self.state.characters)
        self._report_progress(
            56, 
            f"🔄 正在过滤一次性角色 (当前 {before_filter} 个)...", 
            "filter",
            {"before_count": before_filter, "current_step": "filter"}
        )
        results["phase3_filter"] = self.filter_one_time_characters()
        after_filter = len(self.state.characters)
        filtered_count = before_filter - after_filter
        self._report_progress(
            60, 
            f"✅ 过滤完成: 从 {before_filter} 个中筛选出 {after_filter} 个重要角色",
            "filter",
            {
                "before_count": before_filter,
                "after_count": after_filter,
                "filtered_count": filtered_count,
                "current_step": "filter_done"
            }
        )
        
        # Phase 4: 精炼描述 (60% - 80%)
        unrefined_count = len(self.state.get_unrefined_characters())
        self._report_progress(
            61, 
            f"✨ 正在精炼 {unrefined_count} 个角色的描述...", 
            "refine",
            {"total_to_refine": unrefined_count, "current_step": "refine"}
        )
        results["phase4_refine"] = self.refine_all_characters()
        refined_count = results["phase4_refine"].get("refined", 0)
        self._report_progress(
            80, 
            f"✅ 精炼完成，成功精炼 {refined_count} 个角色",
            "refine",
            {"refined_count": refined_count, "current_step": "refine_done"}
        )
        
        # Phase 5: 最终去重 (80% - 88%)
        self._report_progress(
            81, 
            f"🔗 正在进行最终去重检查 ({len(self.state.characters)} 个角色)...", 
            "dedup",
            {"characters_count": len(self.state.characters), "current_step": "dedup"}
        )
        results["phase5_dedup"] = self.final_dedup_check()
        dedup_count = results["phase5_dedup"].get("duplicates_found", 0)
        self._report_progress(
            88, 
            f"✅ 去重完成，合并了 {dedup_count} 对重复角色",
            "dedup",
            {"duplicates_found": dedup_count, "current_step": "dedup_done"}
        )
        
        # Phase 6: 分类 (88% - 95%)
        self._report_progress(
            89, 
            f"🏷️ 正在分类 {len(self.state.characters)} 个角色...", 
            "classify",
            {"characters_count": len(self.state.characters), "current_step": "classify"}
        )
        results["phase6_classify"] = self.classify_characters()
        classified_count = results["phase6_classify"].get("classified_count", 0)
        
        # 统计分类结果
        main_count = sum(1 for c in self.state.characters.values() 
                        if c.character_type in [CharacterType.PROTAGONIST, CharacterType.DEUTERAGONIST])
        supporting_count = sum(1 for c in self.state.characters.values() 
                              if c.character_type == CharacterType.SUPPORTING)
        minor_count = len(self.state.characters) - main_count - supporting_count
        
        self._report_progress(
            95, 
            f"✅ 分类完成: 主角 {main_count}, 配角 {supporting_count}, 龙套 {minor_count}",
            "classify",
            {
                "classified_count": classified_count,
                "main_characters": main_count,
                "supporting_characters": supporting_count,
                "minor_characters": minor_count,
                "current_step": "classify_done"
            }
        )
        
        return results
    
    # ========================================================================
    # 结果保存
    # ========================================================================
    
    def save_results(self) -> Dict[str, Any]:
        """
        保存提取结果
        
        Returns:
            保存结果信息
        """
        output_data = {
            "created_at": datetime.now().isoformat(),
            "source": self.state.chapters_dir,
            "summary": self.state.get_summary(),
            "main_characters": [
                char.to_dict() for char in self.state.characters.values()
                if char.character_type in [CharacterType.PROTAGONIST, CharacterType.DEUTERAGONIST]
            ],
            "supporting_characters": [
                char.to_dict() for char in self.state.characters.values()
                if char.character_type == CharacterType.SUPPORTING
            ],
            "minor_characters": [
                char.to_dict() for char in self.state.characters.values()
                if char.character_type in [CharacterType.MINOR, CharacterType.ANTAGONIST]
            ],
            "relationships": [rel.to_dict() for rel in self.state.relationships],
            "merge_logs": [log.to_dict() for log in self.state.merge_logs],
            "filtered_characters": [fc.to_dict() for fc in self.state.filtered_characters],
        }
        
        artifact = self.output_manager.save_artifact(
            artifact_type=ArtifactType.CHARACTERS,
            data=output_data,
            agent_name="character_agent",
            metadata={
                "source": self.state.chapters_dir,
                "character_count": len(self.state.characters),
                "relationship_count": len(self.state.relationships),
                "filtered_count": len(self.state.filtered_characters),
            }
        )
        
        save_path = self.output_manager.root_dir / artifact.filepath
        self.state.output_file = str(save_path)
        
        return {
            "output_file": str(save_path),
            "character_count": len(self.state.characters),
            "relationship_count": len(self.state.relationships),
            "artifact_id": artifact.id,
            "artifact_version": artifact.version,
        }
    
    # ========================================================================
    # CRUD 管理方法
    # ========================================================================
    
    def create_character(
        self,
        name: str,
        gender: str = None,
        species: str = None,
        appearance: str = None,
        personality: List[str] = None,
        background: str = None,
        character_type: str = "minor",
        aliases: List[str] = None,
        affiliation: str = None,
        title: str = None,
    ) -> Dict[str, Any]:
        """
        手动创建新角色
        
        Args:
            name: 角色名称（必需）
            gender: 性别
            species: 种族
            appearance: 外貌描述
            personality: 性格特点列表
            background: 背景故事
            character_type: 角色类型 (protagonist/deuteragonist/antagonist/supporting/minor)
            aliases: 别名列表
            affiliation: 所属势力
            title: 头衔/职位
            
        Returns:
            创建结果
        """
        import uuid
        
        # 检查角色是否已存在
        existing = self.state.get_character_by_name(name)
        if existing:
            return {
                "success": False,
                "error": f"角色 '{name}' 已存在 (ID: {existing.id})",
                "existing_character": existing.to_summary_dict()
            }
        
        # 检查别名是否与已有角色冲突
        if aliases:
            for alias in aliases:
                existing_by_alias = self.state.get_character_by_name(alias)
                if existing_by_alias:
                    return {
                        "success": False,
                        "error": f"别名 '{alias}' 已被角色 '{existing_by_alias.name}' 使用"
                    }
        
        # 解析角色类型
        try:
            char_type = CharacterType(character_type)
        except ValueError:
            char_type = CharacterType.MINOR
        
        # 创建角色
        char_id = f"char_{uuid.uuid4().hex[:8]}"
        character = Character(
            id=char_id,
            name=name,
            aliases=aliases or [],
            character_type=char_type,
            gender=gender,
            species=species,
            affiliation=affiliation,
            title=title,
            appearance=appearance,
            personality=personality or [],
            background=background,
            is_refined=True,  # 手动创建视为已精炼
        )
        
        # 添加到状态
        self.state.add_character(character)
        
        return {
            "success": True,
            "message": f"成功创建角色 '{name}'",
            "character_id": char_id,
            "character": character.to_dict()
        }
    
    def delete_character(self, name_or_id: str) -> Dict[str, Any]:
        """
        删除指定角色
        
        Args:
            name_or_id: 角色名称或ID
            
        Returns:
            删除结果
        """
        # 查找角色
        char = self.state.characters.get(name_or_id)
        if not char:
            char = self.state.get_character_by_name(name_or_id)
        
        if not char:
            return {
                "success": False,
                "error": f"未找到角色: {name_or_id}"
            }
        
        # 保存删除的角色信息（用于记录）
        deleted_info = char.to_summary_dict()
        char_id = char.id
        char_name = char.name
        
        # 从角色列表中删除
        del self.state.characters[char_id]
        
        # 删除相关关系
        removed_relationships = []
        relationships_to_keep = []
        for rel in self.state.relationships:
            if rel.from_character == char_id or rel.to_character == char_id:
                removed_relationships.append(rel.to_dict())
            else:
                relationships_to_keep.append(rel)
        self.state.relationships = relationships_to_keep
        
        return {
            "success": True,
            "message": f"成功删除角色 '{char_name}'",
            "deleted_character": deleted_info,
            "removed_relationships": len(removed_relationships),
            "remaining_characters": len(self.state.characters)
        }
    
    def restore_filtered_character(self, name: str) -> Dict[str, Any]:
        """
        恢复被过滤的角色
        
        Args:
            name: 被过滤角色的名称
            
        Returns:
            恢复结果
        """
        import uuid
        
        # 查找被过滤的角色
        filtered_char = None
        filtered_index = -1
        for i, fc in enumerate(self.state.filtered_characters):
            if fc.name == name:
                filtered_char = fc
                filtered_index = i
                break
        
        if not filtered_char:
            # 列出所有被过滤的角色供参考
            available = [fc.name for fc in self.state.filtered_characters]
            return {
                "success": False,
                "error": f"在过滤列表中未找到角色: {name}",
                "available_filtered_characters": available[:20]  # 最多显示20个
            }
        
        # 检查是否已存在同名角色
        existing = self.state.get_character_by_name(name)
        if existing:
            return {
                "success": False,
                "error": f"角色 '{name}' 已存在于当前角色列表中 (ID: {existing.id})"
            }
        
        # 创建新角色（基于过滤记录的基本信息）
        char_id = f"char_{uuid.uuid4().hex[:8]}"
        character = Character(
            id=char_id,
            name=name,
            character_type=CharacterType.MINOR,  # 默认为次要角色
            appearance_count=filtered_char.appearances,
            dialogue_count=filtered_char.dialogues,
            is_refined=False,  # 需要重新精炼
        )
        
        # 添加到角色列表
        self.state.add_character(character)
        
        # 从过滤列表中移除
        self.state.filtered_characters.pop(filtered_index)
        
        return {
            "success": True,
            "message": f"成功恢复角色 '{name}'",
            "character_id": char_id,
            "character": character.to_dict(),
            "note": "角色已恢复，但信息有限。建议使用 update_character 或 refine_character 补充详细信息。"
        }
    
    def list_filtered_characters(self) -> Dict[str, Any]:
        """
        列出所有被过滤的角色
        
        Returns:
            过滤角色列表
        """
        return {
            "total": len(self.state.filtered_characters),
            "characters": [fc.to_dict() for fc in self.state.filtered_characters]
        }
    
    # ========================================================================
    # 辅助方法
    # ========================================================================
    
    def get_analysis_context(self) -> str:
        """获取用于分析的上下文"""
        chars_info = []
        for char in sorted(
            self.state.characters.values(),
            key=lambda c: c.appearance_count,
            reverse=True
        )[:20]:
            info = f"- {char.name}"
            if char.aliases:
                info += f" (别名: {', '.join(char.aliases)})"
            info += f": 出场{char.appearance_count}章, 对白{char.dialogue_count}条"
            if char.species:
                info += f", {char.species}"
            chars_info.append(info)
        
        return "\n".join(chars_info)
