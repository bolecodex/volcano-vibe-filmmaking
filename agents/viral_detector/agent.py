"""
🔥 ViralDetectorAgent 主类

爆点识别 Agent 的核心实现
"""

from typing import Optional, Dict, Any

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.state import OutputManager
from .detector import ViralMomentDetector, ViralDetectorState
from .prompts import AGENT_SYSTEM_PROMPT


class ViralDetectorAgent:
    """
    爆点识别 Agent
    
    识别小说中适合影视化的"爆点"场景：
    - 名场面：适合做短视频切片的高光时刻
    - 金句：可传播的台词
    - CP互动：磕糖/虐心场景
    - 反转：出人意料的剧情转折
    - 情绪高潮：泪点/燃点/笑点/爽点
    
    使用示例:
        agent = ViralDetectorAgent(work_dir="/path/to/project")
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
        
        # 创建检测器
        self.detector = ViralMomentDetector(
            output_manager=self.output_manager,
            progress_callback=progress_callback
        )
        self.detector.set_llm(self.llm)
        
        self.messages: list = []
    
    def _log(self, message: str):
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    @traceable(name="ViralDetectorAgent.process", run_type="chain")
    def process(self, max_concurrency: int = 20) -> Dict[str, Any]:
        """
        执行爆点识别
        
        Args:
            max_concurrency: 最大并发数
            
        Returns:
            处理结果
        """
        self._log("\n" + "=" * 60)
        self._log("🔥 爆点识别 Agent 启动")
        self._log("=" * 60)
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            return {
                "success": False,
                "error": "项目未初始化，请先运行章节分割"
            }
        
        # 重置状态
        self.detector.state = ViralDetectorState()
        self.messages = []
        
        try:
            result = self.detector.run_full_detection(max_concurrency)
            
            if result.get("success"):
                summary = result.get("summary", {})
                self._log(f"\n✅ 爆点识别完成")
                self._log(f"   - 扫描章节: {summary.get('chapters_scanned', 0)}")
                self._log(f"   - 发现爆点: {summary.get('total_moments', 0)}")
                self._log(f"   - 最高评分: {summary.get('top_score', 0):.1f}")
                
                # 输出排名
                rankings = result.get("rankings", {})
                if rankings:
                    self._log(f"\n📊 爆点排名:")
                    if rankings.get("top_iconic_scenes"):
                        self._log(f"   - TOP 名场面: {len(rankings['top_iconic_scenes'])} 个")
                    if rankings.get("top_quotable_lines"):
                        self._log(f"   - TOP 金句: {len(rankings['top_quotable_lines'])} 条")
                    if rankings.get("top_ship_moments"):
                        self._log(f"   - TOP CP场景: {len(rankings['top_ship_moments'])} 个")
            
            self._log("\n" + "=" * 60)
            
            return result
            
        except Exception as e:
            self._log(f"❌ 处理失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def get_top_moments(self, top_n: int = 10) -> list:
        """获取评分最高的爆点"""
        moments = sorted(
            self.detector.state.all_moments,
            key=lambda m: m.scores.get("total", 0),
            reverse=True
        )
        return [m.to_dict() for m in moments[:top_n]]
    
    def get_moments_by_type(self, moment_type: str) -> list:
        """按类型获取爆点"""
        return [
            m.to_dict() for m in self.detector.state.all_moments
            if m.type == moment_type
        ]
    
    def get_quotable_lines(self) -> list:
        """获取所有金句"""
        lines = []
        for m in self.detector.state.all_moments:
            for line in m.quotable_lines:
                lines.append({
                    "line": line,
                    "chapter_id": m.chapter_id,
                    "characters": m.characters_involved
                })
        return lines
    
    def get_cp_moments(self) -> list:
        """获取所有CP互动场景"""
        return [
            m.to_dict() for m in self.detector.state.all_moments
            if m.type == "ship_moment" or m.cp_pair
        ]
    
    def enhance_moment(self, moment_id: str) -> Dict[str, Any]:
        """为指定爆点生成强化建议"""
        return self.detector.enhance_moment(moment_id)
    
    def get_summary(self) -> Dict[str, Any]:
        """获取摘要"""
        return self.detector.state.get_summary()
    
    def get_rankings(self) -> Dict[str, Any]:
        """获取排名数据"""
        return self.detector.state.rankings


def create_viral_detector(
    work_dir: str,
    model: Optional[str] = None,
    verbose: bool = True
) -> ViralDetectorAgent:
    """创建爆点识别 Agent"""
    return ViralDetectorAgent(
        work_dir=work_dir,
        model=model,
        verbose=verbose
    )
