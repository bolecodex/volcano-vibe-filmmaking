"""
🔍 项目概要提取器

核心提取逻辑：
- 使用 LLM 分析小说内容
- 提取项目基本信息和元数据
- 使用 backend/db_tools 更新数据库中的 Project 和 ProjectMeta 表
"""

import re
import json
from typing import Dict, Any, Callable, Optional, List
from dataclasses import dataclass, field

from langsmith import traceable
from langchain_core.messages import HumanMessage, SystemMessage

from .prompts import (
    PROJECT_SUMMARY_PROMPT,
    PROJECT_INFO_PROMPT,
    PROJECT_META_PROMPT,
)


@dataclass
class ProjectSummaryState:
    """项目概要提取状态"""
    # 项目信息
    project_id: Optional[str] = None
    project_db_id: Optional[int] = None
    
    # 原始内容
    source_content: Optional[str] = None
    word_count: int = 0
    
    # 提取的项目信息
    name: Optional[str] = None
    description: Optional[str] = None
    
    # 提取的元数据
    genre: Optional[str] = None
    target_audience: Optional[str] = None
    tone: Optional[str] = None
    era: Optional[str] = None
    world_setting: Optional[str] = None
    synopsis: Optional[str] = None
    themes: List[str] = field(default_factory=list)
    
    # 处理状态
    is_extracted: bool = False
    is_saved: bool = False
    errors: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_id": self.project_id,
            "project_db_id": self.project_db_id,
            "word_count": self.word_count,
            "name": self.name,
            "description": self.description,
            "genre": self.genre,
            "target_audience": self.target_audience,
            "tone": self.tone,
            "era": self.era,
            "world_setting": self.world_setting,
            "synopsis": self.synopsis,
            "themes": self.themes,
            "is_extracted": self.is_extracted,
            "is_saved": self.is_saved,
            "errors": self.errors,
        }
    
    def get_project_update_data(self) -> Dict[str, Any]:
        """获取用于更新 Project 表的数据"""
        data = {}
        if self.name:
            data["name"] = self.name
        if self.description:
            data["description"] = self.description
        return data
    
    def get_meta_update_data(self) -> Dict[str, Any]:
        """获取用于更新 ProjectMeta 表的数据"""
        data = {}
        if self.genre:
            data["genre"] = self.genre
        if self.target_audience:
            data["target_audience"] = self.target_audience
        if self.tone:
            data["tone"] = self.tone
        if self.era:
            data["era"] = self.era
        if self.world_setting:
            data["world_setting"] = self.world_setting
        if self.synopsis:
            data["synopsis"] = self.synopsis
        if self.themes:
            # 转换为逗号分隔的字符串，供 update_project_meta 使用
            data["themes"] = ",".join(self.themes)
        return data


