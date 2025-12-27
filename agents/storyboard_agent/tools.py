"""
🎬 StoryboardAgent 工具函数

提供 Agent 使用的工具函数：
- 加载输入数据
- 生成分镜
- 验证分镜
- 保存结果
- 管理分镜（编辑/删除/添加/重排序/复制）
"""

from typing import Dict, Any, Optional, List, TYPE_CHECKING
from langchain_core.tools import tool

if TYPE_CHECKING:
    from .agent import StoryboardAgent

from core.domain import StoryboardFrame, SceneStoryboard, EpisodeStoryboard

# 全局 agent 引用
_agent: Optional["StoryboardAgent"] = None


def set_agent(agent: "StoryboardAgent"):
    """设置全局 agent 引用"""
    global _agent
    _agent = agent


def get_agent() -> "StoryboardAgent":
    """获取全局 agent 引用"""
    if _agent is None:
        raise RuntimeError("Agent 未初始化，请先调用 set_agent()")
    return _agent


def _find_episode(episode_number: int) -> Optional[EpisodeStoryboard]:
    """查找指定集的分镜数据"""
    agent = get_agent()
    for ep in agent.generator.state.episode_storyboards:
        if ep.episode_number == episode_number:
            return ep
    return None


def _find_scene(episode_number: int, scene_number: int) -> Optional[SceneStoryboard]:
    """查找指定场景的分镜数据"""
    episode = _find_episode(episode_number)
    if episode:
        for scene in episode.scenes:
            if scene.scene_number == scene_number:
                return scene
    return None


def _find_frame(episode_number: int, scene_number: int, frame_number: int) -> Optional[StoryboardFrame]:
    """查找指定帧的分镜数据"""
    scene = _find_scene(episode_number, scene_number)
    if scene:
        for frame in scene.frames:
            if frame.frame_number == frame_number:
                return frame
    return None


def _recalculate_scene_totals(scene: SceneStoryboard):
    """重新计算场景的总计数据"""
    scene.total_frames = len(scene.frames)
    scene.total_duration = sum(f.duration for f in scene.frames)


def _recalculate_episode_totals(episode: EpisodeStoryboard):
    """重新计算集的总计数据"""
    episode.total_frames = sum(len(s.frames) for s in episode.scenes)
    episode.total_duration = sum(s.total_duration for s in episode.scenes)


def _renumber_frames(scene: SceneStoryboard):
    """重新编号场景中的所有帧"""
    for i, frame in enumerate(scene.frames, 1):
        frame.frame_number = i
        frame.frame_id = f"S{scene.scene_number:02d}-{i:03d}"


# ============================================================================
# 工具函数定义
# ============================================================================

@tool
def load_inputs() -> Dict[str, Any]:
    """
    加载输入文件，包括剧本、角色信息和风格锚点。
    
    这是分镜设计的第一步，必须先执行。
    
    Returns:
        加载结果，包含:
        - episodes_count: 集数
        - scenes_count: 场景总数
        - has_characters: 是否有角色信息
        - has_style_anchor: 是否有风格锚点
    """
    agent = get_agent()
    return agent.generator.load_inputs()


@tool
def get_episode_list() -> Dict[str, Any]:
    """
    获取已加载的集数列表。
    
    Returns:
        集数列表信息
    """
    agent = get_agent()
    state = agent.generator.state
    
    episodes = []
    for ep in state.episodes_data:
        episodes.append({
            "episode_number": ep.get("episode_number"),
            "title": ep.get("title", ""),
            "scene_count": len(ep.get("scenes", [])),
        })
    
    return {
        "total_episodes": len(episodes),
        "episodes": episodes,
    }


@tool
def generate_episode_storyboard(episode_number: int) -> Dict[str, Any]:
    """
    为指定集生成分镜脚本。
    
    Args:
        episode_number: 集数
        
    Returns:
        生成结果，包含:
        - success: 是否成功
        - scene_count: 场景数
        - frame_count: 帧数
        - total_duration: 总时长
    """
    import asyncio
    
    agent = get_agent()
    state = agent.generator.state
    
    # 查找指定集的数据
    episode_data = None
    for ep in state.episodes_data:
        if ep.get("episode_number") == episode_number:
            episode_data = ep
            break
    
    if not episode_data:
        return {"success": False, "error": f"未找到第 {episode_number} 集的数据"}
    
    # 运行异步生成
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    result = loop.run_until_complete(
        agent.generator.generate_episode_storyboard(episode_data)
    )
    
    # 添加到结果列表
    state.episode_storyboards.append(result)
    
    return {
        "success": True,
        "episode_number": result.episode_number,
        "scene_count": len(result.scenes),
        "frame_count": result.total_frames,
        "total_duration": result.total_duration,
    }


