from __future__ import annotations

from typing import Any, Dict, Optional

from core.config import LLMConfig, create_llm, get_llm_config
from core.state import ArtifactType, OutputManager
from .extractor import StyleAnchorExtractor
from core.domain import StyleAnchorState
from .prompts import AGENT_SYSTEM_PROMPT
from .tools import create_agent_tools


class StyleAnchorAgent:
    def __init__(
        self,
        output_manager: Optional[OutputManager] = None,
        work_dir: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
    ):
        self.verbose = verbose

        if output_manager:
            self.output_manager = output_manager
        else:
            self.output_manager = OutputManager(work_dir)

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

        self.extractor = StyleAnchorExtractor(output_manager=self.output_manager)
        self.extractor.set_llm(self.llm)

        self.messages: list = []
        self._create_agent()

    def _log(self, message: str):
        if self.verbose:
            print(message)
        self.messages.append(message)

    def _create_agent(self):
        from deepagents import create_deep_agent
        from deepagents.backends import FilesystemBackend

        tools = create_agent_tools(self)
        backend = FilesystemBackend(root_dir=str(self.output_manager.root_dir))
        self.agent = create_deep_agent(
            model=self.llm,
            tools=tools,
            system_prompt=AGENT_SYSTEM_PROMPT,
            backend=backend,
        )

    def process(self) -> Dict[str, Any]:
        from langchain_core.messages import HumanMessage

        self._log("\n" + "=" * 60)
        self._log("🎨 整体风格提取 DeepAgent 启动")
        self._log("=" * 60)

        if not self.output_manager.is_initialized:
            return {"success": False, "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"}

        self.extractor.state = StyleAnchorState()
        self.messages = []

        task = """从章节中提取整体风格锚点。

执行步骤建议:
1. load_chapters 加载章节
2. extract_style_signals_sampled 抽样抽取风格线索
3. draft_style_anchor 生成锚点
4. validate_style_anchor 自检
5. fix_style_anchor 必要时修正
6. save_results 保存结果

开始处理。"""

        result = self.agent.invoke({"messages": [HumanMessage(content=task)]})

        return {
            "success": True,
            "state": self.extractor.state.to_dict(),
            "agent_response": result,
        }

    def process_quick(self, sample_strategy: str = "auto", max_samples: int = 3) -> Dict[str, Any]:
        self._log("\n" + "=" * 60)
        self._log("🎨 整体风格提取 - 快速模式")
        self._log("=" * 60)

        if not self.output_manager.is_initialized:
            self._log("❌ 项目未初始化，请先使用 ChapterSplitterAgent 分割章节")
            return {"success": False, "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"}

        self.extractor.state = StyleAnchorState()
        self.messages = []

        try:
            self._log("\n📂 Step 1: 加载章节...")
            load_result = self.extractor.load_chapters_from_project()
            self._log(f"   ✅ 已加载 {load_result['chapter_count']} 个章节")

            self._log("\n🔎 Step 2: 抽样抽取风格线索...")
            signals_result = self.extractor.extract_style_signals_sampled(
                strategy=sample_strategy, max_samples=max_samples
            )
            if "error" in signals_result:
                return {"success": False, "error": signals_result["error"], "state": self.extractor.state.to_dict()}
            self._log(
                f"   ✅ 抽样章节 {signals_result.get('selected')} (成功 {signals_result.get('processed')}, 失败 {signals_result.get('failed')})"
            )

            self._log("\n🧩 Step 3: 生成风格锚点...")
            draft_result = self.extractor.draft_style_anchor()
            if "error" in draft_result:
                return {"success": False, "error": draft_result["error"], "state": self.extractor.state.to_dict()}
            self._log(f"   ✅ 候选锚点: {draft_result.get('anchor_line')}")

            self._log("\n🔍 Step 4: 自检与修正...")
            for i in range(3):
                v = self.extractor.validate_style_anchor()
                if v.get("pass"):
                    self._log("   ✅ 自检通过")
                    break
                self._log(f"   ⚠️ 未通过(第{i+1}次): {v.get('violations')}")
                self.extractor.fix_style_anchor()

            v_final = self.extractor.validate_style_anchor()

            self._log("\n💾 Step 5: 保存结果...")
            save_result = self.extractor.save_results(md_filename="整体风格.md")
            if "error" in save_result:
                return {"success": False, "error": save_result["error"], "state": self.extractor.state.to_dict()}

            self._log(f"   ✅ JSON: {save_result.get('output_file')}")
            self._log(f"   ✅ MD:  {save_result.get('output_md_file')}")

            return {
                "success": True,
                "output_file": save_result.get("output_file"),
                "output_md_file": save_result.get("output_md_file"),
                "validation": v_final,
                "state": self.extractor.state.to_dict(),
            }
        except Exception as e:
            self._log(f"\n❌ 处理失败: {str(e)}")
            return {"success": False, "error": str(e), "state": self.extractor.state.to_dict()}
