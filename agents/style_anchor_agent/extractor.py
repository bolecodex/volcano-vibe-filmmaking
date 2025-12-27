from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.state import ArtifactType, OutputManager
from core.domain import StyleAnchor, StyleAnchorState
from .prompts import (
    STYLE_ANCHOR_DRAFT_PROMPT,
    STYLE_ANCHOR_FIX_PROMPT,
    STYLE_ANCHOR_VALIDATE_PROMPT,
    STYLE_SIGNAL_EXTRACT_PROMPT,
)


class StyleAnchorExtractor:
    def __init__(self, output_manager: OutputManager, llm: Any = None):
        self.output_manager = output_manager
        self.llm = llm
        self.state = StyleAnchorState()
        self.max_chapter_chars = 8000

    def set_llm(self, llm: Any):
        self.llm = llm

    def _ensure_llm(self):
        if self.llm is None:
            raise ValueError("LLM 未设置，请先调用 set_llm() 或在初始化时传入")

    def load_chapters_from_project(self) -> Dict[str, Any]:
        chapters_dir = self.output_manager.root_dir / "phase1_analysis" / "chapters"
        if not chapters_dir.exists():
            raise ValueError(f"章节目录不存在: {chapters_dir}，请先使用 ChapterSplitterAgent 分割章节")
        return self.load_chapters_dir(str(chapters_dir))

    def load_chapters_dir(self, chapters_dir: str) -> Dict[str, Any]:
        path = Path(chapters_dir)
        if not path.exists():
            raise ValueError(f"目录不存在: {chapters_dir}")

        # 支持 .txt 和 .md 两种格式
        chapter_files = sorted(path.glob("chapter_*.txt"))
        if not chapter_files:
            chapter_files = sorted(path.glob("chapter_*.md"))
        if not chapter_files:
            raise ValueError(f"未找到章节文件: {chapters_dir}")

        self.state.chapters_dir = str(path)
        self.state.chapter_count = len(chapter_files)
        self.state.processed_chapters = 0

        return {
            "chapters_dir": str(path),
            "chapter_count": len(chapter_files),
        }

    def read_chapter(self, chapter_index: int) -> Optional[str]:
        if not self.state.chapters_dir:
            return None
        # 支持 .txt 和 .md 两种格式
        chapter_file = Path(self.state.chapters_dir) / f"chapter_{chapter_index:03d}.txt"
        if not chapter_file.exists():
            chapter_file = Path(self.state.chapters_dir) / f"chapter_{chapter_index:03d}.md"
        if not chapter_file.exists():
            return None
        return chapter_file.read_text(encoding="utf-8")

    def read_all_chapters(self) -> List[Tuple[int, str]]:
        if not self.state.chapters_dir:
            return []
        path = Path(self.state.chapters_dir)
        chapters: List[Tuple[int, str]] = []
        # 支持 .txt 和 .md 两种格式
        chapter_files = sorted(path.glob("chapter_*.txt"))
        if not chapter_files:
            chapter_files = sorted(path.glob("chapter_*.md"))
        for chapter_file in chapter_files:
            match = re.search(r"chapter_(\d+)\.(txt|md)", chapter_file.name)
            if not match:
                continue
            index = int(match.group(1))
            chapters.append((index, chapter_file.read_text(encoding="utf-8")))
        return chapters

    def _truncate_content(self, content: str, max_chars: int) -> str:
        if len(content) <= max_chars:
            return content
        half = max_chars // 2
        return content[:half] + "\n\n... [内容过长已截断] ...\n\n" + content[-half:]

    def _call_llm(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        self._ensure_llm()

        try:
            from langchain_core.messages import HumanMessage, SystemMessage  # type: ignore
        except Exception as e:
            raise ImportError(
                "缺少依赖：langchain-core。请安装后再使用 LLM 能力（例如：pip install langchain-core）。"
            ) from e
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        response = self.llm.invoke(messages)
        return response.content

    def _parse_json_response(self, response: str) -> Any:
        content = response.strip()
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.split("```")[1].split("```")[0].strip()

        start_brace = content.find("{")
        start_bracket = content.find("[")

        if start_bracket >= 0 and (start_brace < 0 or start_bracket < start_brace):
            end = content.rfind("]") + 1
            content = content[start_bracket:end]
        elif start_brace >= 0:
            end = content.rfind("}") + 1
            content = content[start_brace:end]

        return json.loads(content)

    def select_sample_indices(self, strategy: str = "auto", max_samples: int = 3) -> List[int]:
        if not self.state.chapters_dir:
            return []

        path = Path(self.state.chapters_dir)
        existing_indices: List[int] = []
        # 支持 .txt 和 .md 两种格式
        chapter_files = sorted(path.glob("chapter_*.txt"))
        if not chapter_files:
            chapter_files = sorted(path.glob("chapter_*.md"))
        for chapter_file in chapter_files:
            match = re.search(r"chapter_(\d+)\.(txt|md)", chapter_file.name)
            if match:
                existing_indices.append(int(match.group(1)))

        if not existing_indices:
            return []

        existing_indices = sorted(set(existing_indices))

        if strategy == "all":
            return existing_indices

        if len(existing_indices) == 1:
            return [existing_indices[0]]

        first = existing_indices[0]
        last = existing_indices[-1]
        mid = existing_indices[len(existing_indices) // 2]

        indices = [first, mid, last]
        unique: List[int] = []
        for i in indices:
            if i not in unique:
                unique.append(i)
        return unique[:max_samples]

    def extract_style_signals(self, chapter_index: int, content: Optional[str] = None) -> Dict[str, Any]:
        if content is None:
            content = self.read_chapter(chapter_index)
            if not content:
                return {"error": f"无法读取章节 {chapter_index}", "chapter_index": chapter_index}

        truncated = self._truncate_content(content, self.max_chapter_chars)
        prompt = STYLE_SIGNAL_EXTRACT_PROMPT.format(chapter_content=truncated)

        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            self.state.processed_chapters += 1
            sample = {"chapter_index": chapter_index, "signals": data}
            self.state.samples.append(sample)
            return sample
        except Exception as e:
            msg = f"章节 {chapter_index} 风格线索抽取失败: {str(e)}"
            self.state.errors.append(msg)
            return {"error": str(e), "chapter_index": chapter_index}

    def extract_style_signals_sampled(self, strategy: str = "auto", max_samples: int = 3) -> Dict[str, Any]:
        indices = self.select_sample_indices(strategy=strategy, max_samples=max_samples)
        if not indices:
            return {"error": "没有章节可抽样"}

        chapters_map = dict(self.read_all_chapters())
        results = {"selected": indices, "processed": 0, "failed": 0, "samples": []}

        for idx in indices:
            content = chapters_map.get(idx)
            r = self.extract_style_signals(idx, content=content)
            if "error" in r:
                results["failed"] += 1
            else:
                results["processed"] += 1
                results["samples"].append(r)

        return results

    def draft_style_anchor(self) -> Dict[str, Any]:
        if not self.state.samples:
            return {"error": "没有风格线索，请先抽取风格线索"}

        signals = [s.get("signals") for s in self.state.samples]
        prompt = STYLE_ANCHOR_DRAFT_PROMPT.format(
            signals_json=json.dumps(signals, ensure_ascii=False, indent=2)
        )

        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            anchor_line = (data.get("anchor_line") or "").strip()
            dimensions = data.get("dimensions") or {}
            confidence = data.get("confidence")

            anchor = StyleAnchor(
                anchor_line=anchor_line,
                dimensions=dimensions,
                confidence=confidence,
                source_scope=self._build_source_scope(),
            )
            self.state.style_anchor = anchor
            return anchor.to_dict()
        except Exception as e:
            msg = f"生成风格锚点失败: {str(e)}"
            self.state.errors.append(msg)
            return {"error": str(e)}

    def _build_source_scope(self) -> str:
        indices = [s.get("chapter_index") for s in self.state.samples if "chapter_index" in s]
        return f"sampled_chapters={indices}"

    def _basic_validate_anchor_line(self, anchor_line: str) -> Dict[str, Any]:
        violations: List[str] = []
        missing_dimensions: List[str] = []

        line = (anchor_line or "").strip()
        if not line:
            violations.append("锚点为空")
            return {"pass": False, "violations": violations, "missing_dimensions": missing_dimensions}

        if "\n" in line or "\r" in line:
            violations.append("锚点必须为单行")

        length = len(line)
        if length < 25 or length > 60:
            violations.append("锚点字数需在25-60之间")

        lower = line.lower()
        banned_tokens = [
            "seed",
            "cfg",
            "sampler",
            "steps",
            "sdxl",
            "stable diffusion",
            "prompt",
        ]
        if any(t in lower for t in banned_tokens):
            violations.append("包含疑似模型参数/英文参数串")

        if re.search(r"\b\d{3,4}x\d{3,4}\b", lower):
            violations.append("包含疑似分辨率参数")

        ascii_ratio = 0.0
        if line:
            ascii_ratio = sum(1 for ch in line if ord(ch) < 128) / len(line)
        if ascii_ratio > 0.25:
            violations.append("英文字符占比过高，疑似英文tag堆叠")

        required = [
            ("main_style", ["二次元", "国漫", "写实", "3d", "水墨", "手绘"]),
            ("lighting", ["光", "高键", "低键", "霓虹", "冷", "暖"]),
            ("color", ["饱和", "配色", "冷暖", "灰"]),
            ("detail", ["细节", "高清", "中等"]),
        ]
        for key, hints in required:
            if not any(h in line for h in hints):
                missing_dimensions.append(key)

        return {
            "pass": len(violations) == 0,
            "violations": violations,
            "missing_dimensions": missing_dimensions,
        }

    def validate_style_anchor(self, anchor_line: Optional[str] = None) -> Dict[str, Any]:
        if anchor_line is None:
            if not self.state.style_anchor:
                return {"error": "没有当前锚点可验证"}
            anchor_line = self.state.style_anchor.anchor_line

        basic = self._basic_validate_anchor_line(anchor_line)

        llm_pass = True
        llm_violations: List[str] = []
        llm_missing: List[str] = []
        llm_fix: List[str] = []

        try:
            prompt = STYLE_ANCHOR_VALIDATE_PROMPT.format(anchor_line=anchor_line)
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            llm_pass = bool(data.get("pass", True))
            llm_violations = data.get("violations") or []
            llm_missing = data.get("missing_dimensions") or []
            llm_fix = data.get("fix_suggestions") or []
        except Exception as e:
            self.state.errors.append(f"LLM自检失败: {str(e)}")

        merged_violations = list(dict.fromkeys((basic.get("violations") or []) + llm_violations))
        merged_missing = list(dict.fromkeys((basic.get("missing_dimensions") or []) + llm_missing))

        passed = bool(basic.get("pass")) and llm_pass and len(merged_violations) == 0

        if self.state.style_anchor:
            self.state.style_anchor.violations = merged_violations
            self.state.style_anchor.fix_suggestions = llm_fix

        return {
            "pass": passed,
            "violations": merged_violations,
            "fix_suggestions": llm_fix,
            "missing_dimensions": merged_missing,
        }

    def fix_style_anchor(self) -> Dict[str, Any]:
        if not self.state.style_anchor:
            return {"error": "没有当前锚点可修正"}

        validate = self.validate_style_anchor(self.state.style_anchor.anchor_line)
        if validate.get("pass"):
            return {"status": "already_pass", **self.state.style_anchor.to_dict()}

        prompt = STYLE_ANCHOR_FIX_PROMPT.format(
            anchor_line=self.state.style_anchor.anchor_line,
            violations_json=json.dumps(validate.get("violations") or [], ensure_ascii=False),
            missing_json=json.dumps(validate.get("missing_dimensions") or [], ensure_ascii=False),
        )

        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            anchor_line = (data.get("anchor_line") or "").strip()
            dimensions = data.get("dimensions") or {}
            self.state.style_anchor.anchor_line = anchor_line
            self.state.style_anchor.dimensions = dimensions
            return self.state.style_anchor.to_dict()
        except Exception as e:
            msg = f"修正风格锚点失败: {str(e)}"
            self.state.errors.append(msg)
            return {"error": str(e)}

    def run_full_extraction(self, sample_strategy: str = "auto", max_samples: int = 3) -> Dict[str, Any]:
        r1 = self.extract_style_signals_sampled(strategy=sample_strategy, max_samples=max_samples)
        if "error" in r1:
            return r1

        r2 = self.draft_style_anchor()
        if "error" in r2:
            return r2

        for _ in range(2):
            v = self.validate_style_anchor()
            if v.get("pass"):
                break
            self.fix_style_anchor()

        v_final = self.validate_style_anchor()
        return {
            "signals": r1,
            "anchor": self.state.style_anchor.to_dict() if self.state.style_anchor else None,
            "validation": v_final,
        }

    def _render_anchor_markdown(self, anchor_line: str) -> str:
        return "风格：\n" + anchor_line.strip() + "\n"

    def save_results(self, md_filename: str = "整体风格.md") -> Dict[str, Any]:
        if not self.state.style_anchor:
            return {"error": "没有锚点可保存"}

        output_data = {
            "created_at": datetime.now().isoformat(),
            "source": self.state.chapters_dir,
            "samples": self.state.samples,
            "style_anchor": self.state.style_anchor.to_dict(),
            "errors": self.state.errors,
        }

        artifact = self.output_manager.save_artifact(
            artifact_type=ArtifactType.STYLE_ANCHOR,
            data=output_data,
            agent_name="style_anchor_agent",
            metadata={
                "source": self.state.chapters_dir,
                "chapter_count": self.state.chapter_count,
                "sample_count": len(self.state.samples),
            },
        )

        save_path = self.output_manager.root_dir / artifact.filepath
        self.state.output_file = str(save_path)

        md_path = self.output_manager.root_dir / "phase1_analysis" / md_filename
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(self._render_anchor_markdown(self.state.style_anchor.anchor_line), encoding="utf-8")
        self.state.output_md_file = str(md_path)

        return {
            "output_file": self.state.output_file,
            "output_md_file": self.state.output_md_file,
            "artifact_id": artifact.id,
            "artifact_version": artifact.version,
        }
