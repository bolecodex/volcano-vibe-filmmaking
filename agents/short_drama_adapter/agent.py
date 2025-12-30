"""
📱 ShortDramaAdapterAgent 主类

短剧适配 Agent 的核心实现
"""

from typing import Optional, Dict, Any

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.state import OutputManager
from .adapter import ShortDramaAdapter, ShortDramaAdapterState
from .prompts import AGENT_SYSTEM_PROMPT


class ShortDramaAdapterAgent:
    """
    短剧适配 Agent
    
    将标准剧本改编为短剧格式：
    - 微短剧：1-3分钟/集，强钩子结尾
    - 短视频切片：15-60秒独立片段
    - 有声剧：纯音频适配
    
    使用示例:
        agent = ShortDramaAdapterAgent(work_dir="/path/to/project")
        result = agent.process(target_duration=90)
    """
    
    def __init__(
        self,
        output_manager: Optional[OutputManager] = None,
        work_dir: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
        progress_callback: Optional[callable] = None
    ):
        self.verbose = verbose
        self.progress_callback = progress_callback
        
        # 处理输出管理器
        if output_manager:
            self.output_manager = output_manager
        else:
            self.output_manager = OutputManager(work_dir)
        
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
        
        # 创建适配器
        self.adapter = ShortDramaAdapter(
            output_manager=self.output_manager,
            progress_callback=progress_callback
        )
        self.adapter.set_llm(self.llm)
        
        self.messages: list = []
    
    def _log(self, message: str):
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    @traceable(name="ShortDramaAdapterAgent.process", run_type="chain")
    def process(
        self,
        target_duration: int = 90,
        target_episodes: Optional[int] = None,
        max_concurrency: int = 10
    ) -> Dict[str, Any]:
        """
        执行短剧适配
        
        Args:
            target_duration: 目标单集时长（秒），默认90秒
            target_episodes: 目标集数（可选，自动计算）
            max_concurrency: 最大并发数
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("📱 短剧适配 Agent 启动")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先运行剧本改编"
            }
        
        # 重置状态
        self.adapter.state = ShortDramaAdapterState()
        self.messages = []
        
        try:
            result = self.adapter.run_full_adaptation(
                target_duration=target_duration,
                target_episodes=target_episodes,
                max_concurrency=max_concurrency
            )
            
            if result.get("success"):
                summary = result.get("summary", {})
                self._log(f"\n✅ 短剧适配完成")
                self._log(f"   - 规划集数: {summary.get('episodes_planned', 0)}")
                self._log(f"   - 改编集数: {summary.get('episodes_adapted', 0)}")
                self._log(f"   - 总时长: {summary.get('total_duration', 0)} 秒")
                self._log(f"   - 切片数量: {summary.get('video_clips_count', 0)}")
                
                # 钩子分布
                hook_dist = summary.get("hook_distribution", {})
                if hook_dist:
                    self._log(f"\n📊 钩子分布:")
                    for hook_type, count in hook_dist.items():
                        self._log(f"   - {hook_type}: {count}")
            
            self._log("\n" + "=" * 60)
            
            return result
            
        except Exception as e:
            self._log(f"❌ 处理失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def plan_only(
        self,
        target_duration: int = 90,
        target_episodes: Optional[int] = None
    ) -> Dict[str, Any]:
        """仅规划集数，不进行详细改编"""
        self.adapter.load_screenplay()
        self.adapter.load_viral_moments()
        return self.adapter.plan_episodes(target_duration, target_episodes)
    
    def get_short_episodes(self) -> list:
        """获取所有短剧集"""
        return [ep.to_dict() for ep in self.adapter.state.short_episodes]
    
    def get_video_clips(self) -> list:
        """获取所有短视频切片"""
        return [clip.to_dict() for clip in self.adapter.state.video_clips]
    
    def get_episode(self, episode_number: int) -> Optional[Dict]:
        """获取指定集"""
        for ep in self.adapter.state.short_episodes:
            if ep.episode_number == episode_number:
                return ep.to_dict()
        return None
    
    def get_hooks_by_type(self, hook_type: str) -> list:
        """按类型获取钩子"""
        return [
            {
                "episode": ep.episode_number,
                "title": ep.title,
                "hook": ep.ending_hook
            }
            for ep in self.adapter.state.short_episodes
            if ep.ending_hook.get("type") == hook_type
        ]
    
    def get_summary(self) -> Dict[str, Any]:
        """获取摘要"""
        return self.adapter.state.get_summary()


def create_short_drama_adapter(
    work_dir: str,
    model: Optional[str] = None,
    verbose: bool = True
) -> ShortDramaAdapterAgent:
    """创建短剧适配 Agent"""
    return ShortDramaAdapterAgent(
        work_dir=work_dir,
        model=model,
        verbose=verbose
    )
