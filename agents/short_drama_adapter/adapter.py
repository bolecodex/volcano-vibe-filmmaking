"""
📱 短剧适配器

核心实现：将标准剧本改编为短剧格式
"""

import json
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, as_completed

from langsmith import traceable

from .prompts import (
    SHORT_DRAMA_PLANNING_PROMPT,
    SHORT_EPISODE_ADAPTATION_PROMPT,
    VIDEO_CLIP_PLANNING_PROMPT,
    AUDIO_DRAMA_ADAPTATION_PROMPT,
    HOOK_ENHANCEMENT_PROMPT
)


@dataclass
class ShortEpisode:
    """短剧单集数据结构"""
    episode_number: int
    title: str
    duration: int  # 秒
    original_scenes: List[int] = field(default_factory=list)
    original_episode: int = 0
    opening_hook: str = ""
    main_conflict: str = ""
    emotional_peak: str = ""
    ending_hook: Dict = field(default_factory=dict)
    viral_moments_included: List[str] = field(default_factory=list)
    quotable_lines: List[str] = field(default_factory=list)
    structure: Dict = field(default_factory=dict)
    dialogue_list: List[Dict] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "episode_number": self.episode_number,
            "title": self.title,
            "duration": self.duration,
            "original_scenes": self.original_scenes,
            "original_episode": self.original_episode,
            "opening_hook": self.opening_hook,
            "main_conflict": self.main_conflict,
            "emotional_peak": self.emotional_peak,
            "ending_hook": self.ending_hook,
            "viral_moments_included": self.viral_moments_included,
            "quotable_lines": self.quotable_lines,
            "structure": self.structure,
            "dialogue_list": self.dialogue_list
        }


@dataclass
class VideoClip:
    """短视频切片数据结构"""
    clip_id: str
    type: str  # 名场面/金句/CP/搞笑/燃向/泪点
    title: str
    source_episode: int
    source_scenes: List[int] = field(default_factory=list)
    duration: int = 30
    hook_point: str = ""
    key_dialogue: List[str] = field(default_factory=list)
    hashtags: List[str] = field(default_factory=list)
    viral_potential: float = 0
    
    def to_dict(self) -> Dict:
        return {
            "clip_id": self.clip_id,
            "type": self.type,
            "title": self.title,
            "source_episode": self.source_episode,
            "source_scenes": self.source_scenes,
            "duration": self.duration,
            "hook_point": self.hook_point,
            "key_dialogue": self.key_dialogue,
            "hashtags": self.hashtags,
            "viral_potential": self.viral_potential
        }


@dataclass
class ShortDramaAdapterState:
    """短剧适配器状态"""
    target_duration: int = 90  # 目标单集时长（秒）
    episodes_planned: int = 0
    episodes_adapted: int = 0
    short_episodes: List[ShortEpisode] = field(default_factory=list)
    video_clips: List[VideoClip] = field(default_factory=list)
    hook_distribution: Dict[str, int] = field(default_factory=dict)
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    def get_summary(self) -> Dict:
        return {
            "target_duration": self.target_duration,
            "episodes_planned": self.episodes_planned,
            "episodes_adapted": self.episodes_adapted,
            "total_duration": sum(ep.duration for ep in self.short_episodes),
            "video_clips_count": len(self.video_clips),
            "hook_distribution": self.hook_distribution
        }


