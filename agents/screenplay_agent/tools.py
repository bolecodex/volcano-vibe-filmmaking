"""
🔧 剧本编剧Agent 工具函数

为 DeepAgent 提供的工具函数：
- 加载输入数据
- 策略选择
- 章节场景提取
- 全局优化
- 集数划分
- 保存输出
"""

from typing import Dict, Any, List, Optional
from functools import wraps

from core.state import OutputManager
from .extractor import ScreenplayExtractor
from core.domain import ScreenplayConfig, ScreenplayState


# 全局提取器实例（将由 Agent 设置）
_extractor: Optional[ScreenplayExtractor] = None


def set_extractor(extractor: ScreenplayExtractor):
    """设置全局提取器实例"""
    global _extractor
    _extractor = extractor


def get_extractor() -> ScreenplayExtractor:
    """获取全局提取器实例"""
    if _extractor is None:
        raise ValueError("提取器未初始化，请先调用 set_extractor()")
    return _extractor


def tool_wrapper(func):
    """工具函数装饰器，确保返回格式一致"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            result = func(*args, **kwargs)
            if isinstance(result, dict):
                if "error" in result:
                    return {"success": False, **result}
                return {"success": True, **result}
            return {"success": True, "data": result}
        except Exception as e:
            return {"success": False, "error": str(e)}
    return wrapper


# ============================================================================
# 数据加载工具
# ============================================================================

@tool_wrapper
def load_input_data() -> Dict[str, Any]:
    """
    加载Phase1分析数据
    
    加载章节、人物、叙事结构、世界观等数据，作为剧本创作的输入。
    
    Returns:
        加载结果:
        - chapters: 是否成功加载章节
        - characters: 是否成功加载人物数据
        - narrative: 是否成功加载叙事结构
        - worldbuilding: 是否成功加载世界观
        - chapter_count: 章节总数
        - total_chars: 总字数
    """
    extractor = get_extractor()
    return extractor.load_input_data()


@tool_wrapper
def get_processing_state() -> Dict[str, Any]:
    """
    获取当前处理状态
    
    返回剧本创作的当前进度和状态信息。
    
    Returns:
        状态信息:
        - chapter_count: 章节总数
        - processed_chapters: 已处理章节数
        - strategy: 当前策略
        - batch_mode: 分批模式
        - current_layer: 当前处理层级
        - episodes_generated: 已生成集数
    """
    extractor = get_extractor()
    return extractor.state.get_summary()


# ============================================================================
# 配置和策略工具
# ============================================================================

@tool_wrapper
def set_screenplay_config(config_dict: Dict[str, Any]) -> Dict[str, Any]:
    """
    设置剧本创作配置
    
    根据用户需求设置剧本配置参数。
    
    Args:
        config_dict: 配置字典，可包含:
            - target_episodes: 目标集数 (默认12)
            - episode_duration: 单集时长分钟 (默认24)
            - adaptation_style: 改编风格 (faithful/condensed/expanded/reimagined)
            - tone: 基调 (faithful_to_source/darker/lighter/balanced)
            - pacing_preference: 节奏 (fast/moderate/slow)
            - focus_areas: 重点领域列表
            - main_characters: 指定主角列表
            - age_rating: 年龄分级 (all_ages/teen/mature)
            - include_camera_notes: 是否包含镜头建议
            - include_music_notes: 是否包含配乐建议
            - parallel_processing: 是否并行处理
    
    Returns:
        配置结果
    """
    extractor = get_extractor()
    config = ScreenplayConfig.from_dict(config_dict)
    extractor.set_config(config)
    return {
        "config": config.to_dict(),
        "message": "配置已设置"
    }


@tool_wrapper
def select_processing_strategy() -> Dict[str, Any]:
    """
    选择处理策略
    
    根据章节数量、目标集数等参数，自动选择最优的处理策略。
    
    策略类型:
    - COMPRESSED: 高度压缩（压缩比>3），每章1-2个关键场景
    - STANDARD: 标准处理（压缩比0.5-3），每章2-5个场景
    - EXPANDED: 扩展处理（压缩比<0.5），每章5-10个场景
    
    Returns:
        策略选择结果:
        - strategy: 选择的策略
        - reason: 选择理由
        - parameters: 建议参数
        - compression_ratio: 压缩比
    """
    extractor = get_extractor()
    return extractor.select_strategy()


# ============================================================================
# 上下文管理工具
# ============================================================================

@tool_wrapper
def evaluate_context_requirements() -> Dict[str, Any]:
    """
    评估上下文需求
    
    评估输入数据的规模，判断是否需要分批处理。
    
    Returns:
        评估结果:
        - chapter_count: 章节数
        - total_chars: 总字数
        - estimated_tokens: 估算token数
        - risk_level: 风险等级 (low/medium/high)
        - batch_mode: 建议的分批模式
    """
    extractor = get_extractor()
    return extractor.evaluate_context_size()


@tool_wrapper
def plan_processing_batches() -> Dict[str, Any]:
    """
    规划分批处理
    
    根据上下文限制，将章节划分为处理批次。
    
    Returns:
        批次规划:
        - batch_count: 批次数量
        - batches: 批次列表，每个包含章节范围
    """
    extractor = get_extractor()
    batches = extractor.plan_processing_batches()
    return {
        "batch_count": len(batches),
        "batches": [b.to_dict() for b in batches]
    }


@tool_wrapper
def load_context_summaries() -> Dict[str, Any]:
    """
    加载上下文摘要
    
    从世界观分析结果中提取摘要信息，用于辅助剧本创作。
    
    Returns:
        摘要数据:
        - chapter_summaries_count: 章节摘要数量
        - arc_summaries_count: 故事弧摘要数量
        - has_global_summary: 是否有全局摘要
    """
    extractor = get_extractor()
    result = extractor.load_worldbuilding_summaries()
    return {
        "chapter_summaries_count": len(result.get("chapter_summaries", {})),
        "arc_summaries_count": len(result.get("arc_summaries", [])),
        "has_global_summary": bool(result.get("global_summary")),
    }


# ============================================================================
# 章节提取工具
# ============================================================================

@tool_wrapper
def extract_scenes_from_chapter(chapter_index: int) -> Dict[str, Any]:
    """
    从单个章节提取场景
    
    将指定章节的小说内容转换为剧本场景。
    
    Args:
        chapter_index: 章节索引（从0开始）
    
    Returns:
        提取结果:
        - chapter_index: 章节索引
        - scenes_count: 提取的场景数量
        - summary: 章节摘要
        - key_events: 关键事件列表
    """
    extractor = get_extractor()
    return extractor.extract_chapter_scenes(chapter_index)


@tool_wrapper
def extract_scenes_from_all_chapters(
    max_concurrency: int = 20,
    max_retries: int = 2
) -> Dict[str, Any]:
    """
    从所有章节提取场景
    
    批量处理所有章节，提取剧本场景。支持并发处理。
    
    Args:
        max_concurrency: 最大并发数 (默认20)
        max_retries: 失败重试次数 (默认2)
    
    Returns:
        提取结果:
        - total_chapters: 总章节数
        - processed: 成功处理数
        - failed: 失败数
        - total_scenes: 总场景数
        - failed_chapters: 失败章节列表
    """
    extractor = get_extractor()
    return extractor.extract_all_chapters(max_concurrency, max_retries)


@tool_wrapper
def extract_scenes_from_batch(batch_index: int) -> Dict[str, Any]:
    """
    从指定批次提取场景
    
    处理指定批次的章节，适用于分批处理模式。
    
    Args:
        batch_index: 批次索引
    
    Returns:
        批次处理结果
    """
    extractor = get_extractor()
    
    if batch_index >= len(extractor.state.processing_batches):
        return {"error": f"批次索引 {batch_index} 超出范围"}
    
    batch = extractor.state.processing_batches[batch_index]
    results = {
        "batch_index": batch_index,
        "chapter_range": batch.chapter_range,
        "processed": 0,
        "failed": 0,
        "total_scenes": 0,
    }
    
    for chapter_idx in batch.chapter_indices:
        result = extractor.extract_chapter_scenes(chapter_idx)
        if "error" not in result:
            results["processed"] += 1
            results["total_scenes"] += result.get("scenes_count", 0)
        else:
            results["failed"] += 1
    
    batch.is_processed = True
    batch.scenes_count = results["total_scenes"]
    
    return results


# ============================================================================
# 全局优化工具
# ============================================================================

@tool_wrapper
def optimize_scenes_globally() -> Dict[str, Any]:
    """
    全局场景优化
    
    对所有提取的场景进行全局优化:
    - 重新分配全局编号
    - 设计转场
    - 处理平行叙事
    - 统计角色和地点
    
    Returns:
        优化结果:
        - total_scenes: 总场景数
        - transitions_count: 转场数量
        - characters_count: 角色数量
        - locations_count: 地点数量
    """
    extractor = get_extractor()
    return extractor.optimize_scenes_globally()


@tool_wrapper
def get_extracted_scenes_summary() -> Dict[str, Any]:
    """
    获取已提取场景的摘要
    
    返回当前已提取场景的统计信息。
    
    Returns:
        场景摘要:
        - chapters_processed: 已处理章节数
        - total_scenes: 总场景数
        - scenes_by_chapter: 各章节场景数
        - key_scenes_count: 关键场景数
    """
    extractor = get_extractor()
    state = extractor.state
    
    scenes_by_chapter = {}
    key_count = 0
    total_scenes = 0
    
    for chapter_idx, chapter_data in state.chapter_scenes.items():
        count = len(chapter_data.scenes)
        scenes_by_chapter[chapter_idx] = count
        total_scenes += count
        key_count += sum(1 for s in chapter_data.scenes if s.importance == "key")
    
    return {
        "chapters_processed": len(state.processed_chapters),
        "total_scenes": total_scenes,
        "scenes_by_chapter": scenes_by_chapter,
        "key_scenes_count": key_count,
    }


# ============================================================================
# 集数划分工具
# ============================================================================

@tool_wrapper
def divide_into_episodes() -> Dict[str, Any]:
    """
    划分集数
    
    将优化后的场景划分为动漫集数，考虑:
    - 时长限制
    - 节奏控制
    - 集末悬念
    
    Returns:
        划分结果:
        - episodes_count: 集数
        - total_scenes: 总场景数
        - avg_scenes_per_episode: 平均每集场景数
        - episode_summaries: 各集摘要
    """
    extractor = get_extractor()
    return extractor.divide_into_episodes()


@tool_wrapper
def get_episode_details(episode_number: int) -> Dict[str, Any]:
    """
    获取单集详情
    
    获取指定集数的详细信息。
    
    Args:
        episode_number: 集数（从1开始）
    
    Returns:
        集详情
    """
    extractor = get_extractor()
    
    for episode in extractor.state.episodes:
        if episode.episode_number == episode_number:
            return {
                "episode": episode.to_dict(),
            }
    
    return {"error": f"未找到第 {episode_number} 集"}


@tool_wrapper
def adjust_episode_boundary(
    episode_number: int,
    new_scene_range: List[int]
) -> Dict[str, Any]:
    """
    调整集边界
    
    手动调整某集的场景范围。
    
    Args:
        episode_number: 集数
        new_scene_range: 新的场景范围 [start, end]
    
    Returns:
        调整结果
    """
    extractor = get_extractor()
    
    # 找到对应的集
    target_episode = None
    for episode in extractor.state.episodes:
        if episode.episode_number == episode_number:
            target_episode = episode
            break
    
    if not target_episode:
        return {"error": f"未找到第 {episode_number} 集"}
    
    # 获取新范围内的场景
    all_scenes = extractor.state.optimized_scenes
    new_scenes = [
        s for s in all_scenes 
        if new_scene_range[0] <= s.global_scene_number <= new_scene_range[1]
    ]
    
    target_episode.scenes = new_scenes
    extractor._update_episode_stats(target_episode)
    
    return {
        "episode_number": episode_number,
        "new_scene_count": len(new_scenes),
        "estimated_duration": target_episode.episode_stats.estimated_duration,
    }


# ============================================================================
# 输出工具
# ============================================================================

@tool_wrapper
def save_screenplay() -> Dict[str, Any]:
    """
    保存剧本
    
    将生成的剧本保存为JSON文件。
    
    Returns:
        保存结果:
        - screenplay_file: 剧本文件路径
        - episodes_dir: 分集文件目录
        - total_episodes: 总集数
        - total_scenes: 总场景数
    """
    extractor = get_extractor()
    return extractor.save_screenplay()


@tool_wrapper
def generate_screenplay_report() -> Dict[str, Any]:
    """
    生成剧本报告
    
    生成剧本创作的统计报告。
    
    Returns:
        报告数据
    """
    extractor = get_extractor()
    state = extractor.state
    
    # 统计信息
    total_scenes = len(state.optimized_scenes)
    total_dialogues = sum(len(s.dialogues) for s in state.optimized_scenes)
    total_duration = sum(s.estimated_duration for s in state.optimized_scenes)
    
    # 角色统计
    character_stats = {}
    for char_name, char_info in state.characters_in_screenplay.items():
        character_stats[char_name] = {
            "scenes": char_info.total_scenes,
            "dialogues": char_info.total_dialogues,
        }
    
    # 各集统计
    episode_stats = []
    for ep in state.episodes:
        episode_stats.append({
            "episode": ep.episode_number,
            "title": ep.title,
            "scenes": ep.episode_stats.scene_count,
            "dialogues": ep.episode_stats.dialogue_count,
            "duration": ep.episode_stats.estimated_duration,
        })
    
    return {
        "summary": {
            "total_episodes": len(state.episodes),
            "total_scenes": total_scenes,
            "total_dialogues": total_dialogues,
            "total_duration_minutes": round(total_duration, 1),
            "strategy": state.strategy.value if state.strategy else None,
            "batch_mode": state.batch_mode.value if state.batch_mode else None,
        },
        "character_stats": character_stats,
        "episode_stats": episode_stats,
        "locations_count": len(state.locations_used),
        "adaptation_log_count": len(state.adaptation_log),
    }


# ============================================================================
# 完整流程工具
# ============================================================================

@tool_wrapper
def process_complete_screenplay(config_dict: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    执行完整剧本创作流程
    
    一键执行完整的剧本创作流程:
    1. 加载数据
    2. 选择策略
    3. 规划分批
    4. 提取场景
    5. 全局优化
    6. 划分集数
    7. 保存输出
    
    Args:
        config_dict: 可选的配置字典
    
    Returns:
        完整流程结果
    """
    extractor = get_extractor()
    
    config = None
    if config_dict:
        config = ScreenplayConfig.from_dict(config_dict)
    
    return extractor.process_all(config)


# ============================================================================
# 工具列表（用于 Agent 注册）
# ============================================================================

SCREENPLAY_TOOLS = [
    # 数据加载
    load_input_data,
    get_processing_state,
    
    # 配置和策略
    set_screenplay_config,
    select_processing_strategy,
    
    # 上下文管理
    evaluate_context_requirements,
    plan_processing_batches,
    load_context_summaries,
    
    # 章节提取
    extract_scenes_from_chapter,
    extract_scenes_from_all_chapters,
    extract_scenes_from_batch,
    
    # 全局优化
    optimize_scenes_globally,
    get_extracted_scenes_summary,
    
    # 集数划分
    divide_into_episodes,
    get_episode_details,
    adjust_episode_boundary,
    
    # 输出
    save_screenplay,
    generate_screenplay_report,
    
    # 完整流程
    process_complete_screenplay,
]


def get_tools_descriptions() -> List[Dict[str, str]]:
    """获取所有工具的描述信息"""
    descriptions = []
    for tool in SCREENPLAY_TOOLS:
        descriptions.append({
            "name": tool.__name__,
            "description": tool.__doc__.strip() if tool.__doc__ else "",
        })
    return descriptions