@tool
def generate_all_storyboards() -> Dict[str, Any]:
    """
    并发生成所有集的分镜脚本。
    
    Returns:
        生成结果，包含:
        - success: 是否成功
        - episodes_count: 生成的集数
        - total_frames: 总帧数
    """
    import asyncio
    
    agent = get_agent()
    
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    loop.run_until_complete(agent.generator.generate_all_storyboards())
    
    state = agent.generator.state
    
    return {
        "success": True,
        "episodes_count": len(state.episode_storyboards),
        "total_frames": state.total_frames,
        "total_scenes": state.processed_scenes,
    }


@tool
def validate_storyboard() -> Dict[str, Any]:
    """
    验证已生成的分镜脚本。
    
    Returns:
        验证结果，包含:
        - is_valid: 是否通过验证
        - errors: 错误列表
        - warnings: 警告列表
        - suggestions: 建议列表
    """
    from .validator import validate_storyboard as _validate
    
    agent = get_agent()
    state = agent.generator.state
    
    if not state.episode_storyboards:
        return {"error": "没有可验证的分镜数据，请先生成分镜"}
    
    return _validate(state.episode_storyboards, state.config)


@tool
def save_storyboard() -> Dict[str, Any]:
    """
    保存分镜脚本到文件。
    
    输出文件：
    - episodes/episode_XX.json: 分集分镜
    - storyboard.json: 完整分镜
    - 分镜脚本.md: Markdown 文档
    
    Returns:
        保存结果，包含:
        - success: 是否成功
        - files: 保存的文件列表
    """
    agent = get_agent()
    return agent.generator.save_storyboard()


@tool
def get_processing_status() -> Dict[str, Any]:
    """
    获取当前处理状态。
    
    Returns:
        处理状态，包含:
        - total_episodes: 总集数
        - processed_episodes: 已处理集数
        - total_scenes: 总场景数
        - processed_scenes: 已处理场景数
        - total_frames: 总帧数
    """
    agent = get_agent()
    return agent.generator.state.get_summary()


@tool
def get_scene_storyboard(episode_number: int, scene_number: int) -> Dict[str, Any]:
    """
    获取指定场景的分镜脚本。
    
    Args:
        episode_number: 集数
        scene_number: 场景编号
        
    Returns:
        场景分镜数据
    """
    scene = _find_scene(episode_number, scene_number)
    if scene:
        return {
            "success": True,
            "scene": scene.to_dict(),
        }
    
    episode = _find_episode(episode_number)
    if not episode:
        return {"error": f"未找到第 {episode_number} 集的分镜数据"}
    
    return {"error": f"未找到场景 {scene_number}"}


# ============================================================================
# 分镜管理工具函数
# ============================================================================

@tool
def get_frame(episode_number: int, scene_number: int, frame_number: int) -> Dict[str, Any]:
    """
    获取指定帧的分镜数据。
    
    Args:
        episode_number: 集数
        scene_number: 场景编号
        frame_number: 帧编号
        
    Returns:
        帧分镜数据
    """
    frame = _find_frame(episode_number, scene_number, frame_number)
    if frame:
        return {
            "success": True,
            "frame": frame.to_dict(),
        }
    
    scene = _find_scene(episode_number, scene_number)
    if not scene:
        return {"error": f"未找到场景: 第{episode_number}集 场景{scene_number}"}
    
    return {"error": f"未找到帧: 第{episode_number}集 场景{scene_number} 帧{frame_number}"}


