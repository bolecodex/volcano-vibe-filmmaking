import json
from typing import TYPE_CHECKING

try:
    from langchain_core.tools import tool  # type: ignore
except Exception:  # pragma: no cover
    def tool(func=None, **_kwargs):
        if func is None:
            def decorator(f):
                return f
            return decorator
        return func

if TYPE_CHECKING:
    from .agent import StyleAnchorAgent


def create_agent_tools(agent: "StyleAnchorAgent"):
    @tool
    def load_chapters() -> str:
        """加载项目中的所有章节文件，返回章节目录和数量信息。"""
        try:
            result = agent.extractor.load_chapters_from_project()
            agent._log(f"📂 已加载章节目录: {result['chapters_dir']}")
            agent._log(f"   共 {result['chapter_count']} 个章节")
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return f"错误: {str(e)}"

    @tool
    def get_chapter_count() -> str:
        """获取当前已加载的章节数量和已处理章节数量。"""
        return json.dumps(
            {
                "chapter_count": agent.extractor.state.chapter_count,
                "processed_chapters": agent.extractor.state.processed_chapters,
            },
            ensure_ascii=False,
        )

    @tool
    def extract_style_signals_sampled(strategy: str = "auto", max_samples: int = 3) -> str:
        """从抽样章节中提取风格线索。strategy可选auto(首/中/尾)或all(全部)，max_samples为最大抽样数。"""
        result = agent.extractor.extract_style_signals_sampled(strategy=strategy, max_samples=max_samples)
        if "error" in result:
            agent._log(f"❌ 风格线索抽取失败: {result['error']}")
        else:
            agent._log(
                f"✅ 已抽样章节: {result.get('selected')} (成功 {result.get('processed')}, 失败 {result.get('failed')})"
            )
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def draft_style_anchor() -> str:
        """根据已收集的风格线索，生成风格锚点候选。"""
        result = agent.extractor.draft_style_anchor()
        if "error" in result:
            agent._log(f"❌ 生成风格锚点失败: {result['error']}")
        else:
            agent._log("✨ 已生成风格锚点候选")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def validate_style_anchor() -> str:
        """验证当前风格锚点是否符合规范，返回自检结果。"""
        result = agent.extractor.validate_style_anchor()
        agent._log(f"🔍 自检结果: {'通过' if result.get('pass') else '未通过'}")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def fix_style_anchor() -> str:
        """修正未通过验证的风格锚点。"""
        result = agent.extractor.fix_style_anchor()
        if "error" in result:
            agent._log(f"❌ 修正失败: {result['error']}")
        else:
            agent._log("🔧 已尝试修正风格锚点")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def get_current_anchor() -> str:
        """获取当前的风格锚点信息。"""
        anchor = agent.extractor.state.style_anchor
        return json.dumps(anchor.to_dict() if anchor else None, ensure_ascii=False, indent=2)

    @tool
    def save_results(md_filename: str = "整体风格.md") -> str:
        """保存风格锚点结果到JSON和Markdown文件。"""
        result = agent.extractor.save_results(md_filename=md_filename)
        if "error" in result:
            agent._log(f"❌ 保存失败: {result['error']}")
        else:
            agent._log(f"💾 已保存: {result.get('output_file')}")
            agent._log(f"📄 风格锚点文件: {result.get('output_md_file')}")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def run_full_extraction(sample_strategy: str = "auto", max_samples: int = 3) -> str:
        """执行完整的风格提取流程：抽样、生成锚点、验证、修正。"""
        agent._log("🚀 开始整体风格提取流程")
        result = agent.extractor.run_full_extraction(sample_strategy=sample_strategy, max_samples=max_samples)
        if result.get("validation", {}).get("pass"):
            agent._log("✅ 风格锚点已通过自检")
        else:
            agent._log("⚠️ 风格锚点未通过自检，可继续 fix_style_anchor 或人工调整")
        return json.dumps(result, ensure_ascii=False, indent=2)

    # ========================================================================
    # 基于世界观数据的新工具（方案 A+C）
    # ========================================================================

    @tool
    def check_dependencies() -> str:
        """检查风格提取的依赖项（世界观数据、角色数据、章节文件），返回推荐的处理模式。"""
        result = agent.extractor.check_dependencies()
        agent._log(f"📋 依赖检查完成，推荐模式: {result.get('recommended_mode')}")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def load_worldbuilding_data() -> str:
        """加载世界观数据（worldbuilding.json），用于基于世界观的风格推理。"""
        result = agent.extractor.load_worldbuilding_data()
        if result.get("success"):
            agent._log(f"🌍 已加载世界观数据: 类型={result.get('novel_type')}, 地点={result.get('locations_count')}个")
        else:
            agent._log(f"❌ 加载世界观失败: {result.get('error')}")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def load_character_visuals() -> str:
        """加载角色视觉档案（characters.json），提取角色的视觉特征用于风格推理。"""
        result = agent.extractor.load_character_visuals()
        if result.get("success"):
            agent._log(f"👥 已加载角色视觉: 总数={result.get('total_characters')}, 有视觉档案={result.get('characters_with_visual')}")
        else:
            agent._log(f"⚠️ 角色数据未找到（可选）: {result.get('error')}")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def synthesize_from_worldbuilding() -> str:
        """基于已加载的世界观数据合成风格锚点。需要先调用 load_worldbuilding_data。"""
        result = agent.extractor.synthesize_from_worldbuilding()
        if "error" in result:
            agent._log(f"❌ 合成失败: {result['error']}")
        else:
            agent._log(f"✨ 已合成风格锚点: {result.get('anchor_line')}")
            agent._log(f"   来源: worldbuilding, 小说类型: {result.get('novel_type')}")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def run_worldbuilding_extraction() -> str:
        """执行基于世界观的完整风格提取流程（推荐）：加载世界观→加载角色→合成锚点→验证→修正。"""
        agent._log("🚀 开始基于世界观的风格提取流程")
        result = agent.extractor.run_worldbuilding_extraction()
        if result.get("success"):
            if result.get("validation", {}).get("pass"):
                agent._log("✅ 风格锚点已通过自检")
            else:
                agent._log("⚠️ 风格锚点未通过自检，可继续 fix_style_anchor 或人工调整")
        else:
            agent._log(f"❌ 提取失败: {result.get('error')}")
        return json.dumps(result, ensure_ascii=False, indent=2)

    # ========================================================================
    # 产物管理工具（增删改查）
    # ========================================================================

    @tool
    def load_saved_anchor() -> str:
        """加载已保存的风格锚点数据。从 style_anchor.json 文件加载。"""
        result = agent.extractor.load_saved_anchor()
        if result.get("success"):
            agent._log(f"📂 已加载风格锚点: 来源={result.get('source')}")
        else:
            agent._log(f"❌ 加载失败: {result.get('error')}")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def get_style_anchor() -> str:
        """获取当前风格锚点（优先从内存，否则从文件加载）。"""
        result = agent.extractor.get_style_anchor()
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def update_anchor_line(new_anchor_line: str) -> str:
        """更新风格锚点句。new_anchor_line 为新的锚点句（25-60字中文）。"""
        result = agent.extractor.update_anchor_line(new_anchor_line)
        if result.get("success"):
            agent._log(f"✅ 锚点句已更新")
        else:
            agent._log(f"❌ 更新失败: {result.get('error')}")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def update_dimension(dimension_key: str, dimension_value: str) -> str:
        """更新单个风格维度。dimension_key 可选: main_style, art_mother, linework, coloring_texture, lighting, color_palette, clarity_detail。"""
        result = agent.extractor.update_dimension(dimension_key, dimension_value)
        if result.get("success"):
            agent._log(f"✅ 维度 {dimension_key} 已更新")
        else:
            agent._log(f"❌ 更新失败: {result.get('error')}")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def update_confidence(confidence: float) -> str:
        """更新风格锚点的置信度（0.0-1.0）。"""
        result = agent.extractor.update_confidence(confidence)
        if result.get("success"):
            agent._log(f"✅ 置信度已更新为 {confidence}")
        else:
            agent._log(f"❌ 更新失败: {result.get('error')}")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def delete_style_anchor() -> str:
        """删除风格锚点数据（包括 JSON 和 MD 文件）。"""
        result = agent.extractor.delete_style_anchor()
        if result.get("success"):
            agent._log(f"🗑️ 风格锚点已删除")
        else:
            agent._log(f"❌ 删除失败: {result.get('error')}")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def regenerate_anchor_line() -> str:
        """基于当前维度使用 LLM 重新生成锚点句。"""
        result = agent.extractor.regenerate_anchor_line()
        if result.get("success"):
            agent._log(f"✨ 锚点句已重新生成: {result.get('new_anchor_line')}")
        else:
            agent._log(f"❌ 重新生成失败: {result.get('error')}")
        return json.dumps(result, ensure_ascii=False, indent=2)

    @tool
    def get_style_anchor_status() -> str:
        """获取风格锚点的状态信息（是否存在、文件路径、修改时间等）。"""
        result = agent.extractor.get_style_anchor_status()
        return json.dumps(result, ensure_ascii=False, indent=2)

    return [
        # 原有工具（章节抽样模式）
        load_chapters,
        get_chapter_count,
        extract_style_signals_sampled,
        draft_style_anchor,
        validate_style_anchor,
        fix_style_anchor,
        get_current_anchor,
        save_results,
        run_full_extraction,
        # 新增工具（世界观模式）
        check_dependencies,
        load_worldbuilding_data,
        load_character_visuals,
        synthesize_from_worldbuilding,
        run_worldbuilding_extraction,
        # 产物管理工具（增删改查）
        load_saved_anchor,
        get_style_anchor,
        update_anchor_line,
        update_dimension,
        update_confidence,
        delete_style_anchor,
        regenerate_anchor_line,
        get_style_anchor_status,
    ]
