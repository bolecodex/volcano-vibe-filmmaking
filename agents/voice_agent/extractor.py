"""
🔍 配音描述词提取器

核心提取/生成逻辑：
- 加载剧本和角色信息
- 生成角色声线档案
- 提取台词
- 生成表演参数
- 组装配音描述词

优化特性：
- 批量处理：一次LLM调用处理多条台词
- 分段处理：长剧本自动分段
- 并发支持：可选的并发LLM调用
"""

import re
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from langsmith import traceable

from core.state import OutputManager, ArtifactType
from core.domain import (
    VoiceProfile,
    PerformanceParams,
    DialogueClip,
    VoiceScript,
    VoiceState,
)
from .prompts import (
    VOICE_PROFILE_PROMPT,
    PERFORMANCE_PARAMS_PROMPT,
    DIALOGUE_EXTRACT_PROMPT,
    BATCH_VOICE_PROFILE_PROMPT,
    BATCH_PERFORMANCE_PROMPT,
    DEFAULT_NOTICE,
)


class VoiceExtractor:
    """配音描述词提取器"""
    
    def __init__(self, output_manager: OutputManager, llm: Any = None):
        """
        初始化提取器
        
        Args:
            output_manager: 统一输出管理器
            llm: LLM 实例
        """
        self.output_manager = output_manager
        self.llm = llm
        self.state = VoiceState()
    
    def set_llm(self, llm: Any):
        """设置 LLM 实例"""
        self.llm = llm
    
    def _ensure_llm(self):
        """确保 LLM 已设置"""
        if self.llm is None:
            raise ValueError("LLM 未设置，请先调用 set_llm()")
    
    # ========================================================================
    # LLM 调用辅助
    # ========================================================================
    
    @traceable(name="VoiceExtractor._call_llm", run_type="llm")
    def _call_llm(self, prompt: str, system_prompt: str = None) -> str:
        """调用 LLM"""
        self._ensure_llm()
        
        from langchain_core.messages import HumanMessage, SystemMessage
        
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
            
            # 找到 JSON 数组或对象
            start_bracket = content.find('[')
            start_brace = content.find('{')
            
            if start_bracket >= 0 and (start_brace < 0 or start_bracket < start_brace):
                end = content.rfind(']') + 1
                if end > start_bracket:
                    content = content[start_bracket:end]
            elif start_brace >= 0:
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
    
    def _truncate_content(self, content: str, max_chars: int = 8000) -> str:
        """截断内容"""
        if len(content) <= max_chars:
            return content
        half = max_chars // 2
        return content[:half] + "\n\n... [内容过长已截断] ...\n\n" + content[-half:]
    
    # ========================================================================
    # 加载功能
    # ========================================================================
    
    def load_screenplay(self, screenplay_path: str) -> Dict[str, Any]:
        """
        加载剧本文件
        
        Args:
            screenplay_path: 剧本文件路径
            
        Returns:
            加载结果
        """
        path = Path(screenplay_path)
        if not path.exists():
            # 尝试在项目目录下查找
            project_path = self.output_manager.root_dir / screenplay_path
            if project_path.exists():
                path = project_path
            else:
                raise ValueError(f"剧本文件不存在: {screenplay_path}")
        
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        self.state.screenplay_path = str(path)
        self.state.screenplay_content = content
        
        return {
            "path": str(path),
            "char_count": len(content),
            "line_count": len(content.split('\n')),
        }
    
    def load_screenplay_from_project(self) -> Dict[str, Any]:
        """从项目中自动查找并加载剧本"""
        # 优先查找 phase2_screenplay 目录下的 JSON 剧本
        phase2_screenplay_dir = self.output_manager.root_dir / "phase2_screenplay"
        if phase2_screenplay_dir.exists():
            screenplay_json = phase2_screenplay_dir / "screenplay.json"
            if screenplay_json.exists():
                return self._load_screenplay_from_json(screenplay_json)
        
        # 查找可能的 Markdown 剧本文件
        possible_names = [
            "剧本.md", "screenplay.md", "script.md",
            "分镜.md", "storyboard.md",
        ]
        
        for name in possible_names:
            path = self.output_manager.root_dir / name
            if path.exists():
                return self.load_screenplay(str(path))
        
        # 查找 phase2_analysis 目录
        phase2_dir = self.output_manager.root_dir / "phase2_analysis"
        if phase2_dir.exists():
            for f in phase2_dir.glob("*.md"):
                if "剧本" in f.name or "screenplay" in f.name.lower():
                    return self.load_screenplay(str(f))
        
        raise ValueError("未找到剧本文件")
    
    def _load_screenplay_from_json(self, json_path: Path) -> Dict[str, Any]:
        """从 JSON 格式的剧本文件加载并转换为文本格式"""
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # 将 JSON 剧本转换为文本格式，便于后续处理
        lines = []
        meta = data.get("meta", {})
        lines.append(f"# {meta.get('title', '未命名剧本')}\n")
        
        for episode in data.get("episodes", []):
            ep_num = episode.get("episode_number", "")
            ep_title = episode.get("title", f"第{ep_num}集")
            lines.append(f"\n## 第{ep_num}集: {ep_title}\n")
            lines.append(f"概要: {episode.get('summary', '')}\n")
            
            for scene in episode.get("scenes", []):
                scene_num = scene.get("scene_number", "")
                heading = scene.get("heading", {})
                int_ext = heading.get("int_ext", "INT")
                location = heading.get("location", "未知地点")
                time = heading.get("time", "")
                
                lines.append(f"\n### 场景 {scene_num}")
                lines.append(f"{int_ext}. {location} - {time}\n")
                lines.append(f"{scene.get('description', '')}\n")
                
                # 角色
                characters = scene.get("characters_present", [])
                if characters:
                    lines.append(f"出场角色: {', '.join(characters)}\n")
                
                # 动作描述
                for action in scene.get("action_lines", []):
                    lines.append(f"  {action}")
                
                # 台词
                for dialogue in scene.get("dialogues", []):
                    char = dialogue.get("character", "")
                    line = dialogue.get("line", "")
                    parenthetical = dialogue.get("parenthetical", "")
                    if parenthetical:
                        lines.append(f"\n{char} {parenthetical}")
                    else:
                        lines.append(f"\n{char}")
                    lines.append(f"「{line}」\n")
        
        content = "\n".join(lines)
        
        self.state.screenplay_path = str(json_path)
        self.state.screenplay_content = content
        self.state.screenplay_json = data  # 保存原始 JSON 数据
        
        return {
            "path": str(json_path),
            "char_count": len(content),
            "line_count": len(content.split('\n')),
            "episode_count": len(data.get("episodes", [])),
            "format": "json",
        }

    def load_character_info(self) -> Dict[str, Any]:
        """
        加载角色信息（从 characters.json）
        
        Returns:
            角色信息
        """
        # 查找 characters.json
        possible_paths = [
            self.output_manager.root_dir / "phase1_analysis" / "characters.json",
            self.output_manager.root_dir / "characters.json",
        ]
        
        for path in possible_paths:
            if path.exists():
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                return {
                    "path": str(path),
                    "characters": data,
                }
        
        return {"path": None, "characters": {}}
    
    def load_voice_profiles(self, profiles_path: str = None) -> Dict[str, Any]:
        """
        加载角色声线档案
        
        Args:
            profiles_path: 声线档案文件路径（可选）
            
        Returns:
            加载结果
        """
        if profiles_path:
            path = Path(profiles_path)
        else:
            # 默认路径
            path = self.output_manager.root_dir / "配音角色.md"
        
        if not path.exists():
            return {"path": None, "profiles_count": 0}
        
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 解析 Markdown 格式的声线档案
        profiles = self._parse_voice_profiles_md(content)
        
        for profile in profiles:
            self.state.add_voice_profile(profile)
        
        return {
            "path": str(path),
            "profiles_count": len(profiles),
            "characters": list(self.state.voice_profiles.keys()),
        }
    
    def _parse_voice_profiles_md(self, content: str) -> List[VoiceProfile]:
        """解析 Markdown 格式的声线档案"""
        profiles = []
        
        # 按 ### 分割
        sections = re.split(r'###\s*【角色声线档案】', content)
        
        for section in sections[1:]:  # 跳过第一个空段
            profile_data = {}
            
            # 提取各字段
            patterns = {
                "character_name": r'\*\*角色名\*\*[：:]\s*(.+)',
                "gender_age": r'\*\*性别/年龄\*\*[：:]\s*(.+)',
                "pitch_range": r'\*\*音域\*\*[：:]\s*(.+)',
                "resonance": r'\*\*共鸣位置\*\*[：:]\s*(.+)',
                "timbre": r'\*\*音色质感\*\*[：:]\s*(.+)',
                "vocal_state": r'\*\*声带状态\*\*[：:]\s*(.+)',
                "breathiness": r'\*\*气声比例\*\*[：:]\s*(.+)',
                "articulation": r'\*\*咬字风格\*\*[：:]\s*(.+)',
                "character_aura": r'\*\*角色气质\*\*[：:]\s*(.+)',
                "speech_style": r'\*\*口吻类型\*\*[：:]\s*(.+)',
                "forbidden": r'\*\*禁忌项\*\*[：:]\s*(.+)',
            }
            
            for key, pattern in patterns.items():
                match = re.search(pattern, section)
                if match:
                    profile_data[key] = match.group(1).strip()
            
            if profile_data.get("character_name"):
                # 解析性别/年龄
                gender_age = profile_data.get("gender_age", "")
                parts = gender_age.split("，")
                gender = parts[0] if parts else ""
                age = parts[1] if len(parts) > 1 else ""
                
                # 解析禁忌项
                forbidden_str = profile_data.get("forbidden", "")
                forbidden = [f.strip() for f in forbidden_str.split("、") if f.strip() and f.strip() != "无"]
                
                profiles.append(VoiceProfile(
                    character_name=profile_data["character_name"],
                    gender=gender,
                    age=age,
                    pitch_range=profile_data.get("pitch_range", ""),
                    resonance=profile_data.get("resonance", ""),
                    timbre=profile_data.get("timbre", ""),
                    vocal_state=profile_data.get("vocal_state", ""),
                    breathiness=profile_data.get("breathiness", ""),
                    articulation=profile_data.get("articulation", ""),
                    character_aura=profile_data.get("character_aura", ""),
                    speech_style=profile_data.get("speech_style", ""),
                    forbidden=forbidden,
                ))
        
        return profiles
    
    def load_style_anchor(self, style_path: str = None) -> Dict[str, Any]:
        """
        加载整体风格（从style_anchor_agent的输出）
        
        优先级：
        1. 指定的style_path
        2. phase1_analysis/style_anchor.json (anchor_line字段)
        3. phase1_analysis/整体风格.md
        4. 整体风格.md
        5. rule/整体风格规则.md
        
        Args:
            style_path: 风格文件路径（可选）
            
        Returns:
            加载结果
        """
        style_content = ""
        found_path = None
        
        if style_path:
            path = Path(style_path)
            if path.exists():
                found_path = path
                if path.suffix == '.json':
                    style_content = self._load_style_from_json(path)
                else:
                    style_content = self._load_style_from_md(path)
        else:
            # 按优先级查找
            possible_paths = [
                # 优先从style_anchor_agent的JSON输出加载
                (self.output_manager.root_dir / "phase1_analysis" / "style_anchor.json", "json"),
                # 然后是整体风格.md
                (self.output_manager.root_dir / "phase1_analysis" / "整体风格.md", "md"),
                (self.output_manager.root_dir / "整体风格.md", "md"),
                (self.output_manager.root_dir / "rule" / "整体风格规则.md", "md"),
            ]
            
            for p, file_type in possible_paths:
                if p.exists():
                    found_path = p
                    if file_type == "json":
                        style_content = self._load_style_from_json(p)
                    else:
                        style_content = self._load_style_from_md(p)
                    if style_content:
                        break
        
        self.state.style_anchor = style_content
        
        return {
            "path": str(found_path) if found_path else None,
            "style": self.state.style_anchor,
        }
    
    def _load_style_from_json(self, path: Path) -> str:
        """从style_anchor.json加载风格"""
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 优先使用anchor_line
            style_anchor = data.get("style_anchor", {})
            if isinstance(style_anchor, dict):
                anchor_line = style_anchor.get("anchor_line", "")
                if anchor_line:
                    return anchor_line
            
            return ""
        except Exception:
            return ""
    
    def _load_style_from_md(self, path: Path) -> str:
        """从Markdown文件加载风格"""
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 提取"风格："后面的内容（支持多行）
            match = re.search(r'风格[：:]\s*\n?(.+?)(?:\n\n|\n#|$)', content, re.DOTALL)
            if match:
                return match.group(1).strip()
            
            # 如果没有明确的"风格："，取第一行非空内容
            for line in content.split('\n'):
                line = line.strip()
                if line and not line.startswith('#') and not line.startswith('风格'):
                    return line
            
            return ""
        except Exception:
            return ""
    
    # ========================================================================
    # 角色声线档案生成
    # ========================================================================
    
    @traceable(name="generate_voice_profile", run_type="chain")
    def generate_voice_profile(
        self,
        character_name: str,
        gender: str = "",
        age: str = "",
        personality: str = "",
        background: str = "",
        dialogue_samples: str = "",
    ) -> Dict[str, Any]:
        """
        生成单个角色的声线档案
        
        Args:
            character_name: 角色名
            gender: 性别
            age: 年龄
            personality: 性格特点
            background: 背景描述
            dialogue_samples: 台词示例
            
        Returns:
            生成结果
        """
        prompt = VOICE_PROFILE_PROMPT.format(
            character_name=character_name,
            gender=gender or "未知",
            age=age or "未知",
            personality=personality or "未知",
            background=background or "未知",
            dialogue_samples=dialogue_samples or "无",
        )
        
        try:
            response = self._call_llm(prompt)
            profile_data = self._parse_json_response(response)
            
            profile = VoiceProfile.from_dict(profile_data)
            self.state.add_voice_profile(profile)
            
            return {
                "status": "success",
                "profile": profile.to_dict(),
            }
            
        except Exception as e:
            self.state.errors.append(f"生成 {character_name} 声线档案失败: {str(e)}")
            return {"status": "error", "error": str(e)}

    @traceable(name="generate_all_voice_profiles", run_type="chain")
    def generate_all_voice_profiles(self, character_info: Dict = None) -> Dict[str, Any]:
        """
        批量生成所有角色的声线档案
        
        Args:
            character_info: 角色信息（可选）
            
        Returns:
            生成结果
        """
        if not self.state.screenplay_content:
            return {"error": "请先加载剧本"}
        
        # 准备角色信息
        char_info_str = ""
        if character_info:
            char_info_str = json.dumps(character_info, ensure_ascii=False, indent=2)
        
        # 截断剧本内容
        screenplay = self._truncate_content(self.state.screenplay_content, 6000)
        
        prompt = BATCH_VOICE_PROFILE_PROMPT.format(
            screenplay_content=screenplay,
            character_info=char_info_str or "无",
        )
        
        try:
            response = self._call_llm(prompt)
            profiles_data = self._parse_json_response(response)
            
            if not isinstance(profiles_data, list):
                profiles_data = [profiles_data]
            
            generated = 0
            for data in profiles_data:
                if data.get("character_name"):
                    profile = VoiceProfile.from_dict(data)
                    self.state.add_voice_profile(profile)
                    generated += 1
            
            return {
                "status": "success",
                "generated_count": generated,
                "characters": list(self.state.voice_profiles.keys()),
            }
            
        except Exception as e:
            self.state.errors.append(f"批量生成声线档案失败: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    # ========================================================================
    # 台词提取
    # ========================================================================
    
    @traceable(name="extract_dialogues", run_type="chain")
    def extract_dialogues(self, max_dialogues: int = 100) -> Dict[str, Any]:
        """
        从剧本中提取台词（优化版：分段处理长剧本）
        
        Args:
            max_dialogues: 最大提取台词数，默认100条（避免处理过多）
            
        Returns:
            提取结果
        """
        if not self.state.screenplay_content:
            return {"error": "请先加载剧本"}
        
        content = self.state.screenplay_content
        self.state.dialogues = []
        
        # 如果内容较短，直接处理
        if len(content) <= 10000:
            self._extract_dialogues_from_chunk(content, 0)
        else:
            # 分段处理长剧本（按集/章节分割）
            chunks = self._split_screenplay_into_chunks(content)
            clip_offset = 0
            
            for chunk in chunks:
                if len(self.state.dialogues) >= max_dialogues:
                    break
                extracted = self._extract_dialogues_from_chunk(chunk, clip_offset)
                clip_offset += extracted
        
        return {
            "status": "success",
            "dialogue_count": len(self.state.dialogues),
            "characters": list(set(d.character_name for d in self.state.dialogues)),
        }
    
    def _split_screenplay_into_chunks(self, content: str, max_chunk_size: int = 8000) -> List[str]:
        """将剧本按集/章节分割成多个块"""
        # 尝试按"第X集"分割
        chunks = re.split(r'\n(?=第[一二三四五六七八九十\d]+集)', content)
        
        # 如果分割后块太大，进一步分割
        result = []
        for chunk in chunks:
            if len(chunk) <= max_chunk_size:
                if chunk.strip():
                    result.append(chunk)
            else:
                # 按场景分割
                scenes = re.split(r'\n(?=\d+-\d+\s)', chunk)
                current = ""
                for scene in scenes:
                    if len(current) + len(scene) <= max_chunk_size:
                        current += scene
                    else:
                        if current.strip():
                            result.append(current)
                        current = scene
                if current.strip():
                    result.append(current)
        
        return result if result else [content[:max_chunk_size]]
    
    def _extract_dialogues_from_chunk(self, chunk: str, clip_offset: int) -> int:
        """从单个块中提取台词"""
        prompt = DIALOGUE_EXTRACT_PROMPT.format(screenplay_content=chunk)
        
        try:
            response = self._call_llm(prompt)
            dialogues_data = self._parse_json_response(response)
            
            if not isinstance(dialogues_data, list):
                dialogues_data = [dialogues_data]
            
            extracted = 0
            for data in dialogues_data:
                if data.get("dialogue_text"):
                    data["clip_index"] = clip_offset + extracted + 1
                    dialogue = DialogueClip.from_dict(data)
                    self.state.add_dialogue(dialogue)
                    extracted += 1
            
            return extracted
            
        except Exception as e:
            self.state.errors.append(f"提取台词失败: {str(e)}")
            return 0
    
    # ========================================================================
    # 表演参数生成
    # ========================================================================
    
    @traceable(name="generate_performance_params", run_type="chain")
    def generate_performance_params(self, dialogue: DialogueClip) -> Dict[str, Any]:
        """
        为单条台词生成表演参数
        
        Args:
            dialogue: 台词片段
            
        Returns:
            生成结果
        """
        prompt = PERFORMANCE_PARAMS_PROMPT.format(
            character_name=dialogue.character_name,
            scene_desc=dialogue.scene_desc,
            context=dialogue.context or "无",
            bracket_hint=dialogue.bracket_hint or "无",
            dialogue_text=dialogue.dialogue_text,
        )
        
        try:
            response = self._call_llm(prompt)
            params_data = self._parse_json_response(response)
            
            params = PerformanceParams.from_dict(params_data)
            
            return {
                "status": "success",
                "params": params.to_dict(),
            }
            
        except Exception as e:
            # 返回默认参数
            return {
                "status": "default",
                "params": PerformanceParams(
                    emotion="平静",
                    speed="中等",
                    intonation="平稳",
                    breath="平稳轻柔",
                    volume="正常",
                    emphasis="无明显重音",
                ).to_dict(),
            }
    
    @traceable(name="generate_all_voice_scripts", run_type="chain")
    def generate_all_voice_scripts(self, batch_size: int = 20) -> Dict[str, Any]:
        """
        批量生成所有配音描述词（优化版：批量处理 + 并发）
        
        Args:
            batch_size: 每批处理的台词数量，默认20条
            
        Returns:
            生成结果
        """
        if not self.state.dialogues:
            return {"error": "请先提取台词"}
        
        if not self.state.voice_profiles:
            return {"error": "请先生成角色声线档案"}
        
        self.state.voice_scripts = []
        generated = 0
        errors = 0
        
        # 预处理：为每条台词匹配声线档案
        dialogues_with_profiles = []
        for dialogue in self.state.dialogues:
            profile = self.state.get_voice_profile(dialogue.character_name)
            if not profile:
                # 尝试模糊匹配
                for name, p in self.state.voice_profiles.items():
                    if name in dialogue.character_name or dialogue.character_name in name:
                        profile = p
                        break
            
            if not profile:
                self.state.errors.append(f"未找到角色 {dialogue.character_name} 的声线档案")
                errors += 1
                continue
            
            dialogues_with_profiles.append((dialogue, profile))
        
        # 分批处理
        total_batches = (len(dialogues_with_profiles) + batch_size - 1) // batch_size
        
        for batch_idx in range(total_batches):
            start = batch_idx * batch_size
            end = min(start + batch_size, len(dialogues_with_profiles))
            batch = dialogues_with_profiles[start:end]
            
            # 批量生成表演参数
            batch_params = self._generate_batch_performance_params(batch)
            
            # 组装配音描述词
            for i, (dialogue, profile) in enumerate(batch):
                params = batch_params.get(i, PerformanceParams(
                    emotion="平静", speed="中等", intonation="平稳",
                    breath="平稳轻柔", volume="正常", emphasis="无明显重音"
                ))
                
                script = VoiceScript(
                    clip=dialogue,
                    style=self.state.style_anchor,
                    notice=DEFAULT_NOTICE,
                    voice_profile_str=profile.to_inline_str(),
                    performance=params,
                )
                
                self.state.add_voice_script(script)
                generated += 1
        
        return {
            "status": "success",
            "generated_count": generated,
            "error_count": errors,
            "total_clips": len(self.state.dialogues),
            "batches_processed": total_batches,
        }
    
    def _generate_batch_performance_params(
        self, 
        batch: List[tuple]
    ) -> Dict[int, PerformanceParams]:
        """
        批量生成表演参数（一次LLM调用处理多条台词）
        
        Args:
            batch: [(dialogue, profile), ...] 列表
            
        Returns:
            {index: PerformanceParams} 字典
        """
        # 构建批量prompt
        dialogues_text = []
        for i, (dialogue, profile) in enumerate(batch):
            dialogues_text.append(f"""
【台词{i+1}】
- 角色：{dialogue.character_name}
- 场景：{dialogue.scene_desc}
- 上下文：{dialogue.context or "无"}
- 括号提示：{dialogue.bracket_hint or "无"}
- 台词：「{dialogue.dialogue_text}」
""")
        
        prompt = f"""为以下{len(batch)}条台词批量生成表演参数。

## 台词列表
{"".join(dialogues_text)}

## 表演参数说明
- 情绪：平静/紧张/愤怒/悲伤/惊讶/担忧/温柔/冷漠/得意/玩味等（可叠加如"担忧但克制"）
- 语速：极慢/偏慢/中等/偏快/极快
- 语调：平稳/上扬/下沉/先升后降/起伏较大
- 气息：平稳轻柔/略重/急促/压抑/颤抖/哽咽感
- 音量：气声低语/低语/偏轻/正常/偏响/高喊
- 重音：具体字词或"无明显重音"

## 输出要求
返回JSON数组，每个元素对应一条台词：
```json
[
  {{"index": 1, "emotion": "...", "speed": "...", "intonation": "...", "breath": "...", "volume": "...", "emphasis": "..."}},
  {{"index": 2, "emotion": "...", "speed": "...", "intonation": "...", "breath": "...", "volume": "...", "emphasis": "..."}}
]
```
"""
        
        try:
            response = self._call_llm(prompt)
            params_list = self._parse_json_response(response)
            
            if not isinstance(params_list, list):
                params_list = [params_list]
            
            result = {}
            for item in params_list:
                idx = item.get("index", 0) - 1  # 转为0-based索引
                if 0 <= idx < len(batch):
                    result[idx] = PerformanceParams.from_dict(item)
            
            return result
            
        except Exception as e:
            # 出错时返回空字典，让调用方使用默认参数
            self.state.errors.append(f"批量生成表演参数失败: {str(e)}")
            return {}
    
    def generate_all_voice_scripts_concurrent(
        self, 
        batch_size: int = 20,
        max_workers: int = 3
    ) -> Dict[str, Any]:
        """
        并发批量生成所有配音描述词（更快但消耗更多API配额）
        
        Args:
            batch_size: 每批处理的台词数量
            max_workers: 最大并发数
            
        Returns:
            生成结果
        """
        if not self.state.dialogues:
            return {"error": "请先提取台词"}
        
        if not self.state.voice_profiles:
            return {"error": "请先生成角色声线档案"}
        
        # 预处理：为每条台词匹配声线档案
        dialogues_with_profiles = []
        errors = 0
        
        for dialogue in self.state.dialogues:
            profile = self.state.get_voice_profile(dialogue.character_name)
            if not profile:
                for name, p in self.state.voice_profiles.items():
                    if name in dialogue.character_name or dialogue.character_name in name:
                        profile = p
                        break
            
            if not profile:
                self.state.errors.append(f"未找到角色 {dialogue.character_name} 的声线档案")
                errors += 1
                continue
            
            dialogues_with_profiles.append((dialogue, profile))
        
        # 分批
        batches = []
        for i in range(0, len(dialogues_with_profiles), batch_size):
            batches.append((i, dialogues_with_profiles[i:i+batch_size]))
        
        # 并发处理
        all_results = {}
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(self._generate_batch_performance_params, batch): batch_idx
                for batch_idx, batch in batches
            }
            
            for future in as_completed(futures):
                batch_idx = futures[future]
                try:
                    batch_params = future.result()
                    # 调整索引到全局
                    for local_idx, params in batch_params.items():
                        global_idx = batch_idx + local_idx
                        all_results[global_idx] = params
                except Exception as e:
                    self.state.errors.append(f"批次{batch_idx}处理失败: {str(e)}")
        
        # 组装配音描述词
        self.state.voice_scripts = []
        generated = 0
        
        for i, (dialogue, profile) in enumerate(dialogues_with_profiles):
            params = all_results.get(i, PerformanceParams(
                emotion="平静", speed="中等", intonation="平稳",
                breath="平稳轻柔", volume="正常", emphasis="无明显重音"
            ))
            
            script = VoiceScript(
                clip=dialogue,
                style=self.state.style_anchor,
                notice=DEFAULT_NOTICE,
                voice_profile_str=profile.to_inline_str(),
                performance=params,
            )
            
            self.state.add_voice_script(script)
            generated += 1
        
        return {
            "status": "success",
            "generated_count": generated,
            "error_count": errors,
            "total_clips": len(self.state.dialogues),
            "batches_processed": len(batches),
            "mode": "concurrent",
        }

    # ========================================================================
    # 保存功能
    # ========================================================================
    
    def save_voice_profiles(self, output_path: str = None) -> Dict[str, Any]:
        """
        保存角色声线档案到 Markdown 文件
        
        Args:
            output_path: 输出路径（可选）
            
        Returns:
            保存结果
        """
        if not self.state.voice_profiles:
            return {"error": "没有声线档案可保存"}
        
        if output_path:
            path = Path(output_path)
        else:
            path = self.output_manager.root_dir / "配音角色.md"
        
        # 生成 Markdown 内容
        lines = ["# 配音角色声线档案\n"]
        lines.append(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        lines.append(f"角色数量：{len(self.state.voice_profiles)}\n")
        lines.append("---\n")
        
        for profile in self.state.voice_profiles.values():
            lines.append(profile.to_markdown())
            lines.append("\n---\n")
        
        content = "\n".join(lines)
        
        # 确保目录存在
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        self.state.output_file = str(path)
        
        return {
            "output_file": str(path),
            "profiles_count": len(self.state.voice_profiles),
        }
    
    def save_voice_scripts(self, output_path: str = None) -> Dict[str, Any]:
        """
        保存配音描述词到 Markdown 文件
        
        Args:
            output_path: 输出路径（可选）
            
        Returns:
            保存结果
        """
        if not self.state.voice_scripts:
            return {"error": "没有配音描述词可保存"}
        
        if output_path:
            path = Path(output_path)
        else:
            path = self.output_manager.root_dir / "配音角色台词描述词.md"
        
        # 生成 Markdown 内容
        lines = ["# 配音角色台词描述词\n"]
        lines.append(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        lines.append(f"台词数量：{len(self.state.voice_scripts)}\n")
        
        if self.state.style_anchor:
            lines.append(f"\n**全局风格**：{self.state.style_anchor}\n")
        
        lines.append("\n---\n")
        
        for script in self.state.voice_scripts:
            lines.append(script.to_markdown())
            lines.append("\n")
        
        content = "\n".join(lines)
        
        # 确保目录存在
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        self.state.output_file = str(path)
        
        return {
            "output_file": str(path),
            "scripts_count": len(self.state.voice_scripts),
        }
    
    def save_results_json(self) -> Dict[str, Any]:
        """
        保存结果到 JSON 文件（用于程序化处理）
        
        Returns:
            保存结果
        """
        output_data = {
            "created_at": datetime.now().isoformat(),
            "screenplay_path": self.state.screenplay_path,
            "style_anchor": self.state.style_anchor,
            "summary": self.state.get_summary(),
            "voice_profiles": {
                name: profile.to_dict()
                for name, profile in self.state.voice_profiles.items()
            },
            "voice_scripts": [s.to_dict() for s in self.state.voice_scripts],
        }
        
        artifact = self.output_manager.save_artifact(
            artifact_type=ArtifactType.VOICE_SCRIPTS,
            data=output_data,
            agent_name="voice_agent",
            metadata={
                "screenplay_path": self.state.screenplay_path,
                "profiles_count": len(self.state.voice_profiles),
                "scripts_count": len(self.state.voice_scripts),
            }
        )
        
        save_path = self.output_manager.root_dir / artifact.filepath
        
        return {
            "output_file": str(save_path),
            "artifact_id": artifact.id,
            "profiles_count": len(self.state.voice_profiles),
            "scripts_count": len(self.state.voice_scripts),
        }
    
    # ========================================================================
    # 完整流程
    # ========================================================================
    
    def process_scene_a(self, screenplay_path: str = None) -> Dict[str, Any]:
        """
        场景A：生成配音角色（完整流程）
        
        Args:
            screenplay_path: 剧本路径（可选）
            
        Returns:
            处理结果
        """
        results = {}
        
        # 1. 加载剧本
        if screenplay_path:
            results["load_screenplay"] = self.load_screenplay(screenplay_path)
        else:
            results["load_screenplay"] = self.load_screenplay_from_project()
        
        # 2. 加载角色信息
        results["load_character_info"] = self.load_character_info()
        
        # 3. 生成声线档案
        char_info = results["load_character_info"].get("characters")
        results["generate_profiles"] = self.generate_all_voice_profiles(char_info)
        
        # 4. 保存
        results["save"] = self.save_voice_profiles()
        
        return results
    
    def process_scene_b(
        self,
        screenplay_path: str = None,
        profiles_path: str = None,
        concurrent: bool = False,
        max_dialogues: int = 100,
    ) -> Dict[str, Any]:
        """
        场景B：生成配音台词描述词（完整流程）
        
        Args:
            screenplay_path: 剧本路径（可选）
            profiles_path: 声线档案路径（可选）
            concurrent: 是否使用并发模式（更快但消耗更多API）
            max_dialogues: 最大处理台词数（默认100，避免超时）
            
        Returns:
            处理结果
        """
        results = {}
        
        # 1. 加载剧本
        if screenplay_path:
            results["load_screenplay"] = self.load_screenplay(screenplay_path)
        else:
            results["load_screenplay"] = self.load_screenplay_from_project()
        
        # 2. 加载声线档案
        results["load_profiles"] = self.load_voice_profiles(profiles_path)
        
        if not self.state.voice_profiles:
            return {"error": "未找到角色声线档案，请先执行场景A生成配音角色"}
        
        # 3. 加载整体风格
        results["load_style"] = self.load_style_anchor()
        
        # 4. 提取台词（限制数量避免超时）
        results["extract_dialogues"] = self.extract_dialogues(max_dialogues=max_dialogues)
        
        # 5. 生成配音描述词（选择并发或串行模式）
        if concurrent:
            results["generate_scripts"] = self.generate_all_voice_scripts_concurrent()
        else:
            results["generate_scripts"] = self.generate_all_voice_scripts()
        
        # 6. 保存
        results["save_md"] = self.save_voice_scripts()
        results["save_json"] = self.save_results_json()
        
        return results
