"""
🔥 爆点识别 Agent

识别小说中适合影视化的"爆点"场景：
- 名场面：适合做短视频切片的高光时刻
- 金句：可传播的台词
- CP互动：磕糖/虐心场景
- 反转：出人意料的剧情转折
- 情绪高潮：泪点/燃点/笑点
"""

from .agent import ViralDetectorAgent
from .detector import ViralMomentDetector

__all__ = ["ViralDetectorAgent", "ViralMomentDetector"]
