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

    return [
        load_chapters,
        get_chapter_count,
        extract_style_signals_sampled,
        draft_style_anchor,
        validate_style_anchor,
        fix_style_anchor,
        get_current_anchor,
        save_results,
        run_full_extraction,
    ]