@tool
def update_frame(
    episode_number: int,
    scene_number: int,
    frame_number: int,
    updates: Dict[str, Any]
) -> Dict[str, Any]:
    """
    更新指定帧的分镜数据。
    
    Args:
        episode_number: 集数
        scene_number: 场景编号
        frame_number: 帧编号
        updates: 要更新的字段，可包含:
            - shot_type: 景别 (ECU/CU/MCU/MS/MLS/LS/ELS)
            - camera_movement: 镜头运动 (静止/摇/俯仰/推拉/跟/升降/变焦/手持/弧线)
            - camera_angle: 机位角度 (平视/俯拍/仰拍/鸟瞰/蚁视/荷兰角/主观视角/越肩)
            - visual_description: 画面描述
            - action_description: 动作描述
            - dialogue: 对白
            - dialogue_character: 说话角色
            - duration: 时长(秒)
            - sound_effects: 音效列表
            - music_note: 配乐提示
            - lighting: 光影效果
            - mood: 情绪氛围
            - notes: 导演备注
            - frame_type: 帧类型 (建立镜头/对话/动作/反应/细节/过渡/情绪/高潮)
        
    Returns:
        更新结果
    """
    scene = _find_scene(episode_number, scene_number)
    if not scene:
        return {"error": f"未找到场景: 第{episode_number}集 场景{scene_number}"}
    
    # 查找帧
    frame_index = None
    for i, frame in enumerate(scene.frames):
        if frame.frame_number == frame_number:
            frame_index = i
            break
    
    if frame_index is None:
        return {"error": f"未找到帧: 第{episode_number}集 场景{scene_number} 帧{frame_number}"}
    
    frame = scene.frames[frame_index]
    
    # 更新允许的字段
    allowed_fields = [
        "shot_type", "camera_movement", "movement_direction", "camera_angle",
        "composition_notes", "visual_description", "characters_in_frame",
        "character_positions", "action_description", "background_description",
        "lighting", "mood", "dialogue", "dialogue_character", "sound_effects",
        "music_note", "duration", "timing_note", "frame_type", "notes"
    ]
    
    updated_fields = []
    old_duration = frame.duration
    
    for key, value in updates.items():
        if key in allowed_fields:
            setattr(frame, key, value)
            updated_fields.append(key)
    
    # 如果时长变化，重新计算场景总时长
    if "duration" in updated_fields:
        _recalculate_scene_totals(scene)
        episode = _find_episode(episode_number)
        if episode:
            _recalculate_episode_totals(episode)
    
    return {
        "success": True,
        "message": f"已更新帧 {frame_number} 的 {len(updated_fields)} 个字段",
        "updated_fields": updated_fields,
        "frame": frame.to_dict(),
    }


@tool
def delete_frame(episode_number: int, scene_number: int, frame_number: int) -> Dict[str, Any]:
    """
    删除指定帧。
    
    Args:
        episode_number: 集数
        scene_number: 场景编号
        frame_number: 帧编号
        
    Returns:
        删除结果
    """
    scene = _find_scene(episode_number, scene_number)
    if not scene:
        return {"error": f"未找到场景: 第{episode_number}集 场景{scene_number}"}
    
    # 查找帧
    frame_index = None
    for i, frame in enumerate(scene.frames):
        if frame.frame_number == frame_number:
            frame_index = i
            break
    
    if frame_index is None:
        return {"error": f"未找到帧: 第{episode_number}集 场景{scene_number} 帧{frame_number}"}
    
    # 删除帧
    deleted_frame = scene.frames.pop(frame_index)
    
    # 重新编号
    _renumber_frames(scene)
    
    # 重新计算总计
    _recalculate_scene_totals(scene)
    episode = _find_episode(episode_number)
    if episode:
        _recalculate_episode_totals(episode)
    
    return {
        "success": True,
        "message": f"已删除帧 {frame_number}",
        "deleted_frame": deleted_frame.to_dict(),
        "remaining_frames": len(scene.frames),
    }


