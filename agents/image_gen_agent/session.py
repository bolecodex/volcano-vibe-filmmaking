"""
🎨 ImageGenAgent 会话管理器

多轮对话会话管理：
- 创建/恢复会话
- 维护对话历史
- 管理会话持久化
"""

import json
import uuid
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime

from .state import ImageGenState, ConversationMessage
from .context_loader import ContextLoader


class SessionManager:
    """
    多轮对话会话管理器
    
    职责：
    - 创建新会话并加载分镜头上下文
    - 获取/恢复现有会话
    - 维护对话历史
    - 管理会话持久化（可选）
    """
    
    def __init__(
        self,
        storage_dir: Optional[str] = None,
        enable_persistence: bool = True
    ):
        """
        初始化会话管理器
        
        Args:
            storage_dir: 会话存储目录（可选）
            enable_persistence: 是否启用持久化
        """
        self.enable_persistence = enable_persistence
        
        if storage_dir:
            self.storage_dir = Path(storage_dir)
        else:
            # 默认存储在 data/image_gen_sessions/
            self.storage_dir = Path(__file__).parent.parent.parent / "data" / "image_gen_sessions"
        
        if self.enable_persistence:
            self.storage_dir.mkdir(parents=True, exist_ok=True)
        
        # 内存中的活跃会话缓存
        self._active_sessions: Dict[str, ImageGenState] = {}
        
        # 上下文加载器
        self.context_loader = ContextLoader()
    
    def create_session(
        self,
        analysis_id: str,
        scene_id: int,
        shot_id: int
    ) -> ImageGenState:
        """
        创建新的图像生成会话
        
        Args:
            analysis_id: 分析记录UUID
            scene_id: 场景ID
            shot_id: 镜头ID
            
        Returns:
            初始化完成的会话状态
        """
        # 生成会话ID
        session_id = str(uuid.uuid4())
        
        # 创建基础状态
        state = ImageGenState(
            session_id=session_id,
            analysis_id=analysis_id,
            scene_id=scene_id,
            shot_id=shot_id,
        )
        
        # 加载分镜头上下文
        context = self.context_loader.load_shot_context(
            analysis_id=analysis_id,
            scene_id=scene_id,
            shot_id=shot_id
        )
        
        if "error" in context:
            state.errors.append(context["error"])
            state.messages.append(f"❌ 加载上下文失败: {context['error']}")
        else:
            # 填充上下文数据
            state.analysis_db_id = context.get("analysis_db_id", 0)
            state.shot_data = context.get("shot_data", {})
            state.scene_data = context.get("scene_data", {})
            state.characters_in_shot = context.get("characters_in_shot", [])
            state.character_reference_images = context.get("character_reference_images", {})
            state.has_image = context.get("has_image", False)
            state.current_image_url = context.get("current_image_url")
            state.current_image_path = context.get("current_image_path")
            state.base_image_prompt = context.get("base_image_prompt")
            
            # 加载风格锚点
            style_anchor = self.context_loader.get_style_anchor(analysis_id)
            if style_anchor:
                state.style_anchor = style_anchor
                state.style_prompt = style_anchor.get("style_prompt_en", "")
            
            state.messages.append(f"✅ 会话创建成功: {session_id}")
            state.messages.append(f"   镜头: {state.shot_data.get('shot_type', 'N/A')}")
            state.messages.append(f"   场景: {state.scene_data.get('scene_name', 'N/A')}")
            state.messages.append(f"   角色: {', '.join(state.characters_in_shot) or '无'}")
            state.messages.append(f"   当前图片: {'有' if state.has_image else '无'}")
        
        # 添加系统欢迎消息
        welcome_msg = self._generate_welcome_message(state)
        state.add_message("assistant", welcome_msg)
        
        # 缓存会话
        self._active_sessions[session_id] = state
        
        # 持久化
        if self.enable_persistence:
            self.save_session(state)
        
        return state
    
    def _generate_welcome_message(self, state: ImageGenState) -> str:
        """生成会话欢迎消息"""
        shot_data = state.shot_data
        scene_data = state.scene_data
        
        # 构建镜头信息摘要
        shot_info = []
        if shot_data.get("shot_type"):
            shot_info.append(f"景别: {shot_data['shot_type']}")
        if shot_data.get("camera_angle"):
            shot_info.append(f"视角: {shot_data['camera_angle']}")
        if shot_data.get("composition"):
            shot_info.append(f"构图: {shot_data['composition'][:100]}...")
        
        # 场景信息
        scene_info = []
        if scene_data.get("scene_name"):
            scene_info.append(f"场景: {scene_data['scene_name']}")
        if scene_data.get("atmosphere"):
            scene_info.append(f"氛围: {scene_data['atmosphere']}")
        
        # 构建消息
        parts = [
            f"📸 已加载镜头 #{state.shot_id}",
            "",
        ]
        
        if shot_info:
            parts.append("**镜头信息:**")
            parts.extend([f"- {info}" for info in shot_info])
            parts.append("")
        
        if scene_info:
            parts.append("**场景信息:**")
            parts.extend([f"- {info}" for info in scene_info])
            parts.append("")
        
        if state.characters_in_shot:
            parts.append(f"**出镜角色:** {', '.join(state.characters_in_shot)}")
            parts.append("")
        
        if state.has_image:
            parts.append("⚠️ 该镜头已有图片，可以进行修改或重新生成。")
        else:
            parts.append("💡 该镜头还没有图片，请告诉我您的生成需求。")
        
        return "\n".join(parts)
    
    def get_session(self, session_id: str) -> Optional[ImageGenState]:
        """
        获取现有会话
        
        Args:
            session_id: 会话ID
            
        Returns:
            会话状态，未找到返回 None
        """
        # 先从内存缓存查找
        if session_id in self._active_sessions:
            return self._active_sessions[session_id]
        
        # 从持久化存储加载
        if self.enable_persistence:
            state = self._load_session(session_id)
            if state:
                self._active_sessions[session_id] = state
                return state
        
        return None
    
    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        tool_calls: List[Dict] = None
    ) -> bool:
        """
        添加对话消息到历史
        
        Args:
            session_id: 会话ID
            role: 角色 ("user" / "assistant" / "system")
            content: 消息内容
            tool_calls: 工具调用信息（可选）
            
        Returns:
            是否添加成功
        """
        state = self.get_session(session_id)
        if not state:
            return False
        
        state.add_message(role, content, tool_calls)
        
        # 自动保存
        if self.enable_persistence:
            self.save_session(state)
        
        return True
    
    def save_session(self, state: ImageGenState) -> bool:
        """
        持久化会话状态
        
        Args:
            state: 会话状态
            
        Returns:
            是否保存成功
        """
        if not self.enable_persistence:
            return True
        
        try:
            session_file = self.storage_dir / f"{state.session_id}.json"
            with open(session_file, "w", encoding="utf-8") as f:
                json.dump(state.to_dict(), f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            state.errors.append(f"保存会话失败: {str(e)}")
            return False
    
    def _load_session(self, session_id: str) -> Optional[ImageGenState]:
        """
        从持久化存储加载会话
        
        Args:
            session_id: 会话ID
            
        Returns:
            会话状态，未找到返回 None
        """
        session_file = self.storage_dir / f"{session_id}.json"
        
        if not session_file.exists():
            return None
        
        try:
            with open(session_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            return ImageGenState.from_dict(data)
        except Exception:
            return None
    
    def delete_session(self, session_id: str) -> bool:
        """
        删除会话
        
        Args:
            session_id: 会话ID
            
        Returns:
            是否删除成功
        """
        # 从缓存删除
        if session_id in self._active_sessions:
            del self._active_sessions[session_id]
        
        # 删除持久化文件
        if self.enable_persistence:
            session_file = self.storage_dir / f"{session_id}.json"
            if session_file.exists():
                session_file.unlink()
        
        return True
    
    def list_sessions(
        self,
        analysis_id: Optional[str] = None,
        active_only: bool = True
    ) -> List[Dict[str, Any]]:
        """
        列出会话
        
        Args:
            analysis_id: 筛选指定分析记录的会话（可选）
            active_only: 是否只显示活跃会话
            
        Returns:
            会话摘要列表
        """
        sessions = []
        
        # 从持久化存储扫描
        if self.enable_persistence and self.storage_dir.exists():
            for session_file in self.storage_dir.glob("*.json"):
                try:
                    with open(session_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    
                    # 筛选
                    if analysis_id and data.get("analysis_id") != analysis_id:
                        continue
                    if active_only and not data.get("is_active", True):
                        continue
                    
                    sessions.append({
                        "session_id": data.get("session_id"),
                        "analysis_id": data.get("analysis_id"),
                        "scene_id": data.get("scene_id"),
                        "shot_id": data.get("shot_id"),
                        "has_image": data.get("has_image", False),
                        "conversation_count": len(data.get("conversation_history", [])),
                        "generation_count": len(data.get("generation_history", [])),
                        "created_at": data.get("created_at"),
                        "updated_at": data.get("updated_at"),
                    })
                except Exception:
                    continue
        
        # 按更新时间排序
        sessions.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
        
        return sessions
    
    def get_session_by_shot(
        self,
        analysis_id: str,
        shot_id: int
    ) -> Optional[ImageGenState]:
        """
        根据镜头获取现有会话
        
        如果该镜头已有活跃会话，则返回该会话。
        用于避免为同一镜头创建多个会话。
        
        Args:
            analysis_id: 分析记录UUID
            shot_id: 镜头ID
            
        Returns:
            现有会话状态，未找到返回 None
        """
        # 先查内存缓存
        for session in self._active_sessions.values():
            if session.analysis_id == analysis_id and session.shot_id == shot_id:
                if session.is_active:
                    return session
        
        # 查持久化存储
        sessions = self.list_sessions(analysis_id=analysis_id, active_only=True)
        for session_info in sessions:
            if session_info.get("shot_id") == shot_id:
                return self.get_session(session_info["session_id"])
        
        return None
    
    def refresh_shot_context(self, session_id: str) -> bool:
        """
        刷新会话的镜头上下文
        
        用于在外部更新了镜头数据后，同步到会话中。
        
        Args:
            session_id: 会话ID
            
        Returns:
            是否刷新成功
        """
        state = self.get_session(session_id)
        if not state:
            return False
        
        # 重新加载上下文
        context = self.context_loader.load_shot_context(
            analysis_id=state.analysis_id,
            scene_id=state.scene_id,
            shot_id=state.shot_id
        )
        
        if "error" in context:
            state.errors.append(f"刷新上下文失败: {context['error']}")
            return False
        
        # 更新状态
        state.shot_data = context.get("shot_data", {})
        state.scene_data = context.get("scene_data", {})
        state.characters_in_shot = context.get("characters_in_shot", [])
        state.character_reference_images = context.get("character_reference_images", {})
        state.has_image = context.get("has_image", False)
        state.current_image_url = context.get("current_image_url")
        state.current_image_path = context.get("current_image_path")
        state.base_image_prompt = context.get("base_image_prompt")
        state.updated_at = datetime.now()
        
        # 保存
        if self.enable_persistence:
            self.save_session(state)
        
        return True