class ProjectSummaryExtractor:
    """项目概要提取器（使用 db_tools）"""
    
    def __init__(
        self, 
        llm: Any = None,
        streaming: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
    ):
        """
        初始化项目概要提取器
        
        Args:
            llm: LLM 实例
            streaming: 是否启用流式输出
            on_token: 流式输出时的 token 回调函数
        """
        self.llm = llm
        self.state = ProjectSummaryState()
        self.streaming = streaming
        self.on_token = on_token
        
        # 配置
        self.max_content_chars = 16000  # 内容最大字符数
    
    def set_llm(self, llm: Any):
        """设置 LLM 实例"""
        self.llm = llm
    
    def set_streaming(self, streaming: bool, on_token: Optional[Callable[[str], None]] = None):
        """设置流式输出"""
        self.streaming = streaming
        if on_token:
            self.on_token = on_token
    
    def _ensure_llm(self):
        """确保 LLM 已设置"""
        if self.llm is None:
            raise ValueError("LLM 未设置，请先调用 set_llm()")
    
    # ========================================================================
    # LLM 调用辅助
    # ========================================================================
    
    @traceable(name="ProjectSummaryExtractor._call_llm", run_type="llm")
    def _call_llm(self, prompt: str, system_prompt: str = None) -> str:
        """调用 LLM 并返回响应文本"""
        self._ensure_llm()
        
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        
        if self.streaming:
            # 流式调用
            try:
                from core.config.streaming import stream_llm_call
                tokens = []
                for token in stream_llm_call(self.llm, messages, on_token=self.on_token):
                    tokens.append(token)
                return "".join(tokens)
            except ImportError:
                # 回退到普通调用
                response = self.llm.invoke(messages)
                return response.content
        else:
            # 普通调用
            response = self.llm.invoke(messages)
            return response.content
    
    def _parse_json_response(self, response: str) -> Any:
        """解析 LLM 返回的 JSON"""
        if response is None:
            return {}
        
        if isinstance(response, (list, dict)):
            return response
        
        content = str(response).strip()
        if not content:
            return {}
        
        original_content = content  # 保留原始内容用于调试
        
        try:
            # 提取 JSON 块
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                parts = content.split("```")
                # 找到包含 { 的部分
                for part in parts:
                    if '{' in part:
                        content = part.strip()
                        break
            
            # 找到 JSON 对象
            start_brace = content.find('{')
            if start_brace >= 0:
                # 使用平衡括号方法找到匹配的结束括号
                brace_count = 0
                end_pos = -1
                in_string = False
                escape_next = False
                
                for i, char in enumerate(content[start_brace:]):
                    if escape_next:
                        escape_next = False
                        continue
                    if char == '\\':
                        escape_next = True
                        continue
                    if char == '"' and not escape_next:
                        in_string = not in_string
                        continue
                    if not in_string:
                        if char == '{':
                            brace_count += 1
                        elif char == '}':
                            brace_count -= 1
                            if brace_count == 0:
                                end_pos = start_brace + i + 1
                                break
                
                if end_pos > start_brace:
                    content = content[start_brace:end_pos]
                else:
                    # 回退到简单方法
                    end = content.rfind('}') + 1
                    if end > start_brace:
                        content = content[start_brace:end]
            
            return json.loads(content)
            
        except (json.JSONDecodeError, IndexError, ValueError) as e:
            # 尝试多种修复策略
            fixed_content = content
            
            # 策略1: 移除尾部逗号
            try:
                fixed = re.sub(r',(\s*[}\]])', r'\1', fixed_content)
                return json.loads(fixed)
            except Exception:
                pass
            
            # 策略2: 修复缺少引号的键
            try:
                fixed = re.sub(r'(\{|\,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'\1"\2":', fixed_content)
                fixed = re.sub(r',(\s*[}\]])', r'\1', fixed)
                return json.loads(fixed)
            except Exception:
                pass
            
            # 策略3: 尝试修复中文引号
            try:
                fixed = fixed_content.replace('"', '"').replace('"', '"')
                fixed = fixed.replace(''', "'").replace(''', "'")
                fixed = re.sub(r',(\s*[}\]])', r'\1', fixed)
                return json.loads(fixed)
            except Exception:
                pass
            
            # 策略4: 修复字符串中的换行符（LLM 常见问题）
            try:
                # 将字符串值中的实际换行替换为 \n
                def fix_multiline_strings(s):
                    result = []
                    in_string = False
                    i = 0
                    while i < len(s):
                        char = s[i]
                        if char == '\\' and i + 1 < len(s):
                            result.append(char)
                            result.append(s[i + 1])
                            i += 2
                            continue
                        if char == '"':
                            in_string = not in_string
                        if in_string and char == '\n':
                            result.append('\\n')
                        elif in_string and char == '\r':
                            pass  # 跳过 \r
                        else:
                            result.append(char)
                        i += 1
                    return ''.join(result)
                
                fixed = fix_multiline_strings(fixed_content)
                fixed = re.sub(r',(\s*[}\]])', r'\1', fixed)
                return json.loads(fixed)
            except Exception:
                pass
            
            # 策略5: 使用更宽松的正则表达式提取键值对
            try:
                # 尝试提取主要字段
                result = {"project": {}, "meta": {}}
                
                # 提取 name
                name_match = re.search(r'"name"\s*:\s*"([^"]*)"', fixed_content)
                if name_match:
                    result["project"]["name"] = name_match.group(1)
                
                # 提取 description
                desc_match = re.search(r'"description"\s*:\s*"((?:[^"\\]|\\.)*)"', fixed_content, re.DOTALL)
                if desc_match:
                    result["project"]["description"] = desc_match.group(1).replace('\\n', '\n')
                
                # 提取 meta 字段
                for field in ["genre", "target_audience", "tone", "era"]:
                    match = re.search(rf'"{field}"\s*:\s*"([^"]*)"', fixed_content)
                    if match:
                        result["meta"][field] = match.group(1)
                
                # 提取 world_setting 和 synopsis（可能包含多行）
                for field in ["world_setting", "synopsis"]:
                    match = re.search(rf'"{field}"\s*:\s*"((?:[^"\\]|\\.)*)"', fixed_content, re.DOTALL)
                    if match:
                        result["meta"][field] = match.group(1).replace('\\n', '\n')
                
                # 提取 themes 数组
                themes_match = re.search(r'"themes"\s*:\s*\[(.*?)\]', fixed_content, re.DOTALL)
                if themes_match:
                    themes_str = themes_match.group(1)
                    themes = re.findall(r'"([^"]*)"', themes_str)
                    result["meta"]["themes"] = themes
                
                if result["project"].get("name") or result["meta"].get("genre"):
                    return result
            except Exception:
                pass
            
            # 所有策略都失败
            raise ValueError(f"JSON 解析失败: {str(e)}")
    
    def _truncate_content(self, content: str, max_chars: int = None) -> str:
        """截断内容到指定长度"""
        if max_chars is None:
            max_chars = self.max_content_chars
            
        if len(content) <= max_chars:
            return content
        
        half = max_chars // 2
        return content[:half] + "\n\n... [内容过长已截断] ...\n\n" + content[-half:]
    
    # ========================================================================
    # 项目加载（使用 db_tools）
    # ========================================================================
    
    def load_project(self, project_id: str) -> Dict[str, Any]:
        """
        从数据库加载项目
        
        使用 backend/db_tools 的基础设施
        
        Args:
            project_id: 项目的 UUID
            
        Returns:
            加载结果
        """
        from backend.db_tools.base_tools import (
            set_project_context,
            get_current_db_id,
            get_db_session,
            Project,
        )
        
        # 设置项目上下文
        if not set_project_context(project_id):
            return {"success": False, "error": f"项目不存在: {project_id}"}
        
        db_id = get_current_db_id()
        session = get_db_session()
        
        try:
            # 查询项目
            project = session.query(Project).filter(Project.id == db_id).first()
            
            if not project:
                return {"success": False, "error": f"项目不存在: {project_id}"}
            
            # 检查是否有原始内容
            if not project.source_content:
                return {"success": False, "error": "项目没有原始内容(source_content)，无法进行分析"}
            
            # 设置状态
            self.state = ProjectSummaryState()
            self.state.project_id = project.project_id
            self.state.project_db_id = project.id
            self.state.source_content = project.source_content
            self.state.word_count = len(project.source_content)
            
            # 保留现有的非空字段值
            if project.name and project.name != "未命名项目":
                self.state.name = project.name
            if project.description:
                self.state.description = project.description
            
            return {
                "success": True,
                "project_id": project.project_id,
                "word_count": self.state.word_count,
                "has_existing_name": bool(self.state.name),
            }
            
        except Exception as e:
            return {"success": False, "error": f"加载项目失败: {str(e)}"}
        finally:
            session.close()
    
    def load_content(self, content: str, project_id: Optional[str] = None) -> Dict[str, Any]:
        """
        直接加载内容（不从数据库）
        
        Args:
            content: 小说/剧本内容
            project_id: 可选的项目ID
            
        Returns:
            加载结果
        """
        self.state = ProjectSummaryState()
        self.state.source_content = content
        self.state.word_count = len(content)
        if project_id:
            self.state.project_id = project_id
        
        return {
            "success": True,
            "word_count": self.state.word_count,
        }
    
    # ========================================================================
    # 分析功能
    # ========================================================================
    
    @traceable(name="extract_project_summary", run_type="chain")
    def extract(self) -> Dict[str, Any]:
        """
        提取项目概要信息
        
        一次性提取项目信息和元数据。
        
        Returns:
            提取结果
        """
        if not self.state.source_content:
            return {"success": False, "error": "未加载内容，请先调用 load_project 或 load_content"}
        
        # 截断过长内容
        truncated_content = self._truncate_content(self.state.source_content)
        
        prompt = PROJECT_SUMMARY_PROMPT.format(novel_content=truncated_content)
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            # 解析项目信息
            project_data = data.get("project", {})
            # 只有当当前状态中没有名称时才更新
            if not self.state.name:
                self.state.name = project_data.get("name", "未命名作品")
            if not self.state.description:
                self.state.description = project_data.get("description", "")
            
            # 解析元数据
            meta_data = data.get("meta", {})
            self.state.genre = meta_data.get("genre", "")
            self.state.target_audience = meta_data.get("target_audience", "")
            self.state.tone = meta_data.get("tone", "")
            self.state.era = meta_data.get("era", "")
            self.state.world_setting = meta_data.get("world_setting", "")
            self.state.synopsis = meta_data.get("synopsis", "")
            self.state.themes = meta_data.get("themes", [])
            
            self.state.is_extracted = True
            
            return {
                "success": True,
                "project": {
                    "name": self.state.name,
                    "description": self.state.description,
                },
                "meta": {
                    "genre": self.state.genre,
                    "target_audience": self.state.target_audience,
                    "tone": self.state.tone,
                    "era": self.state.era,
                    "world_setting": self.state.world_setting,
                    "synopsis": self.state.synopsis,
                    "themes": self.state.themes,
                },
            }
            
        except Exception as e:
            self.state.errors.append(f"提取失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @traceable(name="extract_project_info", run_type="chain")
    def extract_project_info(self) -> Dict[str, Any]:
        """
        单独提取项目基本信息
        
        Returns:
            项目信息
        """
        if not self.state.source_content:
            return {"success": False, "error": "未加载内容"}
        
        truncated_content = self._truncate_content(self.state.source_content)
        prompt = PROJECT_INFO_PROMPT.format(novel_content=truncated_content)
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            if not self.state.name:
                self.state.name = data.get("name", "未命名作品")
            if not self.state.description:
                self.state.description = data.get("description", "")
            
            return {
                "success": True,
                "name": self.state.name,
                "description": self.state.description,
            }
            
        except Exception as e:
            self.state.errors.append(f"项目信息提取失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    @traceable(name="extract_project_meta", run_type="chain")
    def extract_project_meta(self) -> Dict[str, Any]:
        """
        单独提取元数据
        
        Returns:
            元数据
        """
        if not self.state.source_content:
            return {"success": False, "error": "未加载内容"}
        
        # 如果没有项目信息，先提取
        if not self.state.name:
            info_result = self.extract_project_info()
            if not info_result.get("success"):
                return info_result
        
        truncated_content = self._truncate_content(self.state.source_content)
        
        prompt = PROJECT_META_PROMPT.format(
            novel_content=truncated_content,
            project_name=self.state.name or "未命名作品",
            project_description=self.state.description or ""
        )
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            
            self.state.genre = data.get("genre", "")
            self.state.target_audience = data.get("target_audience", "")
            self.state.tone = data.get("tone", "")
            self.state.era = data.get("era", "")
            self.state.world_setting = data.get("world_setting", "")
            self.state.synopsis = data.get("synopsis", "")
            self.state.themes = data.get("themes", [])
            
            self.state.is_extracted = True
            
            return {
                "success": True,
                "genre": self.state.genre,
                "target_audience": self.state.target_audience,
                "tone": self.state.tone,
                "era": self.state.era,
                "world_setting": self.state.world_setting,
                "synopsis": self.state.synopsis,
                "themes": self.state.themes,
            }
            
        except Exception as e:
            self.state.errors.append(f"元数据提取失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    # ========================================================================
    # 保存到数据库（使用 db_tools）
    # ========================================================================
    
    def save_to_database(self) -> Dict[str, Any]:
        """
        将提取的信息保存到数据库
        
        使用 backend/db_tools 的工具函数
        
        Returns:
            保存结果
        """
        if not self.state.project_db_id:
            return {"success": False, "error": "没有关联的数据库项目ID"}
        
        if not self.state.is_extracted:
            return {"success": False, "error": "尚未提取信息，请先调用 extract()"}
        
        from backend.db_tools.base_tools import (
            set_project_context,
            get_db_session,
            now_datetime,
            Project,
            ProjectMeta,
        )
        
        # 确保项目上下文已设置
        set_project_context(self.state.project_id)
        
        session = get_db_session()
        
        try:
            # 更新 Project 表
            project = session.query(Project).filter(
                Project.id == self.state.project_db_id
            ).first()
            
            if not project:
                return {"success": False, "error": "项目不存在"}
            
            # 更新项目基本信息
            updated_project_fields = []
            if self.state.name:
                project.name = self.state.name
                updated_project_fields.append("name")
            if self.state.description:
                project.description = self.state.description
                updated_project_fields.append("description")
            
            if updated_project_fields:
                project.updated_at = now_datetime()
            
            # 更新或创建 ProjectMeta
            updated_meta_fields = []
            
            if project.meta:
                meta = project.meta
            else:
                # 创建新的元数据
                meta = ProjectMeta(project_id=project.id)
                session.add(meta)
            
            if self.state.genre:
                meta.genre = self.state.genre
                updated_meta_fields.append("genre")
            if self.state.target_audience:
                meta.target_audience = self.state.target_audience
                updated_meta_fields.append("target_audience")
            if self.state.tone:
                meta.tone = self.state.tone
                updated_meta_fields.append("tone")
            if self.state.era:
                meta.era = self.state.era
                updated_meta_fields.append("era")
            if self.state.world_setting:
                meta.world_setting = self.state.world_setting
                updated_meta_fields.append("world_setting")
            if self.state.synopsis:
                meta.synopsis = self.state.synopsis
                updated_meta_fields.append("synopsis")
            if self.state.themes:
                meta.themes = self.state.themes
                updated_meta_fields.append("themes")
            
            if updated_meta_fields:
                meta.updated_at = now_datetime()
            
            session.commit()
            self.state.is_saved = True
            
            return {
                "success": True,
                "project_id": self.state.project_id,
                "updated_fields": {
                    "project": updated_project_fields,
                    "meta": updated_meta_fields,
                }
            }
            
        except Exception as e:
            session.rollback()
            self.state.errors.append(f"保存失败: {str(e)}")
            return {"success": False, "error": str(e)}
        finally:
            session.close()
    
    def save_using_tools(self) -> Dict[str, Any]:
        """
        使用 db_tools 工具函数保存（替代直接 ORM 操作）
        
        这个方法调用已有的 project_tools 中的工具函数
        
        Returns:
            保存结果
        """
        if not self.state.project_id:
            return {"success": False, "error": "没有关联的项目ID"}
        
        if not self.state.is_extracted:
            return {"success": False, "error": "尚未提取信息，请先调用 extract()"}
        
        from backend.db_tools.base_tools import set_project_context
        from backend.db_tools.project_tools import update_project, update_project_meta
        
        # 设置项目上下文
        set_project_context(self.state.project_id)
        
        results = {"project": None, "meta": None, "errors": []}
        
        # 更新 Project
        project_data = self.state.get_project_update_data()
        if project_data:
            try:
                result = update_project.invoke({
                    "name": project_data.get("name"),
                    "description": project_data.get("description"),
                })
                results["project"] = result
            except Exception as e:
                results["errors"].append(f"更新项目失败: {str(e)}")
        
        # 更新 ProjectMeta
        meta_data = self.state.get_meta_update_data()
        if meta_data:
            try:
                result = update_project_meta.invoke({
                    "genre": meta_data.get("genre"),
                    "target_audience": meta_data.get("target_audience"),
                    "tone": meta_data.get("tone"),
                    "era": meta_data.get("era"),
                    "world_setting": meta_data.get("world_setting"),
                    "synopsis": meta_data.get("synopsis"),
                    "themes": meta_data.get("themes"),  # 已经是逗号分隔的字符串
                })
                results["meta"] = result
            except Exception as e:
                results["errors"].append(f"更新元数据失败: {str(e)}")
        
        if results["errors"]:
            return {"success": False, "errors": results["errors"]}
        
        self.state.is_saved = True
        return {
            "success": True,
            "project_id": self.state.project_id,
            "results": results,
        }
    
    # ========================================================================
    # 输出
    # ========================================================================
    
    def get_result(self) -> Dict[str, Any]:
        """获取提取结果"""
        return self.state.to_dict()
    
    def get_formatted_output(self) -> str:
        """获取格式化输出"""
        if not self.state.is_extracted:
            return "尚未进行分析"
        
        output = []
        output.append("=" * 60)
        output.append("[QUEUE] 项目概要分析结果")
        output.append("=" * 60)
        
        output.append(f"\n📌 项目名称: {self.state.name or '未命名'}")
        output.append(f"[LOG] 项目描述: {self.state.description or '无'}")
        
        output.append("\n--- 元数据 ---")
        output.append(f"🎭 题材类型: {self.state.genre or '未知'}")
        output.append(f"👥 目标受众: {self.state.target_audience or '未知'}")
        output.append(f"🎨 整体基调: {self.state.tone or '未知'}")
        output.append(f"🕐 时代背景: {self.state.era or '未知'}")
        
        if self.state.themes:
            output.append(f"🏷️ 主题标签: {', '.join(self.state.themes)}")
        
        if self.state.world_setting:
            output.append(f"\n🌍 世界观设定:\n{self.state.world_setting}")
        
        if self.state.synopsis:
            output.append(f"\n📖 故事概要:\n{self.state.synopsis}")
        
        output.append("\n" + "=" * 60)
        
        return "\n".join(output)
