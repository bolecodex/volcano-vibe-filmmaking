"""
📱 短剧适配 Agent

将标准剧本改编为短剧格式：
- 微短剧：1-3分钟/集，强钩子结尾
- 短视频切片：15-60秒独立片段
- 有声剧：纯音频适配
"""

from .agent import ShortDramaAdapterAgent
from .adapter import ShortDramaAdapter

__all__ = ["ShortDramaAdapterAgent", "ShortDramaAdapter"]
