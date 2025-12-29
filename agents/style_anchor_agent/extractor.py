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
    STYLE_ANCHOR_FROM_WORLDBUILDING_PROMPT,
    NOVEL_TYPE_TO_STYLE_HINTS,
    PERIOD_TYPE_TO_STYLE_HINTS,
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

    # ========================================================================
    # 基于世界观数据的风格推理方法（方案 A+C）
    # ========================================================================

    def load_worldbuilding_data(self) -> Dict[str, Any]:
        """从项目目录加载世界观数据"""
        wb_path = self.output_manager.root_dir / "phase1_analysis" / "worldbuilding.json"
        
        if not wb_path.exists():
            return {"success": False, "error": f"世界观数据不存在: {wb_path}，请先运行 WorldbuildingAgent"}
        
        try:
            with open(wb_path, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
            
            # 处理嵌套结构：worldbuilding.json 可能有 worldbuilding_data 子字段
            if "worldbuilding_data" in raw_data and raw_data["worldbuilding_data"]:
                data = raw_data["worldbuilding_data"]
            else:
                # 直接使用顶层结构（兼容旧格式）
                data = raw_data
            
            self.state.worldbuilding_data = data
            
            # 提取关键信息
            meta = data.get("meta", {})
            visual_guidelines = data.get("visual_guidelines", {})
            
            return {
                "success": True,
                "novel_type": meta.get("novel_type", "其他"),
                "world_type": meta.get("world_type", "fictional"),
                "has_visual_guidelines": bool(visual_guidelines.get("overall_aesthetic")),
                "locations_count": len(data.get("locations", [])),
                "artifacts_count": len(data.get("artifacts", [])),
                "creatures_count": len(data.get("creatures", [])),
                "factions_count": len(data.get("factions", [])),
            }
        except Exception as e:
            return {"success": False, "error": f"加载世界观数据失败: {str(e)}"}

    def load_character_visuals(self) -> Dict[str, Any]:
        """从项目目录加载角色视觉档案"""
        char_path = self.output_manager.root_dir / "phase1_analysis" / "characters.json"
        
        if not char_path.exists():
            return {"success": False, "error": f"角色数据不存在: {char_path}", "characters": []}
        
        try:
            with open(char_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            characters = data.get("characters", [])
            visual_profiles = []
            
            for char in characters:
                vp = char.get("visual_profile", {})
                if vp and not self._is_visual_profile_empty(vp):
                    visual_profiles.append({
                        "name": char.get("name", "未知"),
                        "gender": char.get("gender", "未知"),
                        "visual_profile": vp
                    })
            
            self.state.character_visuals = visual_profiles
            
            return {
                "success": True,
                "total_characters": len(characters),
                "characters_with_visual": len(visual_profiles),
            }
        except Exception as e:
            return {"success": False, "error": f"加载角色数据失败: {str(e)}", "characters": []}

    def _is_visual_profile_empty(self, vp: Dict) -> bool:
        """检查视觉档案是否为空"""
        if not vp:
            return True
        # 检查关键字段
        key_fields = ["hair_color", "hair_style", "eye_color", "face_shape", "body_type"]
        return all(not vp.get(f) for f in key_fields)

    def _build_visual_descriptions_summary(self) -> str:
        """从世界观数据构建视觉描述摘要"""
        if not hasattr(self.state, 'worldbuilding_data') or not self.state.worldbuilding_data:
            return "（无世界观视觉描述）"
        
        wb = self.state.worldbuilding_data
        summaries = []
        
        # 地点视觉描述
        locations = wb.get("locations", [])
        for loc in locations[:5]:  # 最多取5个
            visual_desc = loc.get("visual_description", "")
            atmosphere = loc.get("atmosphere", "")
            if visual_desc or atmosphere:
                summaries.append(f"- 地点[{loc.get('name', '未知')}]: {visual_desc or atmosphere}")
        
        # 物品视觉描述
        artifacts = wb.get("artifacts", [])
        for art in artifacts[:3]:  # 最多取3个
            visual_desc = art.get("visual_description", "")
            if visual_desc:
                summaries.append(f"- 物品[{art.get('name', '未知')}]: {visual_desc}")
        
        # 生物视觉描述
        creatures = wb.get("creatures", [])
        for creature in creatures[:3]:  # 最多取3个
            visual_desc = creature.get("visual_description", "")
            if visual_desc:
                summaries.append(f"- 生物[{creature.get('name', '未知')}]: {visual_desc}")
        
        if not summaries:
            return "（无具体视觉描述）"
        
        return "\n".join(summaries)

    def _build_character_visual_summary(self) -> str:
        """从角色数据构建视觉特征摘要"""
        if not hasattr(self.state, 'character_visuals') or not self.state.character_visuals:
            return "（无角色视觉档案）"
        
        summaries = []
        for char in self.state.character_visuals[:5]:  # 最多取5个主要角色
            name = char.get("name", "未知")
            gender = char.get("gender", "未知")
            vp = char.get("visual_profile", {})
            
            features = []
            if vp.get("hair_color"):
                features.append(f"{vp['hair_color']}发")
            if vp.get("hair_style"):
                features.append(vp["hair_style"])
            if vp.get("clothing_style"):
                features.append(vp["clothing_style"])
            if vp.get("body_type"):
                features.append(vp["body_type"])
            
            if features:
                summaries.append(f"- {name}({gender}): {', '.join(features)}")
        
        if not summaries:
            return "（无角色视觉特征）"
        
        return "\n".join(summaries)

    def synthesize_from_worldbuilding(self) -> Dict[str, Any]:
        """基于世界观数据合成风格锚点（核心方法）"""
        if not hasattr(self.state, 'worldbuilding_data') or not self.state.worldbuilding_data:
            return {"error": "请先加载世界观数据 (load_worldbuilding_data)"}
        
        wb = self.state.worldbuilding_data
        meta = wb.get("meta", {})
        era = wb.get("era", {})
        vg = wb.get("visual_guidelines", {})
        
        # 提取基础信息
        novel_type = meta.get("novel_type", "其他")
        period_type = era.get("period_type", "fantasy")
        world_type = meta.get("world_type", "fictional")
        
        # 构建 prompt 参数
        prompt_params = {
            "novel_type": novel_type,
            "period_type": PERIOD_TYPE_TO_STYLE_HINTS.get(period_type, {}).get("era_style", period_type),
            "world_type": world_type,
            "overall_aesthetic": vg.get("overall_aesthetic", "未定义"),
            "architecture_style": vg.get("architecture_style", "未定义"),
            "clothing_style": vg.get("clothing_style", "未定义"),
            "weapon_style": vg.get("weapon_style", "未定义"),
            "color_palette": ", ".join(vg.get("color_palette", [])) or "未定义",
            "lighting_atmosphere": vg.get("lighting_atmosphere", "未定义"),
            "aesthetic_keywords": ", ".join(vg.get("aesthetic_keywords", [])) or "未定义",
            "reference_inspirations": ", ".join(vg.get("reference_inspirations", [])) or "未定义",
            "visual_descriptions_summary": self._build_visual_descriptions_summary(),
            "character_visual_summary": self._build_character_visual_summary(),
        }
        
        prompt = STYLE_ANCHOR_FROM_WORLDBUILDING_PROMPT.format(**prompt_params)
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            anchor_line = (data.get("anchor_line") or "").strip()
            dimensions = data.get("dimensions") or {}
            confidence = data.get("confidence", 0.8)
            
            anchor = StyleAnchor(
                anchor_line=anchor_line,
                dimensions=dimensions,
                confidence=confidence,
                source_scope="worldbuilding_data",
            )
            self.state.style_anchor = anchor
            
            # 记录使用的风格提示
            style_hints = NOVEL_TYPE_TO_STYLE_HINTS.get(novel_type, {})
            
            return {
                **anchor.to_dict(),
                "source": "worldbuilding",
                "novel_type": novel_type,
                "period_type": period_type,
                "style_hints_used": style_hints,
                "reason": data.get("reason", ""),
            }
        except Exception as e:
            msg = f"基于世界观生成风格锚点失败: {str(e)}"
            self.state.errors.append(msg)
            return {"error": str(e)}

    def run_worldbuilding_extraction(self) -> Dict[str, Any]:
        """执行基于世界观的完整风格提取流程"""
        # Step 1: 加载世界观数据
        wb_result = self.load_worldbuilding_data()
        if not wb_result.get("success"):
            return {"error": wb_result.get("error"), "step": "load_worldbuilding"}
        
        # Step 2: 加载角色视觉数据（可选，失败不阻断）
        char_result = self.load_character_visuals()
        # 不检查 success，角色数据是可选的
        
        # Step 3: 合成风格锚点
        synth_result = self.synthesize_from_worldbuilding()
        if "error" in synth_result:
            return {"error": synth_result["error"], "step": "synthesize"}
        
        # Step 4: 验证和修正
        for i in range(2):
            v = self.validate_style_anchor()
            if v.get("pass"):
                break
            self.fix_style_anchor()
        
        v_final = self.validate_style_anchor()
        
        return {
            "success": True,
            "worldbuilding_info": wb_result,
            "character_info": char_result,
            "anchor": self.state.style_anchor.to_dict() if self.state.style_anchor else None,
            "validation": v_final,
        }

    def check_dependencies(self) -> Dict[str, Any]:
        """检查依赖项是否满足"""
        results = {
            "chapters_exist": False,
            "worldbuilding_exist": False,
            "characters_exist": False,
            "recommended_mode": "legacy",  # legacy or worldbuilding
        }
        
        phase1_dir = self.output_manager.root_dir / "phase1_analysis"
        
        # 检查章节
        chapters_dir = phase1_dir / "chapters"
        if chapters_dir.exists():
            chapter_files = list(chapters_dir.glob("chapter_*.txt")) or list(chapters_dir.glob("chapter_*.md"))
            results["chapters_exist"] = len(chapter_files) > 0
            results["chapter_count"] = len(chapter_files)
        
        # 检查世界观
        wb_path = phase1_dir / "worldbuilding.json"
        if wb_path.exists():
            results["worldbuilding_exist"] = True
        
        # 检查角色
        char_path = phase1_dir / "characters.json"
        if char_path.exists():
            results["characters_exist"] = True
        
        # 推荐模式
        if results["worldbuilding_exist"]:
            results["recommended_mode"] = "worldbuilding"
            results["recommendation"] = "建议使用世界观模式 (process_from_worldbuilding)，数据更结构化"
        elif results["chapters_exist"]:
            results["recommended_mode"] = "legacy"
            results["recommendation"] = "世界观数据不存在，使用章节抽样模式 (process_quick)"
        else:
            results["recommendation"] = "请先运行 ChapterSplitterAgent 分割章节"
        
        return results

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

    # ========================================================================
    # 产物管理方法（增删改查）
    # ========================================================================

    def load_saved_anchor(self) -> Dict[str, Any]:
        """加载已保存的风格锚点数据"""
        style_file = self.output_manager.root_dir / "phase1_analysis" / "style_anchor.json"
        
        if not style_file.exists():
            return {"success": False, "error": "风格锚点数据不存在", "exists": False}
        
        try:
            with open(style_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            # 重建 StyleAnchor 对象
            anchor_data = data.get("style_anchor")
            if anchor_data:
                self.state.style_anchor = StyleAnchor.from_dict(anchor_data)
            
            # 恢复其他状态
            self.state.samples = data.get("samples", [])
            self.state.chapters_dir = data.get("source")
            self.state.output_file = str(style_file)
            
            return {
                "success": True,
                "exists": True,
                "created_at": data.get("created_at"),
                "source": data.get("source"),
                "style_anchor": anchor_data,
                "samples_count": len(self.state.samples),
            }
        except Exception as e:
            return {"success": False, "error": f"加载风格锚点失败: {str(e)}", "exists": True}

    def get_style_anchor(self) -> Dict[str, Any]:
        """获取当前风格锚点（优先从内存，否则从文件加载）"""
        if self.state.style_anchor:
            return {
                "success": True,
                "style_anchor": self.state.style_anchor.to_dict(),
                "source": "memory",
            }
        
        # 尝试从文件加载
        result = self.load_saved_anchor()
        if result.get("success"):
            return {
                "success": True,
                "style_anchor": result.get("style_anchor"),
                "source": "file",
            }
        return {"success": False, "error": result.get("error", "风格锚点不存在")}

    def update_anchor_line(self, new_anchor_line: str) -> Dict[str, Any]:
        """更新风格锚点句"""
        # 确保已加载
        if not self.state.style_anchor:
            load_result = self.load_saved_anchor()
            if not load_result.get("success"):
                return {"success": False, "error": "请先生成或加载风格锚点"}
        
        old_anchor_line = self.state.style_anchor.anchor_line
        self.state.style_anchor.anchor_line = new_anchor_line.strip()
        
        # 保存更新
        save_result = self._save_anchor_data()
        if "error" in save_result:
            # 回滚
            self.state.style_anchor.anchor_line = old_anchor_line
            return {"success": False, "error": save_result["error"]}
        
        return {
            "success": True,
            "message": "风格锚点句已更新",
            "old_anchor_line": old_anchor_line,
            "new_anchor_line": self.state.style_anchor.anchor_line,
        }

    def update_dimension(self, dimension_key: str, dimension_value: str) -> Dict[str, Any]:
        """更新单个风格维度"""
        valid_dimensions = [
            "main_style", "art_mother", "linework", "coloring_texture",
            "lighting", "color_palette", "clarity_detail"
        ]
        
        if dimension_key not in valid_dimensions:
            return {
                "success": False,
                "error": f"无效的维度键: {dimension_key}，有效值: {valid_dimensions}"
            }
        
        # 确保已加载
        if not self.state.style_anchor:
            load_result = self.load_saved_anchor()
            if not load_result.get("success"):
                return {"success": False, "error": "请先生成或加载风格锚点"}
        
        old_value = self.state.style_anchor.dimensions.get(dimension_key)
        self.state.style_anchor.dimensions[dimension_key] = dimension_value.strip()
        
        # 保存更新
        save_result = self._save_anchor_data()
        if "error" in save_result:
            # 回滚
            if old_value is not None:
                self.state.style_anchor.dimensions[dimension_key] = old_value
            else:
                del self.state.style_anchor.dimensions[dimension_key]
            return {"success": False, "error": save_result["error"]}
        
        return {
            "success": True,
            "message": f"维度 {dimension_key} 已更新",
            "dimension_key": dimension_key,
            "old_value": old_value,
            "new_value": dimension_value.strip(),
        }

    def update_dimensions_batch(self, dimensions: Dict[str, str]) -> Dict[str, Any]:
        """批量更新风格维度"""
        if not self.state.style_anchor:
            load_result = self.load_saved_anchor()
            if not load_result.get("success"):
                return {"success": False, "error": "请先生成或加载风格锚点"}
        
        old_dimensions = self.state.style_anchor.dimensions.copy()
        
        valid_dimensions = [
            "main_style", "art_mother", "linework", "coloring_texture",
            "lighting", "color_palette", "clarity_detail"
        ]
        
        updated = []
        for key, value in dimensions.items():
            if key in valid_dimensions and value is not None:
                self.state.style_anchor.dimensions[key] = value.strip()
                updated.append(key)
        
        # 保存更新
        save_result = self._save_anchor_data()
        if "error" in save_result:
            self.state.style_anchor.dimensions = old_dimensions
            return {"success": False, "error": save_result["error"]}
        
        return {
            "success": True,
            "message": f"已更新 {len(updated)} 个维度",
            "updated_dimensions": updated,
            "dimensions": self.state.style_anchor.dimensions,
        }

    def update_confidence(self, confidence: float) -> Dict[str, Any]:
        """更新置信度"""
        if not 0.0 <= confidence <= 1.0:
            return {"success": False, "error": "置信度必须在 0.0 到 1.0 之间"}
        
        if not self.state.style_anchor:
            load_result = self.load_saved_anchor()
            if not load_result.get("success"):
                return {"success": False, "error": "请先生成或加载风格锚点"}
        
        old_confidence = self.state.style_anchor.confidence
        self.state.style_anchor.confidence = confidence
        
        save_result = self._save_anchor_data()
        if "error" in save_result:
            self.state.style_anchor.confidence = old_confidence
            return {"success": False, "error": save_result["error"]}
        
        return {
            "success": True,
            "message": "置信度已更新",
            "old_confidence": old_confidence,
            "new_confidence": confidence,
        }

    def delete_style_anchor(self) -> Dict[str, Any]:
        """删除风格锚点数据"""
        style_json = self.output_manager.root_dir / "phase1_analysis" / "style_anchor.json"
        style_md = self.output_manager.root_dir / "phase1_analysis" / "整体风格.md"
        
        deleted_files = []
        errors = []
        
        if style_json.exists():
            try:
                style_json.unlink()
                deleted_files.append(str(style_json))
            except Exception as e:
                errors.append(f"删除 JSON 失败: {str(e)}")
        
        if style_md.exists():
            try:
                style_md.unlink()
                deleted_files.append(str(style_md))
            except Exception as e:
                errors.append(f"删除 MD 失败: {str(e)}")
        
        # 清空内存状态
        self.state.style_anchor = None
        self.state.samples = []
        self.state.output_file = None
        self.state.output_md_file = None
        
        if errors:
            return {
                "success": False,
                "error": "; ".join(errors),
                "deleted_files": deleted_files,
            }
        
        return {
            "success": True,
            "message": "风格锚点已删除",
            "deleted_files": deleted_files,
        }

    def regenerate_anchor_line(self) -> Dict[str, Any]:
        """基于当前维度重新生成锚点句（使用LLM）"""
        if not self.state.style_anchor:
            load_result = self.load_saved_anchor()
            if not load_result.get("success"):
                return {"success": False, "error": "请先生成或加载风格锚点"}
        
        dimensions = self.state.style_anchor.dimensions
        if not dimensions:
            return {"success": False, "error": "没有维度数据，无法重新生成"}
        
        prompt = f"""根据以下风格维度，生成一句完整的风格锚点句。

风格维度：
{json.dumps(dimensions, ensure_ascii=False, indent=2)}

硬性要求：
- 必须为中文、单行、25-60字
- 必须包含所有维度信息
- 允许用括号收纳细节
- 禁止写剧情/角色/场景事件
- 禁止写参数/英文tag堆叠

输出 JSON：
```json
{{
  "anchor_line": "一行风格锚点句"
}}
```
"""
        
        try:
            response = self._call_llm(prompt)
            data = self._parse_json_response(response)
            new_anchor_line = (data.get("anchor_line") or "").strip()
            
            if not new_anchor_line:
                return {"success": False, "error": "LLM 未返回有效锚点句"}
            
            old_anchor_line = self.state.style_anchor.anchor_line
            self.state.style_anchor.anchor_line = new_anchor_line
            
            save_result = self._save_anchor_data()
            if "error" in save_result:
                self.state.style_anchor.anchor_line = old_anchor_line
                return {"success": False, "error": save_result["error"]}
            
            return {
                "success": True,
                "message": "锚点句已重新生成",
                "old_anchor_line": old_anchor_line,
                "new_anchor_line": new_anchor_line,
            }
        except Exception as e:
            return {"success": False, "error": f"重新生成失败: {str(e)}"}

    def _save_anchor_data(self) -> Dict[str, Any]:
        """内部方法：保存当前锚点数据到文件"""
        if not self.state.style_anchor:
            return {"error": "没有锚点可保存"}
        
        output_data = {
            "created_at": datetime.now().isoformat(),
            "source": self.state.chapters_dir or self.state.source_mode,
            "samples": self.state.samples,
            "style_anchor": self.state.style_anchor.to_dict(),
            "errors": self.state.errors,
        }
        
        try:
            # 保存 JSON
            json_path = self.output_manager.root_dir / "phase1_analysis" / "style_anchor.json"
            json_path.parent.mkdir(parents=True, exist_ok=True)
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(output_data, f, ensure_ascii=False, indent=2)
            
            self.state.output_file = str(json_path)
            
            # 保存 MD
            md_path = self.output_manager.root_dir / "phase1_analysis" / "整体风格.md"
            md_path.write_text(
                self._render_anchor_markdown(self.state.style_anchor.anchor_line),
                encoding="utf-8"
            )
            self.state.output_md_file = str(md_path)
            
            return {
                "output_file": str(json_path),
                "output_md_file": str(md_path),
            }
        except Exception as e:
            return {"error": f"保存失败: {str(e)}"}

    def get_style_anchor_status(self) -> Dict[str, Any]:
        """获取风格锚点的状态信息"""
        style_json = self.output_manager.root_dir / "phase1_analysis" / "style_anchor.json"
        style_md = self.output_manager.root_dir / "phase1_analysis" / "整体风格.md"
        
        status = {
            "exists": style_json.exists(),
            "json_file": str(style_json) if style_json.exists() else None,
            "md_file": str(style_md) if style_md.exists() else None,
            "in_memory": self.state.style_anchor is not None,
        }
        
        if style_json.exists():
            try:
                import os
                stat = style_json.stat()
                status["file_size"] = stat.st_size
                status["modified_at"] = datetime.fromtimestamp(stat.st_mtime).isoformat()
            except Exception:
                pass
        
        return status