@tool
def add_frame(
    episode_number: int,
    scene_number: int,
    frame_data: Dict[str, Any],
    position: Optional[int] = None
) -> Dict[str, Any]:
    """
    添加新帧到场景。
    
    Args:
        episode_number: 集数
        scene_number: 场景编号
        frame_data: 帧数据，包含:
            - shot_type: 景别 (必填)
            - visual_description: 画面描述 (必填)
            - camera_movement: 镜头运动 (可选，默认"静止")
            - camera_angle: 机位角度 (可选，默认"平视")
            - duration: 时长(秒) (可选，默认2.0)
            - dialogue: 对白 (可选)
            - dialogue_character: 说话角色 (可选)
            - 其他可选字段...
        position: 插入位置 (1-based)，None 表示添加到末尾
        
    Returns:
        添加结果
    """
    scene = _find_scene(episode_number, scene_number)
    if not scene:
        return {"error": f"未找到场景: 第{episode_number}集 场景{scene_number}"}
    
    # 验证必填字段
    if "shot_type" not in frame_data:
        return {"error": "缺少必填字段: shot_type"}
    if "visual_description" not in frame_data:
        return {"error": "缺少必填字段: visual_description"}
    
    # 确定插入位置
    if position is None:
        insert_index = len(scene.frames)
    else:
        insert_index = max(0, min(position - 1, len(scene.frames)))
    
    # 创建新帧
    new_frame = StoryboardFrame(
        frame_id="",  # 稍后重新编号
        frame_number=0,  # 稍后重新编号
        scene_number=scene_number,
        episode_number=episode_number,
        shot_type=frame_data.get("shot_type", "MS"),
        camera_movement=frame_data.get("camera_movement", "静止"),
        movement_direction=frame_data.get("movement_direction", ""),
        camera_angle=frame_data.get("camera_angle", "平视"),
        composition_notes=frame_data.get("composition_notes", ""),
        visual_description=frame_data.get("visual_description", ""),
        characters_in_frame=frame_data.get("characters_in_frame", []),
        character_positions=frame_data.get("character_positions", {}),
        action_description=frame_data.get("action_description", ""),
        background_description=frame_data.get("background_description", ""),
        lighting=frame_data.get("lighting", ""),
        mood=frame_data.get("mood", ""),
        dialogue=frame_data.get("dialogue"),
        dialogue_character=frame_data.get("dialogue_character"),
        sound_effects=frame_data.get("sound_effects", []),
        music_note=frame_data.get("music_note"),
        duration=frame_data.get("duration", 2.0),
        timing_note=frame_data.get("timing_note", ""),
        frame_type=frame_data.get("frame_type", "对话"),
        notes=frame_data.get("notes"),
    )
    
    # 插入帧
    scene.frames.insert(insert_index, new_frame)
    
    # 重新编号
    _renumber_frames(scene)
    
    # 重新计算总计
    _recalculate_scene_totals(scene)
    episode = _find_episode(episode_number)
    if episode:
        _recalculate_episode_totals(episode)
    
    return {
        "success": True,
        "message": f"已在位置 {insert_index + 1} 添加新帧",
        "frame": new_frame.to_dict(),
        "total_frames": len(scene.frames),
    }


@tool
def reorder_frames(
    episode_number: int,
    scene_number: int,
    frame_order: List[int]
) -> Dict[str, Any]:
    """
    重新排序场景中的帧。
    
    Args:
        episode_number: 集数
        scene_number: 场景编号
        frame_order: 新的帧顺序列表，包含所有帧的当前编号
                     例如 [3, 1, 2] 表示将原来的帧3放到第1位，帧1放到第2位，帧2放到第3位
        
    Returns:
        重排序结果
    """
    scene = _find_scene(episode_number, scene_number)
    if not scene:
        return {"error": f"未找到场景: 第{episode_number}集 场景{scene_number}"}
    
    # 验证帧顺序列表
    if len(frame_order) != len(scene.frames):
        return {"error": f"帧顺序列表长度 ({len(frame_order)}) 与实际帧数 ({len(scene.frames)}) 不匹配"}
    
    current_numbers = {f.frame_number for f in scene.frames}
    if set(frame_order) != current_numbers:
        return {"error": "帧顺序列表包含无效的帧编号"}
    
    # 创建编号到帧的映射
    frame_map = {f.frame_number: f for f in scene.frames}
    
    # 按新顺序重排
    scene.frames = [frame_map[num] for num in frame_order]
    
    # 重新编号
    _renumber_frames(scene)
    
    return {
        "success": True,
        "message": f"已重新排序 {len(scene.frames)} 个帧",
        "new_order": [f.frame_number for f in scene.frames],
    }