class ShortDramaAdapter:
    """短剧适配器"""
    
    def __init__(
        self,
        output_manager=None,
        progress_callback=None
    ):
        self.output_manager = output_manager
        self.progress_callback = progress_callback
        self.state = ShortDramaAdapterState()
        self.llm = None
        
        # 缓存
        self._screenplay_cache = None
        self._viral_moments_cache = None
    
    def set_llm(self, llm):
        """设置 LLM"""
        self.llm = llm
    
    def set_progress_callback(self, callback):
        """设置进度回调"""
        self.progress_callback = callback
    
    def _report_progress(self, progress: int, message: str):
        """报告进度"""
        if self.progress_callback:
            self.progress_callback({"progress": progress, "message": message})
        self.state.messages.append(message)
    
    def _parse_json_response(self, response_text: str) -> Dict:
        """解析 LLM 返回的 JSON"""
        try:
            return json.loads(response_text)
        except json.JSONDecodeError:
            import re
            json_match = re.search(r'```json\s*(.*?)\s*```', response_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(1))
            start = response_text.find('{')
            end = response_text.rfind('}') + 1
            if start != -1 and end > start:
                return json.loads(response_text[start:end])
            raise
    
    # ========================================================================
    # 数据加载
    # ========================================================================
    
    def load_screenplay(self) -> Dict[str, Any]:
        """加载剧本数据"""
        if not self.output_manager:
            return {"error": "未设置 output_manager"}
        
        from core.state import ArtifactType
        
        screenplay_data = self.output_manager.load_artifact(ArtifactType.SCREENPLAY)
        if not screenplay_data:
            return {"error": "未找到剧本数据，请先运行剧本改编"}
        
        self._screenplay_cache = screenplay_data
        
        episodes = screenplay_data.get("episodes", [])
        total_scenes = sum(len(ep.get("scenes", [])) for ep in episodes)
        total_duration = sum(
            sum(s.get("estimated_duration", 0) for s in ep.get("scenes", []))
            for ep in episodes
        )
        
        return {
            "original_episodes": len(episodes),
            "total_scenes": total_scenes,
            "total_duration": total_duration
        }
    
    def load_viral_moments(self) -> Dict[str, Any]:
        """加载爆点数据"""
        if not self.output_manager:
            return {"error": "未设置 output_manager"}
        
        from core.state import ArtifactType
        
        viral_data = self.output_manager.load_artifact(ArtifactType.VIRAL_MOMENTS)
        if viral_data:
            self._viral_moments_cache = viral_data
            return {"moments_count": len(viral_data.get("all_moments", []))}
        
        return {"moments_count": 0}
    
    def _get_viral_summary(self) -> str:
        """获取爆点摘要"""
        if not self._viral_moments_cache:
            return "无爆点数据"
        
        moments = self._viral_moments_cache.get("all_moments", [])
        summary = self._viral_moments_cache.get("summary", {})
        
        lines = [
            f"总爆点数: {summary.get('total_moments', len(moments))}",
            f"类型分布: {summary.get('moments_by_type', {})}",
        ]
        
        # TOP 爆点
        rankings = self._viral_moments_cache.get("rankings", {})
        if rankings.get("top_iconic_scenes"):
            lines.append(f"TOP 名场面: {len(rankings['top_iconic_scenes'])} 个")
        if rankings.get("top_cliffhangers"):
            lines.append(f"TOP 钩子: {len(rankings['top_cliffhangers'])} 个")
        
        return "\n".join(lines)
    
    # ========================================================================
    # 短剧规划
    # ========================================================================
    
    @traceable(name="ShortDramaAdapter.plan_episodes", run_type="llm")
    def plan_episodes(
        self,
        target_duration: int = 90,
        target_episodes: Optional[int] = None
    ) -> Dict[str, Any]:
        """规划短剧集数"""
        if not self._screenplay_cache:
            load_result = self.load_screenplay()
            if "error" in load_result:
                return load_result
        
        self.load_viral_moments()
        
        self.state.target_duration = target_duration
        
        # 计算原剧本信息
        episodes = self._screenplay_cache.get("episodes", [])
        total_scenes = sum(len(ep.get("scenes", [])) for ep in episodes)
        total_duration = sum(
            sum(s.get("estimated_duration", 0) for s in ep.get("scenes", []))
            for ep in episodes
        ) * 60  # 转换为秒
        
        # 估算目标集数
        if not target_episodes:
            target_episodes = max(10, int(total_duration / target_duration))
        
        prompt = SHORT_DRAMA_PLANNING_PROMPT.format(
            original_episodes=len(episodes),
            total_scenes=total_scenes,
            total_duration=total_duration // 60,
            viral_moments_summary=self._get_viral_summary(),
            target_duration=target_duration,
            target_episodes=target_episodes
        )
        
        self._report_progress(10, "正在规划短剧集数...")
        
        try:
            response = self.llm.invoke(prompt)
            result = self._parse_json_response(response.content)
            
            # 解析规划结果
            planned_episodes = result.get("episodes", [])
            self.state.episodes_planned = len(planned_episodes)
            self.state.hook_distribution = result.get("hook_distribution", {})
            
            # 创建短剧集对象
            for ep_data in planned_episodes:
                episode = ShortEpisode(
                    episode_number=ep_data.get("episode_number", 0),
                    title=ep_data.get("title", ""),
                    duration=ep_data.get("duration", target_duration),
                    original_scenes=ep_data.get("original_scenes", []),
                    original_episode=ep_data.get("original_episode", 0),
                    opening_hook=ep_data.get("opening_hook", ""),
                    main_conflict=ep_data.get("main_conflict", ""),
                    emotional_peak=ep_data.get("emotional_peak", ""),
                    ending_hook=ep_data.get("ending_hook", {}),
                    viral_moments_included=ep_data.get("viral_moments_included", []),
                    quotable_lines=ep_data.get("quotable_lines", [])
                )
                self.state.short_episodes.append(episode)
            
            self._report_progress(30, f"规划完成: {self.state.episodes_planned} 集")
            
            return {
                "episodes_planned": self.state.episodes_planned,
                "planning_summary": result.get("planning_summary", {}),
                "hook_distribution": self.state.hook_distribution
            }
            
        except Exception as e:
            self.state.errors.append(f"规划失败: {str(e)}")
            return {"error": str(e)}
    
    # ========================================================================
    # 单集改编
    # ========================================================================
    
    @traceable(name="ShortDramaAdapter.adapt_episode", run_type="llm")
    def adapt_episode(self, episode_number: int) -> Dict[str, Any]:
        """改编单集短剧"""
        # 查找规划数据
        episode = None
        for ep in self.state.short_episodes:
            if ep.episode_number == episode_number:
                episode = ep
                break
        
        if not episode:
            return {"error": f"未找到第 {episode_number} 集的规划数据"}
        
        # 获取原场景内容
        scenes_content = self._get_scenes_content(episode.original_scenes, episode.original_episode)
        
        # 获取相关爆点
        viral_moments = self._get_related_viral_moments(episode.viral_moments_included)
        
        prompt = SHORT_EPISODE_ADAPTATION_PROMPT.format(
            scenes_content=scenes_content,
            episode_number=episode_number,
            episode_title=episode.title,
            target_duration=episode.duration,
            hook_type=episode.ending_hook.get("type", "cliffhanger"),
            viral_moments=viral_moments
        )
        
        try:
            response = self.llm.invoke(prompt)
            result = self._parse_json_response(response.content)
            
            # 更新集数据
            episode.structure = result.get("structure", {})
            episode.dialogue_list = result.get("dialogue_list", [])
            
            self.state.episodes_adapted += 1
            
            return {
                "episode_number": episode_number,
                "adapted": True,
                "duration": result.get("duration", episode.duration),
                "dialogue_count": len(episode.dialogue_list)
            }
            
        except Exception as e:
            self.state.errors.append(f"第 {episode_number} 集改编失败: {str(e)}")
            return {"error": str(e)}
    
    def _get_scenes_content(self, scene_indices: List[int], original_episode: int) -> str:
        """获取场景内容"""
        if not self._screenplay_cache:
            return ""
        
        episodes = self._screenplay_cache.get("episodes", [])
        for ep in episodes:
            if ep.get("episode_number") == original_episode:
                scenes = ep.get("scenes", [])
                content_parts = []
                for scene in scenes:
                    if scene.get("scene_number") in scene_indices:
                        content_parts.append(json.dumps(scene, ensure_ascii=False, indent=2))
                return "\n\n".join(content_parts)
        
        return ""
    
    def _get_related_viral_moments(self, moment_ids: List[str]) -> str:
        """获取相关爆点"""
        if not self._viral_moments_cache or not moment_ids:
            return "无相关爆点"
        
        moments = self._viral_moments_cache.get("all_moments", [])
        related = [m for m in moments if m.get("moment_id") in moment_ids]
        
        if not related:
            return "无相关爆点"
        
        return json.dumps(related, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 批量改编
    # ========================================================================
    
    @traceable(name="ShortDramaAdapter.adapt_all_episodes", run_type="chain")
    def adapt_all_episodes(self, max_concurrency: int = 10) -> Dict[str, Any]:
        """并发改编所有集"""
        if not self.state.short_episodes:
            return {"error": "请先运行 plan_episodes"}
        
        total = len(self.state.short_episodes)
        completed = 0
        
        self._report_progress(30, f"开始改编 {total} 集短剧...")
        
        with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
            futures = {
                executor.submit(self.adapt_episode, ep.episode_number): ep.episode_number
                for ep in self.state.short_episodes
            }
            
            for future in as_completed(futures):
                ep_num = futures[future]
                try:
                    future.result()
                except Exception as e:
                    self.state.errors.append(f"第 {ep_num} 集改编异常: {str(e)}")
                
                completed += 1
                progress = 30 + int(completed / total * 50)
                self._report_progress(progress, f"已改编 {completed}/{total} 集")
        
        self._report_progress(80, "短剧改编完成")
        
        return {
            "total_episodes": total,
            "adapted_episodes": self.state.episodes_adapted,
            "errors": len(self.state.errors)
        }
    
    # ========================================================================
    # 短视频切片
    # ========================================================================
    
    @traceable(name="ShortDramaAdapter.plan_video_clips", run_type="llm")
    def plan_video_clips(self) -> Dict[str, Any]:
        """规划短视频切片"""
        if not self._screenplay_cache:
            self.load_screenplay()
        
        self.load_viral_moments()
        
        # 准备内容
        screenplay_summary = json.dumps(
            self._screenplay_cache.get("summary", {}),
            ensure_ascii=False
        )
        
        viral_moments = json.dumps(
            self._viral_moments_cache.get("all_moments", []) if self._viral_moments_cache else [],
            ensure_ascii=False
        )
        
        prompt = VIDEO_CLIP_PLANNING_PROMPT.format(
            screenplay_content=screenplay_summary,
            viral_moments=viral_moments
        )
        
        self._report_progress(85, "正在规划短视频切片...")
        
        try:
            response = self.llm.invoke(prompt)
            result = self._parse_json_response(response.content)
            
            # 解析切片
            for clip_data in result.get("clips", []):
                clip = VideoClip(
                    clip_id=clip_data.get("clip_id", ""),
                    type=clip_data.get("type", ""),
                    title=clip_data.get("title", ""),
                    source_episode=clip_data.get("source_episode", 0),
                    source_scenes=clip_data.get("source_scenes", []),
                    duration=clip_data.get("duration", 30),
                    hook_point=clip_data.get("hook_point", ""),
                    key_dialogue=clip_data.get("key_dialogue", []),
                    hashtags=clip_data.get("hashtags", []),
                    viral_potential=clip_data.get("viral_potential", 0)
                )
                self.state.video_clips.append(clip)
            
            self._report_progress(90, f"规划了 {len(self.state.video_clips)} 个切片")
            
            return {
                "clips_count": len(self.state.video_clips),
                "clip_summary": result.get("clip_summary", {})
            }
            
        except Exception as e:
            self.state.errors.append(f"切片规划失败: {str(e)}")
            return {"error": str(e)}
    
    # ========================================================================
    # 保存结果
    # ========================================================================
    
    def save_results(self) -> Dict[str, Any]:
        """保存短剧适配结果"""
        if not self.output_manager:
            return {"error": "未设置 output_manager"}
        
        from core.state import ArtifactType
        
        # 准备数据
        data = {
            "summary": self.state.get_summary(),
            "short_episodes": [ep.to_dict() for ep in self.state.short_episodes],
            "video_clips": [clip.to_dict() for clip in self.state.video_clips],
            "hook_distribution": self.state.hook_distribution
        }
        
        # 保存
        self.output_manager.save_artifact(
            ArtifactType.SHORT_DRAMA,
            data,
            "short_drama.json"
        )
        
        self._report_progress(100, "短剧数据已保存")
        
        return {"saved": True}
    
    # ========================================================================
    # 完整流程
    # ========================================================================
    
    def run_full_adaptation(
        self,
        target_duration: int = 90,
        target_episodes: Optional[int] = None,
        max_concurrency: int = 10
    ) -> Dict[str, Any]:
        """运行完整的短剧适配流程"""
        # 1. 加载数据
        self.load_screenplay()
        self.load_viral_moments()
        
        # 2. 规划集数
        plan_result = self.plan_episodes(target_duration, target_episodes)
        if "error" in plan_result:
            return plan_result
        
        # 3. 改编所有集
        adapt_result = self.adapt_all_episodes(max_concurrency)
        
        # 4. 规划切片
        clip_result = self.plan_video_clips()
        
        # 5. 保存结果
        self.save_results()
        
        return {
            "success": True,
            "summary": self.state.get_summary(),
            "planning": plan_result,
            "adaptation": adapt_result,
            "clips": clip_result
        }
