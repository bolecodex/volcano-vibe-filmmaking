"""
✨ 动漫特效增强器

核心实现：为分镜脚本添加动漫特有的视觉表现
"""

import json
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, as_completed

from langsmith import traceable

from .prompts import (
    ANIME_EFFECT_TYPES,
    SCENE_EFFECT_ANALYSIS_PROMPT,
    FRAME_EFFECT_ENHANCEMENT_PROMPT,
    BATTLE_SCENE_EFFECTS_PROMPT,
    EMOTIONAL_SCENE_EFFECTS_PROMPT,
    COMEDY_SCENE_EFFECTS_PROMPT,
    EFFECT_INTEGRATION_PROMPT
)


@dataclass
class AnimeEffect:
    """动漫特效数据结构"""
    effect_type: str  # manga_symbols/deformation/battle_effects/emotion_effects/split_screen/freeze_frame
    effect_name: str
    intensity: str = "medium"  # low/medium/high
    description: str = ""
    position: str = "center"
    layer: str = "overlay"  # foreground/background/overlay
    duration_frames: int = 1
    animation: str = "static"  # static/animated/pulsing
    color: str = ""
    
    def to_dict(self) -> Dict:
        return {
            "effect_type": self.effect_type,
            "effect_name": self.effect_name,
            "intensity": self.intensity,
            "description": self.description,
            "position": self.position,
            "layer": self.layer,
            "duration_frames": self.duration_frames,
            "animation": self.animation,
            "color": self.color
        }


@dataclass
class EnhancedFrame:
    """增强后的分镜帧"""
    frame_number: int
    original_data: Dict = field(default_factory=dict)
    anime_effects: List[AnimeEffect] = field(default_factory=list)
    enhanced_visual: str = ""
    sound_effects: List[str] = field(default_factory=list)
    camera_shake: bool = False
    slow_motion: bool = False
    freeze_frame: bool = False
    
    def to_dict(self) -> Dict:
        return {
            "frame_number": self.frame_number,
            "original_data": self.original_data,
            "anime_effects": [e.to_dict() for e in self.anime_effects],
            "enhanced_visual": self.enhanced_visual,
            "sound_effects": self.sound_effects,
            "camera_shake": self.camera_shake,
            "slow_motion": self.slow_motion,
            "freeze_frame": self.freeze_frame
        }


@dataclass
class AnimeEnhancerState:
    """动漫特效增强器状态"""
    scenes_processed: int = 0
    frames_enhanced: int = 0
    total_effects_added: int = 0
    enhanced_scenes: Dict[str, List[EnhancedFrame]] = field(default_factory=dict)
    effect_stats: Dict[str, int] = field(default_factory=dict)
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    def get_summary(self) -> Dict:
        return {
            "scenes_processed": self.scenes_processed,
            "frames_enhanced": self.frames_enhanced,
            "total_effects_added": self.total_effects_added,
            "effect_stats": self.effect_stats
        }


