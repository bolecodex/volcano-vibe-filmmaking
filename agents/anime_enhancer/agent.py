"""
✨ AnimeEnhancerAgent 主类

动漫特效增强 Agent 的核心实现
"""

from typing import Optional, Dict, Any

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.state import OutputManager
from .enhancer import AnimeEffectEnhancer, AnimeEnhancerState
from .prompts import AGENT_SYSTEM_PROMPT


class AnimeEnhancerAgent:
    """
    动漫特效增强 Agent
    
    为分镜脚本添加动漫特有的视觉表现：
    - 漫画符号：速度线、集中线、汗滴等
    - 变形表现：Q版、夸张表情
    - 战斗特效：能量波、剑气、爆炸
    - 情绪特效：花瓣、光效、色调
    - 分屏技法：多格分屏、时间分割
    - 定格强调：静止画面+文字/音效
    
    使用示例:
        agent = AnimeEnhancerAgent(work_dir="/path/to/project")
        result = agent.process()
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
        
        # 创建增强器
        self.enhancer = AnimeEffectEnhancer(
            output_manager=self.output_manager,
            progress_callback=progress_callback
        )
        self.enhancer.set_llm(self.llm)
        
        self.messages: list = []
    
    def _log(self, message: str):
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    @traceable(name="AnimeEnhancerAgent.process", run_type="chain")
    def process(
        self,
        use_llm: bool = True,
        max_concurrency: int = 10
    ) -> Dict[str, Any]:
        """
        执行动漫特效增强
        
        Args:
            use_llm: 是否使用LLM进行智能增强（False则使用规则快速增强）
            max_concurrency: 最大并发数
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("✨ 动漫特效增强 Agent 启动")
        self._log(f"   模式: {'LLM智能增强' if use_llm else '规则快速增强'}")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先运行分镜设计"
            }
        
        # 重置状态
        self.enhancer.state = AnimeEnhancerState()
        self.messages = []
        
        try:
            result = self.enhancer.run_full_enhancement(
                use_llm=use_llm,
                max_concurrency=max_concurrency
            )
            
            if result.get("success"):
                summary = result.get("summary", {})
                self._log(f"\n✅ 动漫特效增强完成")
                self._log(f"   - 处理场景: {summary.get('scenes_processed', 0)}")
                self._log(f"   - 增强帧数: {summary.get('frames_enhanced', 0)}")
                self._log(f"   - 添加特效: {summary.get('total_effects_added', 0)}")
                
                # 特效统计
                effect_stats = summary.get("effect_stats", {})
                if effect_stats:
                    self._log(f"\n📊 特效类型分布:")
                    for effect_type, count in effect_stats.items():
                        self._log(f"   - {effect_type}: {count}")
            
            self._log("\n" + "=" * 60)
            
            return result
            
        except Exception as e:
            self._log(f"❌ 处理失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def process_quick(self) -> Dict[str, Any]:
        """快速增强（基于规则，不调用LLM）"""
        return self.process(use_llm=False)
    
    def enhance_scene(self, episode_number: int, scene_number: int) -> Dict[str, Any]:
        """增强单个场景"""
        if not self.enhancer._storyboard_cache:
            self.enhancer.load_storyboard()
        return self.enhancer.enhance_scene(episode_number, scene_number)
    
    def get_enhanced_scenes(self) -> Dict:
        """获取所有增强后的场景"""
        return {
            scene_id: [f.to_dict() for f in frames]
            for scene_id, frames in self.enhancer.state.enhanced_scenes.items()
        }
    
    def get_enhanced_scene(self, scene_id: str) -> Optional[list]:
        """获取指定场景的增强数据"""
        frames = self.enhancer.state.enhanced_scenes.get(scene_id)
        if frames:
            return [f.to_dict() for f in frames]
        return None
    
    def get_effect_stats(self) -> Dict[str, int]:
        """获取特效统计"""
        return self.enhancer.state.effect_stats
    
    def get_summary(self) -> Dict[str, Any]:
        """获取摘要"""
        return self.enhancer.state.get_summary()


def create_anime_enhancer(
    work_dir: str,
    model: Optional[str] = None,
    verbose: bool = True
) -> AnimeEnhancerAgent:
    """创建动漫特效增强 Agent"""
    return AnimeEnhancerAgent(
        work_dir=work_dir,
        model=model,
        verbose=verbose
    )