@tool
def copy_frame(
    episode_number: int,
    scene_number: int,
    frame_number: int,
    target_position: Optional[int] = None
) -> Dict[str, Any]:
    """
    复制指定帧。
    
    Args:
        episode_number: 集数
        scene_number: 场景编号
        frame_number: 要复制的帧编号
        target_position: 复制到的位置 (1-based)，None 表示紧跟在原帧后面
        
    Returns:
        复制结果
    """
    scene = _find_scene(episode_number, scene_number)
    if not scene:
        return {"error": f"未找到场景: 第{episode_number}集 场景{scene_number}"}
    
    # 查找源帧
    source_frame = None
    source_index = None
    for i, frame in enumerate(scene.frames):
        if frame.frame_number == frame_number:
            source_frame = frame
            source_index = i
            break
    
    if source_frame is None:
        return {"error": f"未找到帧: 第{episode_number}集 场景{scene_number} 帧{frame_number}"}
    
    # 创建复制帧
    copied_frame = StoryboardFrame(
        frame_id="",
        frame_number=0,
        scene_number=scene_number,
        episode_number=episode_number,
        shot_type=source_frame.shot_type,
        camera_movement=source_frame.camera_movement,
        movement_direction=source_frame.movement_direction,
        camera_angle=source_frame.camera_angle,
        composition_notes=source_frame.composition_notes,
        visual_description=source_frame.visual_description,
        characters_in_frame=source_frame.characters_in_frame.copy(),
        character_positions=source_frame.character_positions.copy(),
        action_description=source_frame.action_description,
        background_description=source_frame.background_description,
        lighting=source_frame.lighting,
        mood=source_frame.mood,
        dialogue=source_frame.dialogue,
        dialogue_character=source_frame.dialogue_character,
        sound_effects=source_frame.sound_effects.copy(),
        music_note=source_frame.music_note,
        duration=source_frame.duration,
        timing_note=source_frame.timing_note,
        frame_type=source_frame.frame_type,
        notes=f"(复制自帧{frame_number}) " + (source_frame.notes or ""),
    )
    
    # 确定插入位置
    if target_position is None:
        insert_index = source_index + 1
    else:
        insert_index = max(0, min(target_position - 1, len(scene.frames)))
    
    # 插入复制帧
    scene.frames.insert(insert_index, copied_frame)
    
    # 重新编号
    _renumber_frames(scene)
    
    # 重新计算总计
    _recalculate_scene_totals(scene)
    episode = _find_episode(episode_number)
    if episode:
        _recalculate_episode_totals(episode)
    
    return {
        "success": True,
        "message": f"已复制帧 {frame_number} 到位置 {insert_index + 1}",
        "copied_frame": copied_frame.to_dict(),
        "total_frames": len(scene.frames),
    }