class AnimeEffectEnhancer:
    """动漫特效增强器"""
    
    # 场景类型到特效风格的映射
    SCENE_TYPE_EFFECTS = {
        "battle": ["battle_effects", "speed_lines", "impact"],
        "romantic": ["emotion_effects", "flower_petals", "soft_glow"],
        "comedy": ["deformation", "manga_symbols", "text_overlay"],
        "dramatic": ["freeze_frame", "split_screen", "lighting"],
        "action": ["speed_lines", "motion_blur", "impact"],
        "emotional": ["emotion_effects", "color_grading", "slow_motion"]
    }
    
    # 情绪到特效的映射
    MOOD_EFFECTS = {
        "angry": ["anger_mark", "red_aura", "camera_shake"],
        "sad": ["blue_tone", "rain_drops", "slow_motion"],
        "happy": ["sparkles", "warm_tone", "flower_petals"],
        "shocked": ["concentration_lines", "freeze_frame", "white_flash"],
        "embarrassed": ["blush", "steam", "sweat_drop"],
        "scared": ["dark_shadow", "trembling", "cold_sweat"],
        "excited": ["star_eyes", "speed_lines", "sparkles"],
        "romantic": ["pink_tone", "heart_symbols", "soft_focus"]
    }
    
    def __init__(
        self,
        output_manager=None,
        progress_callback=None
    ):
        self.output_manager = output_manager
        self.progress_callback = progress_callback
        self.state = AnimeEnhancerState()
        self.llm = None
        
        # 缓存
        self._storyboard_cache = None
        self._characters_cache = None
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
    
    def load_storyboard(self) -> Dict[str, Any]:
        """加载分镜数据"""
        if not self.output_manager:
            return {"error": "未设置 output_manager"}
        
        from core.state import ArtifactType
        
        storyboard_data = self.output_manager.load_artifact(ArtifactType.STORYBOARD)
        if not storyboard_data:
            return {"error": "未找到分镜数据，请先运行分镜设计"}
        
        self._storyboard_cache = storyboard_data
        
        episodes = storyboard_data.get("episodes", [])
        total_frames = sum(
            sum(len(s.get("frames", [])) for s in ep.get("scenes", []))
            for ep in episodes
        )
        
        return {
            "episodes_count": len(episodes),
            "total_frames": total_frames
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
    
    # ========================================================================
    # 场景分析
    # ========================================================================
    
    def _detect_scene_type(self, scene_data: Dict) -> str:
        """检测场景类型"""
        # 基于场景描述和动作判断类型
        description = scene_data.get("description", "").lower()
        actions = " ".join(scene_data.get("action_lines", [])).lower()
        
        # 战斗关键词
        battle_keywords = ["战斗", "攻击", "打", "杀", "剑", "拳", "战", "fight", "attack", "battle"]
        if any(kw in description or kw in actions for kw in battle_keywords):
            return "battle"
        
        # 浪漫关键词
        romantic_keywords = ["爱", "吻", "拥抱", "心动", "告白", "love", "kiss", "romantic"]
        if any(kw in description or kw in actions for kw in romantic_keywords):
            return "romantic"
        
        # 搞笑关键词
        comedy_keywords = ["笑", "搞笑", "尴尬", "吐槽", "funny", "comedy", "embarrass"]
        if any(kw in description or kw in actions for kw in comedy_keywords):
            return "comedy"
        
        # 情感关键词
        emotional_keywords = ["哭", "泪", "感动", "悲伤", "cry", "sad", "emotional"]
        if any(kw in description or kw in actions for kw in emotional_keywords):
            return "emotional"
        
        return "dramatic"  # 默认
    
    def _detect_mood(self, frame_data: Dict) -> str:
        """检测帧情绪"""
        mood = frame_data.get("mood", "")
        emotion = frame_data.get("emotion_tag", "")
        
        mood_mapping = {
            "愤怒": "angry", "生气": "angry", "暴怒": "angry",
            "悲伤": "sad", "难过": "sad", "哭": "sad",
            "开心": "happy", "高兴": "happy", "喜悦": "happy",
            "震惊": "shocked", "惊讶": "shocked", "吃惊": "shocked",
            "尴尬": "embarrassed", "害羞": "embarrassed",
            "害怕": "scared", "恐惧": "scared",
            "兴奋": "excited", "激动": "excited",
            "浪漫": "romantic", "心动": "romantic", "甜蜜": "romantic"
        }
        
        for cn, en in mood_mapping.items():
            if cn in mood or cn in emotion:
                return en
        
        return "neutral"
    
    # ========================================================================
    # 特效增强
    # ========================================================================
    
    @traceable(name="AnimeEnhancer.enhance_scene", run_type="llm")
    def enhance_scene(self, episode_number: int, scene_number: int) -> Dict[str, Any]:
        """增强单个场景"""
        if not self._storyboard_cache:
            return {"error": "请先加载分镜数据"}
        
        # 查找场景
        scene_data = None
        for ep in self._storyboard_cache.get("episodes", []):
            if ep.get("episode_number") == episode_number:
                for scene in ep.get("scenes", []):
                    if scene.get("scene_number") == scene_number:
                        scene_data = scene
                        break
        
        if not scene_data:
            return {"error": f"未找到场景: E{episode_number}S{scene_number}"}
        
        scene_id = f"E{episode_number}S{scene_number}"
        scene_type = self._detect_scene_type(scene_data)
        
        # 获取相关爆点
        viral_info = self._get_scene_viral_info(episode_number, scene_number)
        
        prompt = SCENE_EFFECT_ANALYSIS_PROMPT.format(
            scene_id=scene_id,
            scene_type=scene_type,
            mood=scene_data.get("mood", "neutral"),
            frames_data=json.dumps(scene_data.get("frames", []), ensure_ascii=False, indent=2),
            characters_info=json.dumps(scene_data.get("characters_present", []), ensure_ascii=False),
            viral_moment_info=viral_info,
            effect_types_reference=ANIME_EFFECT_TYPES
        )
        
        try:
            response = self.llm.invoke(prompt)
            result = self._parse_json_response(response.content)
            
            # 解析增强结果
            enhanced_frames = []
            for frame_enhancement in result.get("frames_enhancement", []):
                if not frame_enhancement.get("needs_effect"):
                    continue
                
                effects = []
                for eff_data in frame_enhancement.get("effects", []):
                    effect = AnimeEffect(
                        effect_type=eff_data.get("effect_type", ""),
                        effect_name=eff_data.get("effect_name", ""),
                        intensity=eff_data.get("intensity", "medium"),
                        description=eff_data.get("description", ""),
                        position=eff_data.get("position", "center"),
                        duration_frames=eff_data.get("duration", 1)
                    )
                    effects.append(effect)
                    
                    # 更新统计
                    self.state.effect_stats[effect.effect_type] = \
                        self.state.effect_stats.get(effect.effect_type, 0) + 1
                    self.state.total_effects_added += 1
                
                # 获取原始帧数据
                original_frame = {}
                for f in scene_data.get("frames", []):
                    if f.get("frame_number") == frame_enhancement.get("frame_number"):
                        original_frame = f
                        break
                
                enhanced_frame = EnhancedFrame(
                    frame_number=frame_enhancement.get("frame_number", 0),
                    original_data=original_frame,
                    anime_effects=effects,
                    enhanced_visual=frame_enhancement.get("enhancement_notes", "")
                )
                enhanced_frames.append(enhanced_frame)
                self.state.frames_enhanced += 1
            
            self.state.enhanced_scenes[scene_id] = enhanced_frames
            self.state.scenes_processed += 1
            
            return {
                "scene_id": scene_id,
                "frames_enhanced": len(enhanced_frames),
                "effects_added": sum(len(f.anime_effects) for f in enhanced_frames)
            }
            
        except Exception as e:
            self.state.errors.append(f"场景 {scene_id} 增强失败: {str(e)}")
            return {"error": str(e)}
    
    def _get_scene_viral_info(self, episode_number: int, scene_number: int) -> str:
        """获取场景相关的爆点信息"""
        if not self._viral_moments_cache:
            return "无爆点数据"
        
        # 简化处理：返回该集的爆点
        moments = self._viral_moments_cache.get("all_moments", [])
        related = [m for m in moments if m.get("chapter_id") == episode_number]
        
        if not related:
            return "无相关爆点"
        
        return json.dumps(related[:3], ensure_ascii=False)  # 最多3个
    
    # ========================================================================
    # 批量增强
    # ========================================================================
    
    @traceable(name="AnimeEnhancer.enhance_all_scenes", run_type="chain")
    def enhance_all_scenes(self, max_concurrency: int = 10) -> Dict[str, Any]:
        """并发增强所有场景"""
        if not self._storyboard_cache:
            load_result = self.load_storyboard()
            if "error" in load_result:
                return load_result
        
        self.load_viral_moments()
        
        # 收集所有场景
        scenes_to_process = []
        for ep in self._storyboard_cache.get("episodes", []):
            ep_num = ep.get("episode_number", 0)
            for scene in ep.get("scenes", []):
                scene_num = scene.get("scene_number", 0)
                scenes_to_process.append((ep_num, scene_num))
        
        total = len(scenes_to_process)
        completed = 0
        
        self._report_progress(0, f"开始增强 {total} 个场景...")
        
        with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
            futures = {
                executor.submit(self.enhance_scene, ep_num, scene_num): (ep_num, scene_num)
                for ep_num, scene_num in scenes_to_process
            }
            
            for future in as_completed(futures):
                ep_num, scene_num = futures[future]
                try:
                    future.result()
                except Exception as e:
                    self.state.errors.append(f"E{ep_num}S{scene_num} 增强异常: {str(e)}")
                
                completed += 1
                progress = int(completed / total * 90)
                self._report_progress(progress, f"已增强 {completed}/{total} 场景")
        
        self._report_progress(90, "场景增强完成")
        
        return {
            "scenes_processed": self.state.scenes_processed,
            "frames_enhanced": self.state.frames_enhanced,
            "total_effects": self.state.total_effects_added,
            "errors": len(self.state.errors)
        }
    
    # ========================================================================
    # 快速增强（基于规则）
    # ========================================================================
    
    def quick_enhance_frame(self, frame_data: Dict, scene_type: str = "dramatic") -> EnhancedFrame:
        """基于规则快速增强单帧（不调用LLM）"""
        frame_number = frame_data.get("frame_number", 0)
        mood = self._detect_mood(frame_data)
        
        effects = []
        
        # 基于情绪添加特效
        if mood in self.MOOD_EFFECTS:
            for effect_name in self.MOOD_EFFECTS[mood][:2]:  # 最多2个
                effects.append(AnimeEffect(
                    effect_type="emotion_effects" if "tone" in effect_name or "glow" in effect_name else "manga_symbols",
                    effect_name=effect_name,
                    intensity="medium",
                    description=f"{mood} 情绪特效"
                ))
        
        # 基于场景类型添加特效
        if scene_type in self.SCENE_TYPE_EFFECTS:
            for effect_name in self.SCENE_TYPE_EFFECTS[scene_type][:1]:  # 最多1个
                if not any(e.effect_name == effect_name for e in effects):
                    effects.append(AnimeEffect(
                        effect_type="battle_effects" if scene_type == "battle" else "scene_effects",
                        effect_name=effect_name,
                        intensity="medium",
                        description=f"{scene_type} 场景特效"
                    ))
        
        return EnhancedFrame(
            frame_number=frame_number,
            original_data=frame_data,
            anime_effects=effects
        )
    
    def quick_enhance_all(self) -> Dict[str, Any]:
        """快速增强所有帧（基于规则，不调用LLM）"""
        if not self._storyboard_cache:
            load_result = self.load_storyboard()
            if "error" in load_result:
                return load_result
        
        self._report_progress(0, "开始快速增强...")
        
        for ep in self._storyboard_cache.get("episodes", []):
            ep_num = ep.get("episode_number", 0)
            for scene in ep.get("scenes", []):
                scene_num = scene.get("scene_number", 0)
                scene_id = f"E{ep_num}S{scene_num}"
                scene_type = self._detect_scene_type(scene)
                
                enhanced_frames = []
                for frame in scene.get("frames", []):
                    enhanced = self.quick_enhance_frame(frame, scene_type)
                    if enhanced.anime_effects:
                        enhanced_frames.append(enhanced)
                        self.state.frames_enhanced += 1
                        self.state.total_effects_added += len(enhanced.anime_effects)
                
                if enhanced_frames:
                    self.state.enhanced_scenes[scene_id] = enhanced_frames
                    self.state.scenes_processed += 1
        
        self._report_progress(100, "快速增强完成")
        
        return {
            "scenes_processed": self.state.scenes_processed,
            "frames_enhanced": self.state.frames_enhanced,
            "total_effects": self.state.total_effects_added
        }
    
    # ========================================================================
    # 保存结果
    # ========================================================================
    
    def save_results(self) -> Dict[str, Any]:
        """保存增强结果"""
        if not self.output_manager:
            return {"error": "未设置 output_manager"}
        
        from core.state import ArtifactType
        
        # 准备数据
        data = {
            "summary": self.state.get_summary(),
            "enhanced_scenes": {
                scene_id: [f.to_dict() for f in frames]
                for scene_id, frames in self.state.enhanced_scenes.items()
            },
            "effect_stats": self.state.effect_stats
        }
        
        # 保存
        self.output_manager.save_artifact(
            ArtifactType.ANIME_ENHANCED_STORYBOARD,
            data,
            "anime_enhanced_storyboard.json"
        )
        
        self._report_progress(100, "增强数据已保存")
        
        return {"saved": True}
    
    # ========================================================================
    # 完整流程
    # ========================================================================
    
    def run_full_enhancement(
        self,
        use_llm: bool = True,
        max_concurrency: int = 10
    ) -> Dict[str, Any]:
        """运行完整的增强流程"""
        # 1. 加载数据
        self.load_storyboard()
        self.load_viral_moments()
        
        # 2. 增强
        if use_llm:
            enhance_result = self.enhance_all_scenes(max_concurrency)
        else:
            enhance_result = self.quick_enhance_all()
        
        # 3. 保存
        self.save_results()
        
        return {
            "success": True,
            "summary": self.state.get_summary(),
            "enhancement": enhance_result
        }
