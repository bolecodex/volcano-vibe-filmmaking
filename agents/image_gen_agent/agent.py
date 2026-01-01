"""
🎨 ImageGenAgent 主类

图像生成 DeepAgent 的核心实现：
- 支持多轮对话的交互式图像生成
- 智能决策文生图/图生图模式
- 根据分镜头数据生成图片
"""

from pathlib import Path
from typing import Optional, Dict, Any, Generator, List
from datetime import datetime

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from .state import ImageGenState
from .session import SessionManager
from .context_loader import ContextLoader
from .tools import create_agent_tools, set_agent, set_current_session, IMAGE_GEN_TOOLS
from .prompts import AGENT_SYSTEM_PROMPT


class ImageGenAgent:
    """
    图像生成 DeepAgent
    
    支持多轮对话的交互式图像生成助手。
    根据用户要求和分镜头数据，智能决策生图/改图。
    
    核心功能：
    - 根据 analysis_id + scene_id + shot_id 加载分镜头上下文
    - 多轮对话，持续优化图像
    - 智能决策：文生图 vs 图生图
    - 自动提取角色参考图（文生图时）
    - 使用当前图片作为参考（图生图时）
    - LLM 驱动的提示词生成与优化
    
    使用示例:
        # 创建 Agent
        agent = ImageGenAgent()
        
        # 启动会话
        session = agent.start_session(
            analysis_id="xxx-xxx", 
            scene_id=1, 
            shot_id=3
        )
        
        # 多轮对话
        response = agent.chat(session.session_id, "生成这个镜头的图片")
        response = agent.chat(session.session_id, "把光线调暗一些")
        response = agent.chat(session.session_id, "角色的表情更凶狠一点")
    """
    
    def __init__(
        self,
        output_dir: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        session_storage_dir: Optional[str] = None,
        verbose: bool = True
    ):
        """
        初始化图像生成 Agent
        
        Args:
            output_dir: 输出目录（图片保存位置）
            model: 模型名称（可选）
            llm_config: LLM 配置（可选）
            session_storage_dir: 会话存储目录（可选）
            verbose: 是否输出详细日志
        """
        self.verbose = verbose
        
        # 输出目录
        if output_dir:
            self.output_dir = Path(output_dir)
        else:
            self.output_dir = Path(__file__).parent.parent.parent / "output"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建 LLM
        if llm_config:
            if model:
                llm_config.model = model
            self.llm = llm_config.create_llm()
        elif model:
            config = get_llm_config()
            config.model = model
            self.llm = config.create_llm()
        else:
            self.llm = create_llm()
        
        # 创建会话管理器
        self.session_manager = SessionManager(
            storage_dir=session_storage_dir,
            enable_persistence=True
        )
        
        # 创建上下文加载器
        self.context_loader = ContextLoader()
        
        # 设置全局 agent
        set_agent(self)
        
        # 消息日志
        self.messages: List[str] = []
        
        # DeepAgent 实例
        self.agent = None
        self._create_agent()
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    def _create_agent(self) -> bool:
        """创建 DeepAgent"""
        try:
            from deepagents import create_deep_agent
            from deepagents.backends import FilesystemBackend
            
            # 创建工具
            tools = create_agent_tools(self)
            
            # 配置后端
            backend = FilesystemBackend(root_dir=str(self.output_dir))
            
            # 创建 agent
            self.agent = create_deep_agent(
                model=self.llm,
                tools=tools,
                system_prompt=AGENT_SYSTEM_PROMPT,
                backend=backend
            )
            
            self._log("✅ DeepAgent 创建成功")
            return True
            
        except ImportError:
            self._log("⚠️ deepagents 未安装，将使用简单对话模式")
            self.agent = None
            return False
    
    # ========================================================================
    # 会话管理
    # ========================================================================
    
    @traceable(name="ImageGenAgent.start_session", run_type="chain")
    def start_session(
        self,
        analysis_id: str,
        scene_id: int,
        shot_id: int
    ) -> ImageGenState:
        """
        启动新的图像生成会话
        
        Args:
            analysis_id: 分析记录UUID
            scene_id: 场景ID
            shot_id: 镜头ID
            
        Returns:
            初始化完成的会话状态
        """
        self._log("\n" + "=" * 60)
        self._log("🎨 图像生成 Agent 启动")
        self._log("=" * 60)
        
        # 检查是否已有该镜头的会话
        existing_session = self.session_manager.get_session_by_shot(
            analysis_id=analysis_id,
            shot_id=shot_id
        )
        
        if existing_session:
            self._log(f"📎 找到现有会话: {existing_session.session_id}")
            set_current_session(existing_session.session_id)
            return existing_session
        
        # 创建新会话
        state = self.session_manager.create_session(
            analysis_id=analysis_id,
            scene_id=scene_id,
            shot_id=shot_id
        )
        
        self._log(f"✅ 会话创建成功: {state.session_id}")
        self._log(f"   镜头ID: {shot_id}")
        self._log(f"   场景: {state.scene_data.get('scene_name', 'N/A')}")
        self._log(f"   角色: {', '.join(state.characters_in_shot) or '无'}")
        self._log(f"   当前图片: {'有' if state.has_image else '无'}")
        
        # 设置当前会话
        set_current_session(state.session_id)
        
        return state
    
    def get_session(self, session_id: str) -> Optional[ImageGenState]:
        """
        获取现有会话
        
        Args:
            session_id: 会话ID
            
        Returns:
            会话状态，未找到返回 None
        """
        state = self.session_manager.get_session(session_id)
        if state:
            set_current_session(session_id)
        return state
    
    # ========================================================================
    # 多轮对话
    # ========================================================================
    
    @traceable(name="ImageGenAgent.chat", run_type="chain")
    def chat(
        self,
        session_id: str,
        user_message: str
    ) -> Dict[str, Any]:
        """
        处理用户消息（多轮对话核心）
        
        Agent 会根据：
        1. 用户消息内容
        2. 当前分镜头上下文
        3. 对话历史
        4. 当前图片状态
        
        自主决策调用哪些工具，执行相应操作。
        
        Args:
            session_id: 会话ID
            user_message: 用户消息
            
        Returns:
            对话结果，包含:
            - success: 是否成功
            - response: 助手回复
            - generated_image: 生成的图片URL（如有）
            - mode: 使用的生成模式（如有）
        """
        # 获取会话
        state = self.session_manager.get_session(session_id)
        if not state:
            return {
                "success": False,
                "error": f"会话不存在: {session_id}"
            }
        
        # 设置当前会话
        set_current_session(session_id)
        
        # 添加用户消息到历史
        state.add_message("user", user_message)
        
        self._log(f"\n👤 用户: {user_message}")
        
        # 如果 DeepAgent 可用，使用 Agent 模式
        if self.agent:
            return self._chat_with_agent(state, user_message)
        else:
            return self._chat_simple(state, user_message)
    
    def _chat_with_agent(
        self,
        state: ImageGenState,
        user_message: str
    ) -> Dict[str, Any]:
        """使用 DeepAgent 处理对话"""
        from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
        
        # 构建上下文消息
        context_msg = self._build_context_message(state)
        
        # 构建完整的消息序列
        messages = []
        
        # 添加上下文（作为系统消息的补充）
        messages.append(SystemMessage(content=context_msg))
        
        # 添加对话历史（最近 10 轮）
        recent_history = state.conversation_history[-20:]  # 用户+助手各10轮
        for msg in recent_history:
            if msg.role == "user":
                messages.append(HumanMessage(content=msg.content))
            elif msg.role == "assistant":
                messages.append(AIMessage(content=msg.content))
        
        # 如果最后一条不是用户消息，添加当前用户消息
        if not messages or not isinstance(messages[-1], HumanMessage):
            messages.append(HumanMessage(content=user_message))
        
        try:
            # 调用 Agent
            result = self.agent.invoke({"messages": messages})
            
            # 提取助手回复
            assistant_response = self._extract_response(result)
            
            # 获取最后生成的图片（如有）
            last_gen = state.get_last_generation()
            generated_image = last_gen.image_url if last_gen else None
            generated_image_path = last_gen.image_path if last_gen else None
            mode = last_gen.mode.value if last_gen else None
            
            # 添加到对话历史（包含图片信息）
            state.add_message(
                "assistant", 
                assistant_response,
                image_url=state.current_image_url,
                image_path=state.current_image_path
            )
            
            # 保存会话
            self.session_manager.save_session(state)
            
            self._log(f"🤖 助手: {assistant_response[:200]}...")
            
            return {
                "success": True,
                "response": assistant_response,
                "generated_image": state.current_image_url,
                "mode": mode,
                "session_id": state.session_id,
            }
            
        except Exception as e:
            error_msg = f"对话处理失败: {str(e)}"
            self._log(f"❌ {error_msg}")
            state.errors.append(error_msg)
            
            return {
                "success": False,
                "error": error_msg,
                "session_id": state.session_id,
            }
    
    def _chat_simple(
        self,
        state: ImageGenState,
        user_message: str
    ) -> Dict[str, Any]:
        """简单对话模式（无 DeepAgent）"""
        from langchain_core.messages import HumanMessage, SystemMessage
        
        # 构建提示
        context = self._build_context_message(state)
        
        system_prompt = f"""{AGENT_SYSTEM_PROMPT}

## 当前上下文
{context}

## 对话历史
"""
        for msg in state.conversation_history[-10:]:
            system_prompt += f"\n{msg.role}: {msg.content}"
        
        # 调用 LLM
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message)
        ]
        
        try:
            response = self.llm.invoke(messages)
            assistant_response = response.content
            
            # 解析响应，检测是否需要执行工具
            result = self._parse_and_execute(state, user_message, assistant_response)
            
            # 添加到对话历史（包含图片信息）
            state.add_message(
                "assistant", 
                result.get("response", assistant_response),
                image_url=state.current_image_url,
                image_path=state.current_image_path
            )
            
            # 保存会话
            self.session_manager.save_session(state)
            
            return {
                "success": True,
                "response": result.get("response", assistant_response),
                "generated_image": state.current_image_url,
                "mode": result.get("mode"),
                "session_id": state.session_id,
            }
            
        except Exception as e:
            error_msg = f"对话处理失败: {str(e)}"
            state.errors.append(error_msg)
            return {
                "success": False,
                "error": error_msg,
                "session_id": state.session_id,
            }
    
    def _build_context_message(self, state: ImageGenState) -> str:
        """构建上下文消息"""
        parts = [
            "## 当前镜头上下文",
            "",
            f"**会话ID**: {state.session_id}",
            f"**镜头ID**: {state.shot_id}",
            f"**场景**: {state.scene_data.get('scene_name', 'N/A')}",
            f"**景别**: {state.shot_data.get('shot_type', 'N/A')}",
            f"**视角**: {state.shot_data.get('camera_angle', 'N/A')}",
            f"**构图**: {state.shot_data.get('composition', 'N/A')[:100]}...",
            "",
            f"**出镜角色**: {', '.join(state.characters_in_shot) or '无'}",
            f"**角色参考图**: {len([v for v in state.character_reference_images.values() if v])} 张可用",
            "",
            f"**当前图片状态**: {'有图片' if state.has_image else '无图片'}",
        ]
        
        if state.has_image:
            parts.append(f"**当前图片URL**: {state.current_image_url}")
        
        if state.base_image_prompt:
            parts.append(f"\n**基础提示词**: {state.base_image_prompt[:200]}...")
        
        if state.style_prompt:
            parts.append(f"\n**风格提示词**: {state.style_prompt[:100]}...")
        
        parts.append(f"\n**已生成图片数**: {len(state.generation_history)}")
        
        return "\n".join(parts)
    
    def _extract_response(self, result: Any) -> str:
        """从 Agent 结果中提取回复"""
        if isinstance(result, dict):
            messages = result.get("messages", [])
            if messages:
                last_msg = messages[-1]
                if hasattr(last_msg, "content"):
                    return last_msg.content
                return str(last_msg)
            return str(result)
        return str(result)
    
    def _parse_and_execute(
        self,
        state: ImageGenState,
        user_message: str,
        llm_response: str
    ) -> Dict[str, Any]:
        """解析 LLM 响应并执行相应操作（简单模式）"""
        from .tools import (
            generate_image_prompt,
            text_to_image,
            image_to_image,
            save_generated_image,
            get_character_reference_images,
        )
        
        # 简单的意图检测
        user_lower = user_message.lower()
        
        generate_keywords = ["生成", "创建", "画", "绘制", "generate", "create"]
        modify_keywords = ["改", "调整", "修改", "优化", "更", "modify", "adjust"]
        
        should_generate = any(kw in user_lower for kw in generate_keywords)
        should_modify = any(kw in user_lower for kw in modify_keywords)
        
        result = {"response": llm_response}
        
        try:
            if should_generate and not state.has_image:
                # 文生图流程
                self._log("🎨 执行文生图...")
                
                # 生成提示词
                prompt_result = generate_image_prompt.invoke({
                    "user_requirements": user_message
                })
                
                if prompt_result.get("success"):
                    prompt = prompt_result["prompt"]
                    
                    # 生成图片
                    gen_result = text_to_image.invoke({
                        "prompt": prompt,
                        "use_character_reference": True
                    })
                    
                    if gen_result.get("success"):
                        # 保存图片
                        save_result = save_generated_image.invoke({
                            "image_url": gen_result["image_url"]
                        })
                        
                        result["response"] = f"✅ 图片已生成并保存！\n\n使用的提示词：{prompt[:100]}...\n\n您对这张图片满意吗？"
                        result["mode"] = "text_to_image"
                        result["image_url"] = gen_result["image_url"]
                    else:
                        result["response"] = f"❌ 图片生成失败：{gen_result.get('error')}"
                        
            elif should_modify and state.has_image:
                # 图生图流程
                self._log("🎨 执行图生图...")
                
                # 优化提示词
                from .tools import refine_prompt
                
                prompt_result = refine_prompt.invoke({
                    "modification_request": user_message
                })
                
                if prompt_result.get("success"):
                    prompt = prompt_result["prompt"]
                    
                    # 图生图
                    gen_result = image_to_image.invoke({
                        "prompt": prompt
                    })
                    
                    if gen_result.get("success"):
                        # 保存图片
                        save_result = save_generated_image.invoke({
                            "image_url": gen_result["image_url"]
                        })
                        
                        result["response"] = f"✅ 图片已修改并保存！\n\n{user_message}\n\n还需要其他调整吗？"
                        result["mode"] = "image_to_image"
                        result["image_url"] = gen_result["image_url"]
                    else:
                        result["response"] = f"❌ 图片修改失败：{gen_result.get('error')}"
                        
        except Exception as e:
            self._log(f"❌ 执行失败: {str(e)}")
            result["response"] += f"\n\n⚠️ 执行操作时出错: {str(e)}"
        
        return result
    
    # ========================================================================
    # 流式对话
    # ========================================================================
    
    def stream_chat(
        self,
        session_id: str,
        user_message: str
    ) -> Generator[Dict[str, Any], None, None]:
        """
        流式处理对话（支持实时反馈）
        
        Args:
            session_id: 会话ID
            user_message: 用户消息
            
        Yields:
            对话过程中的更新
        """
        state = self.session_manager.get_session(session_id)
        if not state:
            yield {"error": f"会话不存在: {session_id}"}
            return
        
        set_current_session(session_id)
        state.add_message("user", user_message)
        
        if not self.agent:
            # 非流式回退
            result = self._chat_simple(state, user_message)
            yield result
            return
        
        from langchain_core.messages import HumanMessage, SystemMessage
        
        context = self._build_context_message(state)
        messages = [
            SystemMessage(content=context),
            HumanMessage(content=user_message)
        ]
        
        try:
            full_response = ""
            for chunk in self.agent.stream({"messages": messages}, stream_mode="updates"):
                yield {"type": "chunk", "data": chunk}
                
                # 累积响应
                if hasattr(chunk, "content"):
                    full_response += chunk.content
            
            # 添加到历史（包含图片信息）
            state.add_message(
                "assistant", 
                full_response,
                image_url=state.current_image_url,
                image_path=state.current_image_path
            )
            self.session_manager.save_session(state)
            
            yield {
                "type": "complete",
                "response": full_response,
                "generated_image": state.current_image_url,
            }
            
        except Exception as e:
            yield {"type": "error", "error": str(e)}
    
    # ========================================================================
    # 便捷方法
    # ========================================================================
    
    def get_state(self, session_id: str) -> Optional[ImageGenState]:
        """获取会话状态"""
        return self.session_manager.get_session(session_id)
    
    def get_summary(self, session_id: str) -> Optional[Dict[str, Any]]:
        """获取会话摘要"""
        state = self.session_manager.get_session(session_id)
        if state:
            return state.get_summary()
        return None
    
    def list_sessions(self, analysis_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """列出会话"""
        return self.session_manager.list_sessions(analysis_id=analysis_id)
    
    def delete_session(self, session_id: str) -> bool:
        """删除会话"""
        return self.session_manager.delete_session(session_id)
    
    def refresh_context(self, session_id: str) -> bool:
        """刷新会话上下文"""
        return self.session_manager.refresh_shot_context(session_id)


# ============================================================================
# 便捷函数
# ============================================================================

def create_image_gen_agent(
    output_dir: Optional[str] = None,
    model: Optional[str] = None,
    verbose: bool = True
) -> ImageGenAgent:
    """
    创建图像生成 Agent 的便捷函数
    
    Args:
        output_dir: 输出目录
        model: 模型名称
        verbose: 是否输出日志
        
    Returns:
        ImageGenAgent 实例
    """
    return ImageGenAgent(
        output_dir=output_dir,
        model=model,
        verbose=verbose
    )


def quick_generate(
    analysis_id: str,
    scene_id: int,
    shot_id: int,
    user_request: str = "生成这个镜头的图片"
) -> Dict[str, Any]:
    """
    快速生成图片的便捷函数
    
    Args:
        analysis_id: 分析记录UUID
        scene_id: 场景ID
        shot_id: 镜头ID
        user_request: 用户请求
        
    Returns:
        生成结果
    """
    agent = ImageGenAgent(verbose=False)
    session = agent.start_session(analysis_id, scene_id, shot_id)
    return agent.chat(session.session_id, user_request)