@tool
def batch_update_frames(
    episode_number: int,
    scene_number: int,
    updates: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    批量更新多个帧。
    
    Args:
        episode_number: 集数
        scene_number: 场景编号
        updates: 更新列表，每项包含:
            - frame_number: 帧编号
            - 其他要更新的字段
        
    Returns:
        批量更新结果
    """
    scene = _find_scene(episode_number, scene_number)
    if not scene:
        return {"error": f"未找到场景: 第{episode_number}集 场景{scene_number}"}
    
    results = []
    for update_item in updates:
        frame_number = update_item.pop("frame_number", None)
        if frame_number is None:
            results.append({"error": "缺少 frame_number"})
            continue
        
        # 调用单帧更新
        result = update_frame.invoke({
            "episode_number": episode_number,
            "scene_number": scene_number,
            "frame_number": frame_number,
            "updates": update_item
        })
        results.append(result)
    
    success_count = sum(1 for r in results if r.get("success"))
    
    return {
        "success": success_count > 0,
        "message": f"成功更新 {success_count}/{len(updates)} 个帧",
        "results": results,
    }


@tool
def update_scene_metadata(
    episode_number: int,
    scene_number: int,
    updates: Dict[str, Any]
) -> Dict[str, Any]:
    """
    更新场景元数据。
    
    Args:
        episode_number: 集数
        scene_number: 场景编号
        updates: 要更新的字段，可包含:
            - scene_heading: 场景标题
            - scene_description: 场景描述
            - characters: 出场角色列表
            - key_emotions: 关键情绪列表
            - transition_in: 入场转场
            - transition_out: 出场转场
        
    Returns:
        更新结果
    """
    scene = _find_scene(episode_number, scene_number)
    if not scene:
        return {"error": f"未找到场景: 第{episode_number}集 场景{scene_number}"}
    
    allowed_fields = [
        "scene_heading", "scene_description", "characters",
        "key_emotions", "transition_in", "transition_out"
    ]
    
    updated_fields = []
    for key, value in updates.items():
        if key in allowed_fields:
            setattr(scene, key, value)
            updated_fields.append(key)
    
    return {
        "success": True,
        "message": f"已更新场景 {scene_number} 的 {len(updated_fields)} 个字段",
        "updated_fields": updated_fields,
    }


@tool
def get_all_frames_in_scene(episode_number: int, scene_number: int) -> Dict[str, Any]:
    """
    获取场景中的所有帧列表（简化版本，用于概览）。
    
    Args:
        episode_number: 集数
        scene_number: 场景编号
        
    Returns:
        帧列表概览
    """
    scene = _find_scene(episode_number, scene_number)
    if not scene:
        return {"error": f"未找到场景: 第{episode_number}集 场景{scene_number}"}
    
    frames_summary = []
    for frame in scene.frames:
        frames_summary.append({
            "frame_number": frame.frame_number,
            "frame_id": frame.frame_id,
            "shot_type": frame.shot_type,
            "camera_movement": frame.camera_movement,
            "duration": frame.duration,
            "frame_type": frame.frame_type,
            "has_dialogue": frame.dialogue is not None,
            "visual_preview": frame.visual_description[:50] + "..." if len(frame.visual_description) > 50 else frame.visual_description,
        })
    
    return {
        "success": True,
        "scene_id": scene.scene_id,
        "scene_heading": scene.scene_heading,
        "total_frames": len(frames_summary),
        "total_duration": scene.total_duration,
        "frames": frames_summary,
    }


@tool
def split_frame(
    episode_number: int,
    scene_number: int,
    frame_number: int,
    split_at_duration: Optional[float] = None
) -> Dict[str, Any]:
    """
    将一帧拆分为两帧。
    
    Args:
        episode_number: 集数
        scene_number: 场景编号
        frame_number: 要拆分的帧编号
        split_at_duration: 在指定时长处拆分（秒），默认为原帧时长的一半
        
    Returns:
        拆分结果
    """
    scene = _find_scene(episode_number, scene_number)
    if not scene:
        return {"error": f"未找到场景: 第{episode_number}集 场景{scene_number}"}
    
    # 查找源帧
    source_frame = None
    source_index = None
    for i, frame in enumerate(scene.frames):
        if frame.frame_number == frame_number:
            source_frame = frame
            source_index = i
            break
    
    if source_frame is None:
        return {"error": f"未找到帧: 第{episode_number}集 场景{scene_number} 帧{frame_number}"}
    
    # 计算拆分时长
    if split_at_duration is None:
        split_at_duration = source_frame.duration / 2
    
    if split_at_duration <= 0 or split_at_duration >= source_frame.duration:
        return {"error": f"拆分时长 {split_at_duration} 无效，必须在 0 到 {source_frame.duration} 之间"}
    
    # 创建第二帧（复制原帧大部分属性）
    second_frame = StoryboardFrame(
        frame_id="",
        frame_number=0,
        scene_number=scene_number,
        episode_number=episode_number,
        shot_type=source_frame.shot_type,
        camera_movement=source_frame.camera_movement,
        movement_direction=source_frame.movement_direction,
        camera_angle=source_frame.camera_angle,
        composition_notes=source_frame.composition_notes,
        visual_description=source_frame.visual_description + " (续)",
        characters_in_frame=source_frame.characters_in_frame.copy(),
        character_positions=source_frame.character_positions.copy(),
        action_description=source_frame.action_description,
        background_description=source_frame.background_description,
        lighting=source_frame.lighting,
        mood=source_frame.mood,
        dialogue=None,  # 对白只保留在第一帧
        dialogue_character=None,
        sound_effects=[],
        music_note=source_frame.music_note,
        duration=source_frame.duration - split_at_duration,
        timing_note="",
        frame_type=source_frame.frame_type,
        notes="(从帧拆分)",
    )
    
    # 更新原帧时长
    source_frame.duration = split_at_duration
    
    # 插入新帧
    scene.frames.insert(source_index + 1, second_frame)
    
    # 重新编号
    _renumber_frames(scene)
    
    # 重新计算总计
    _recalculate_scene_totals(scene)
    episode = _find_episode(episode_number)
    if episode:
        _recalculate_episode_totals(episode)
    
    return {
        "success": True,
        "message": f"已将帧 {frame_number} 拆分为两帧",
        "first_frame": source_frame.to_dict(),
        "second_frame": second_frame.to_dict(),
        "total_frames": len(scene.frames),
    }


@tool
def merge_frames(
    episode_number: int,
    scene_number: int,
    frame_numbers: List[int]
) -> Dict[str, Any]:
    """
    合并多个连续帧为一帧。
    
    Args:
        episode_number: 集数
        scene_number: 场景编号
        frame_numbers: 要合并的帧编号列表（必须是连续的）
        
    Returns:
        合并结果
    """
    scene = _find_scene(episode_number, scene_number)
    if not scene:
        return {"error": f"未找到场景: 第{episode_number}集 场景{scene_number}"}
    
    if len(frame_numbers) < 2:
        return {"error": "至少需要选择2个帧进行合并"}
    
    # 排序帧编号
    frame_numbers = sorted(frame_numbers)
    
    # 检查是否连续
    for i in range(1, len(frame_numbers)):
        if frame_numbers[i] - frame_numbers[i-1] != 1:
            return {"error": "只能合并连续的帧"}
    
    # 查找所有要合并的帧
    frames_to_merge = []
    indices_to_remove = []
    for i, frame in enumerate(scene.frames):
        if frame.frame_number in frame_numbers:
            frames_to_merge.append(frame)
            indices_to_remove.append(i)
    
    if len(frames_to_merge) != len(frame_numbers):
        return {"error": "部分帧不存在"}
    
    # 合并帧数据
    first_frame = frames_to_merge[0]
    
    # 合并时长
    total_duration = sum(f.duration for f in frames_to_merge)
    
    # 合并画面描述
    visual_descriptions = [f.visual_description for f in frames_to_merge if f.visual_description]
    merged_visual = " → ".join(visual_descriptions)
    
    # 合并动作描述
    action_descriptions = [f.action_description for f in frames_to_merge if f.action_description]
    merged_action = " → ".join(action_descriptions)
    
    # 合并对白
    dialogues = []
    for f in frames_to_merge:
        if f.dialogue and f.dialogue_character:
            dialogues.append(f"【{f.dialogue_character}】{f.dialogue}")
    merged_dialogue = " ".join(dialogues) if dialogues else None
    
    # 合并音效
    merged_sfx = []
    for f in frames_to_merge:
        merged_sfx.extend(f.sound_effects)
    
    # 更新第一帧
    first_frame.duration = total_duration
    first_frame.visual_description = merged_visual
    first_frame.action_description = merged_action
    first_frame.dialogue = merged_dialogue
    first_frame.dialogue_character = frames_to_merge[0].dialogue_character
    first_frame.sound_effects = merged_sfx
    first_frame.notes = f"(由 {len(frame_numbers)} 帧合并)"
    
    # 删除其他帧（从后往前删除以保持索引正确）
    for i in reversed(indices_to_remove[1:]):
        scene.frames.pop(i)
    
    # 重新编号
    _renumber_frames(scene)
    
    # 重新计算总计
    _recalculate_scene_totals(scene)
    episode = _find_episode(episode_number)
    if episode:
        _recalculate_episode_totals(episode)
    
    return {
        "success": True,
        "message": f"已合并 {len(frame_numbers)} 帧为 1 帧",
        "merged_frame": first_frame.to_dict(),
        "total_frames": len(scene.frames),
    }


# ============================================================================
# 工具列表
# ============================================================================

STORYBOARD_TOOLS = [
    # 生成工具
    load_inputs,
    get_episode_list,
    generate_episode_storyboard,
    generate_all_storyboards,
    validate_storyboard,
    save_storyboard,
    get_processing_status,
    # 查询工具
    get_scene_storyboard,
    get_frame,
    get_all_frames_in_scene,
    # 管理工具
    update_frame,
    delete_frame,
    add_frame,
    reorder_frames,
    copy_frame,
    batch_update_frames,
    update_scene_metadata,
    split_frame,
    merge_frames,
]


# 分类导出
STORYBOARD_GENERATION_TOOLS = [
    load_inputs,
    get_episode_list,
    generate_episode_storyboard,
    generate_all_storyboards,
    validate_storyboard,
    save_storyboard,
    get_processing_status,
]

STORYBOARD_QUERY_TOOLS = [
    get_scene_storyboard,
    get_frame,
    get_all_frames_in_scene,
]

STORYBOARD_MANAGEMENT_TOOLS = [
    update_frame,
    delete_frame,
    add_frame,
    reorder_frames,
    copy_frame,
    batch_update_frames,
    update_scene_metadata,
    split_frame,
    merge_frames,
]


def create_agent_tools(agent: "StoryboardAgent"):
    """
    创建绑定到指定 agent 的工具列表
    
    Args:
        agent: StoryboardAgent 实例
        
    Returns:
        工具列表
    """
    set_agent(agent)
    return STORYBOARD_TOOLS

