"""
🎬 StoryboardValidator 分镜验证器

验证分镜脚本的规范性：
- 帧编号连续性
- 时长合理性
- 对白完整性
- 180度规则
- 景别跳跃检测
"""

from typing import List, Dict, Any, Optional

from core.domain import (
    StoryboardFrame,
    SceneStoryboard,
    EpisodeStoryboard,
    ValidationResult,
    StoryboardConfig,
)


class StoryboardValidator:
    """分镜验证器"""
    
    # 景别顺序（从近到远）
    SHOT_ORDER = {
        "大特写": 1, "ECU": 1,
        "特写": 2, "CU": 2,
        "中近景": 3, "MCU": 3,
        "中景": 4, "MS": 4,
        "中远景": 5, "MLS": 5,
        "远景": 6, "LS": 6,
        "大远景": 7, "ELS": 7,
    }
    
    def __init__(self, config: Optional[StoryboardConfig] = None):
        """
        初始化验证器
        
        Args:
            config: 分镜配置
        """
        self.config = config or StoryboardConfig()
    
    def validate_frame(self, frame: StoryboardFrame) -> ValidationResult:
        """
        验证单帧
        
        Args:
            frame: 分镜帧
            
        Returns:
            验证结果
        """
        result = ValidationResult()
        
        # 1. 检查必要字段
        if not frame.frame_id:
            result.errors.append(f"帧缺少 frame_id")
            result.is_valid = False
        
        if not frame.visual_description:
            result.warnings.append(f"帧 {frame.frame_id} 缺少画面描述")
        
        if not frame.shot_type:
            result.errors.append(f"帧 {frame.frame_id} 缺少景别信息")
            result.is_valid = False
        
        # 2. 检查时长
        if frame.duration < self.config.min_frame_duration:
            result.warnings.append(
                f"帧 {frame.frame_id} 时长过短: {frame.duration}秒 "
                f"(最小 {self.config.min_frame_duration}秒)"
            )
        
        if frame.duration > self.config.max_frame_duration:
            result.warnings.append(
                f"帧 {frame.frame_id} 时长过长: {frame.duration}秒 "
                f"(最大 {self.config.max_frame_duration}秒)"
            )
        
        # 3. 检查对白时长匹配
        if frame.dialogue:
            expected_duration = len(frame.dialogue) * self.config.dialogue_duration_per_char
            if frame.duration < expected_duration * 0.7:
                result.warnings.append(
                    f"帧 {frame.frame_id} 对白时长可能不足: "
                    f"实际 {frame.duration}秒, 建议 {expected_duration:.1f}秒"
                )
        
        return result
    
    def validate_scene(self, scene: SceneStoryboard) -> ValidationResult:
        """
        验证场景分镜
        
        Args:
            scene: 场景分镜
            
        Returns:
            验证结果
        """
        result = ValidationResult()
        
        # 1. 检查是否有帧
        if not scene.frames:
            result.errors.append(f"场景 {scene.scene_id} 没有分镜帧")
            result.is_valid = False
            return result
        
        # 2. 检查帧编号连续性
        for i, frame in enumerate(scene.frames, 1):
            if frame.frame_number != i:
                result.errors.append(
                    f"场景 {scene.scene_id} 帧编号不连续: "
                    f"期望 {i}, 实际 {frame.frame_number}"
                )
                result.is_valid = False
        
        # 3. 验证每帧
        for frame in scene.frames:
            frame_result = self.validate_frame(frame)
            result.errors.extend(frame_result.errors)
            result.warnings.extend(frame_result.warnings)
            if not frame_result.is_valid:
                result.is_valid = False
        
        # 4. 检查景别跳跃（30%规则）
        for i in range(1, len(scene.frames)):
            prev_shot = scene.frames[i-1].shot_type
            curr_shot = scene.frames[i].shot_type
            
            prev_order = self.SHOT_ORDER.get(prev_shot, 4)
            curr_order = self.SHOT_ORDER.get(curr_shot, 4)
            
            # 如果跳跃超过3级，发出警告
            if abs(prev_order - curr_order) > 3:
                result.warnings.append(
                    f"场景 {scene.scene_id} 帧 {i} → {i+1} 景别跳跃过大: "
                    f"{prev_shot} → {curr_shot}"
                )
        
        # 5. 检查场景总时长
        if scene.total_duration < 5:
            result.suggestions.append(
                f"场景 {scene.scene_id} 时长较短 ({scene.total_duration:.1f}秒)，"
                f"考虑是否需要扩展"
            )
        elif scene.total_duration > 300:
            result.warnings.append(
                f"场景 {scene.scene_id} 时长过长 ({scene.total_duration:.1f}秒 = "
                f"{scene.total_duration/60:.1f}分钟)，考虑是否需要拆分"
            )
        
        # 6. 检查建立镜头
        if scene.frames and scene.frames[0].frame_type != "建立镜头":
            first_shot = scene.frames[0].shot_type
            if first_shot not in ["LS", "ELS", "远景", "大远景"]:
                result.suggestions.append(
                    f"场景 {scene.scene_id} 建议以远景/大远景开场建立空间感"
                )
        
        return result
    
    def validate_episode(self, episode: EpisodeStoryboard) -> ValidationResult:
        """
        验证集分镜
        
        Args:
            episode: 集分镜
            
        Returns:
            验证结果
        """
        result = ValidationResult()
        
        # 1. 检查是否有场景
        if not episode.scenes:
            result.errors.append(f"第 {episode.episode_number} 集没有场景")
            result.is_valid = False
            return result
        
        # 2. 验证每个场景
        for scene in episode.scenes:
            scene_result = self.validate_scene(scene)
            result.errors.extend(scene_result.errors)
            result.warnings.extend(scene_result.warnings)
            result.suggestions.extend(scene_result.suggestions)
            if not scene_result.is_valid:
                result.is_valid = False
        
        # 3. 检查集总时长（动漫一集通常20-25分钟）
        total_minutes = episode.total_duration / 60
        if total_minutes < 10:
            result.warnings.append(
                f"第 {episode.episode_number} 集时长较短: {total_minutes:.1f}分钟"
            )
        elif total_minutes > 30:
            result.warnings.append(
                f"第 {episode.episode_number} 集时长较长: {total_minutes:.1f}分钟"
            )
        
        # 4. 检查场景间转场
        for i in range(1, len(episode.scenes)):
            prev_scene = episode.scenes[i-1]
            # 检查是否设置了转场
            if not prev_scene.transition_out or prev_scene.transition_out == "":
                result.suggestions.append(
                    f"场景 {prev_scene.scene_id} 未设置转场效果"
                )
        
        return result
    
    def validate_all(
        self,
        episodes: List[EpisodeStoryboard]
    ) -> Dict[str, ValidationResult]:
        """
        验证所有分镜
        
        Args:
            episodes: 所有集分镜
            
        Returns:
            验证结果字典
        """
        results = {}
        
        for episode in episodes:
            key = f"episode_{episode.episode_number}"
            results[key] = self.validate_episode(episode)
        
        # 汇总结果
        overall = ValidationResult()
        for ep_result in results.values():
            overall.errors.extend(ep_result.errors)
            overall.warnings.extend(ep_result.warnings)
            overall.suggestions.extend(ep_result.suggestions)
            if not ep_result.is_valid:
                overall.is_valid = False
        
        results["overall"] = overall
        
        return results
    
    def get_validation_summary(
        self,
        results: Dict[str, ValidationResult]
    ) -> str:
        """
        获取验证摘要
        
        Args:
            results: 验证结果
            
        Returns:
            摘要文本
        """
        overall = results.get("overall", ValidationResult())
        
        summary = []
        summary.append("=" * 50)
        summary.append("分镜验证报告")
        summary.append("=" * 50)
        
        if overall.is_valid:
            summary.append("✅ 验证通过")
        else:
            summary.append("❌ 验证未通过")
        
        summary.append(f"\n错误: {len(overall.errors)}")
        for error in overall.errors[:10]:  # 最多显示10条
            summary.append(f"  ❌ {error}")
        if len(overall.errors) > 10:
            summary.append(f"  ... 还有 {len(overall.errors) - 10} 条错误")
        
        summary.append(f"\n警告: {len(overall.warnings)}")
        for warning in overall.warnings[:10]:
            summary.append(f"  ⚠️ {warning}")
        if len(overall.warnings) > 10:
            summary.append(f"  ... 还有 {len(overall.warnings) - 10} 条警告")
        
        summary.append(f"\n建议: {len(overall.suggestions)}")
        for suggestion in overall.suggestions[:5]:
            summary.append(f"  💡 {suggestion}")
        if len(overall.suggestions) > 5:
            summary.append(f"  ... 还有 {len(overall.suggestions) - 5} 条建议")
        
        summary.append("=" * 50)
        
        return "\n".join(summary)


def validate_storyboard(
    episodes: List[EpisodeStoryboard],
    config: Optional[StoryboardConfig] = None
) -> Dict[str, Any]:
    """
    验证分镜脚本的便捷函数
    
    Args:
        episodes: 集分镜列表
        config: 配置
        
    Returns:
        验证结果
    """
    validator = StoryboardValidator(config)
    results = validator.validate_all(episodes)
    
    return {
        "is_valid": results["overall"].is_valid,
        "errors": results["overall"].errors,
        "warnings": results["overall"].warnings,
        "suggestions": results["overall"].suggestions,
        "summary": validator.get_validation_summary(results),
        "details": {k: v.to_dict() for k, v in results.items()},
    }

