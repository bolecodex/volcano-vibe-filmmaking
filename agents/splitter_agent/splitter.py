"""
✂️ 章节切割核心逻辑

包含：
- 输入类型检测
- 内容加载
- 章节标记识别
- 章节切割
- 章节审核
- 章节修改（合并、拆分、删除）
- 章节保存
"""

import re
import json
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple

from core.state import OutputManager, ArtifactType
from core.domain import InputType, ChapterStatus, ChapterInfo, SplitState


class ChapterSplitter:
    """
    章节切割器
    
    负责小说内容的切割和整理核心逻辑
    """
    
    # 切割质量阈值（优化：降低最小长度阈值）
    MIN_CHAPTER_LENGTH = 100        # 最小章节长度（从300降到100，适应短篇/古典小说）
    MAX_CHAPTER_LENGTH = 50000      # 最大章节长度
    IDEAL_MIN_LENGTH = 500          # 理想最小长度（从1000降到500）
    IDEAL_MAX_LENGTH = 20000        # 理想最大长度
    
    # 大纲检测阈值
    OUTLINE_MIN_GAP = 150           # 章节标记间最小间距（小于此值视为大纲）
    OUTLINE_LIST_RATIO = 2.0        # 列表符号与章节标记的比例阈值
    
    # 章节标记正则模式（优化：特殊章节放最前面，增加更多格式）
    CHAPTER_PATTERNS = [
        # 特殊章节优先匹配（序章、楔子等）
        (r'^(序章|序|楔子|引子|前言|尾声|后记|番外|终章|附录)', "特殊章节"),
        # 带编号的特殊章节
        (r'^番外[一二三四五六七八九十\d]+', "番外编号"),              # 番外一、番外1
        # 标准中文格式
        (r'^第[一二三四五六七八九十百千万零〇]+章', "中文数字章"),     # 第一章
        (r'^第\d+章', "阿拉伯数字章"),                               # 第1章
        (r'^第[一二三四五六七八九十百千万零〇]+集', "中文数字集"),     # 第一集
        (r'^第\d+集', "阿拉伯数字集"),                               # 第1集
        (r'^第[一二三四五六七八九十百千万零〇]+回', "中文数字回"),     # 第一回
        (r'^第\d+回', "阿拉伯数字回"),                               # 第1回
        (r'^第[一二三四五六七八九十百千万零〇]+节', "中文数字节"),     # 第一节
        (r'^第\d+节', "阿拉伯数字节"),                               # 第1节
        (r'^第[一二三四五六七八九十百千万零〇]+卷', "中文数字卷"),     # 第一卷
        (r'^第\d+卷', "阿拉伯数字卷"),                               # 第1卷
        (r'^第[一二三四五六七八九十百千万零〇]+幕', "中文数字幕"),     # 第一幕
        (r'^第\d+幕', "阿拉伯数字幕"),                               # 第1幕
        # 英文格式
        (r'^[Cc]hapter\s*\d+', "英文Chapter"),                      # Chapter 1
        (r'^[Cc]hapter\s*[IVXLCDM]+', "罗马数字Chapter"),            # Chapter I (扩展罗马数字)
        # 卷格式
        (r'^卷[一二三四五六七八九十百]+', "卷"),                     # 卷一
    ]
    
    def __init__(self, output_manager: OutputManager):
        """
        初始化切割器
        
        Args:
            output_manager: 统一输出管理器（必需）
        """
        self.output_manager = output_manager
        self.state = SplitState()
        # 记录检测到的模式
        self._detected_pattern = None
        self._detected_pattern_name = None
        self._is_outline = False

    # ========================================================================
    # 输入检测与加载
    # ========================================================================
    
    def detect_input_type(self, input_source: str) -> Dict[str, Any]:
        """
        检测输入类型
        
        Args:
            input_source: 输入源（文件路径、目录路径或纯文本）
            
        Returns:
            检测结果字典
        """
        # 检查是否是逗号分隔的多文件
        if ',' in input_source and '\n' not in input_source[:100]:
            paths = [p.strip() for p in input_source.split(',')]
            existing_files = [p for p in paths if Path(p).exists() and Path(p).is_file()]
            if existing_files:
                return {
                    "type": InputType.MULTIPLE_TXT.value,
                    "paths": existing_files,
                    "file_count": len(existing_files),
                    "total_size": sum(Path(p).stat().st_size for p in existing_files)
                }
        
        path = Path(input_source)
        
        if path.exists():
            if path.is_file():
                return {
                    "type": InputType.SINGLE_TXT.value,
                    "path": str(path.absolute()),
                    "filename": path.name,
                    "size": path.stat().st_size,
                    "extension": path.suffix
                }
            elif path.is_dir():
                txt_files = sorted(path.glob("*.txt"))
                return {
                    "type": InputType.DIRECTORY.value,
                    "path": str(path.absolute()),
                    "file_count": len(txt_files),
                    "files": [f.name for f in txt_files]
                }
        
        # 纯文本
        return {
            "type": InputType.RAW_TEXT.value,
            "char_count": len(input_source),
            "line_count": input_source.count('\n') + 1,
            "preview": input_source[:200] + "..." if len(input_source) > 200 else input_source
        }
    
    def load_content(self, input_source: str, encoding: str = "utf-8") -> Tuple[str, Dict[str, Any]]:
        """
        加载内容
        
        Args:
            input_source: 输入源
            encoding: 默认编码
            
        Returns:
            (内容, 加载信息)
        """
        input_info = self.detect_input_type(input_source)
        input_type = input_info["type"]
        
        # 尝试多种编码
        encodings = [encoding, 'utf-8', 'utf-8-sig', 'gbk', 'gb2312', 'gb18030']
        
        def read_file_safe(filepath: str) -> Optional[str]:
            for enc in encodings:
                try:
                    with open(filepath, 'r', encoding=enc) as f:
                        return f.read()
                except (UnicodeDecodeError, UnicodeError):
                    continue
            return None
        
        if input_type == InputType.SINGLE_TXT.value:
            content = read_file_safe(input_info["path"])
            if content is None:
                raise ValueError(f"无法解码文件: {input_info['path']}")
            return content, {**input_info, "loaded_chars": len(content)}
        
        elif input_type == InputType.MULTIPLE_TXT.value:
            contents = []
            for filepath in input_info["paths"]:
                file_content = read_file_safe(filepath)
                if file_content:
                    contents.append(file_content)
            merged = "\n\n".join(contents)
            return merged, {**input_info, "loaded_chars": len(merged), "files_loaded": len(contents)}
        
        elif input_type == InputType.DIRECTORY.value:
            contents = []
            dir_path = Path(input_info["path"])
            for filename in input_info["files"]:
                file_content = read_file_safe(str(dir_path / filename))
                if file_content:
                    contents.append(file_content)
            merged = "\n\n".join(contents)
            return merged, {**input_info, "loaded_chars": len(merged), "files_loaded": len(contents)}
        
        elif input_type == InputType.RAW_TEXT.value:
            return input_source, {**input_info, "loaded_chars": len(input_source)}
        
        raise ValueError(f"不支持的输入类型: {input_type}")

    # ========================================================================
    # 章节切割
    # ========================================================================
    
    def find_chapter_pattern(self, content: str) -> Tuple[Optional[str], Optional[str], int]:
        """
        自动检测章节模式
        
        Args:
            content: 小说内容
            
        Returns:
            (匹配的正则模式, 模式名称, 匹配数量)，未找到返回 (None, None, 0)
        """
        best_pattern = None
        best_name = None
        best_count = 0
        
        for pattern, name in self.CHAPTER_PATTERNS:
            matches = re.findall(pattern, content, re.MULTILINE)
            match_count = len(matches)
            # 选择匹配最多的模式（至少需要2个匹配）
            if match_count >= 2 and match_count > best_count:
                best_pattern = pattern
                best_name = name
                best_count = match_count
        
        return best_pattern, best_name, best_count
    
    def find_all_chapter_patterns(self, content: str, min_matches: int = 2) -> List[Tuple[str, str, int]]:
        """
        检测所有有效的章节模式（用于混合格式支持）
        
        Args:
            content: 小说内容
            min_matches: 最小匹配数
            
        Returns:
            [(正则模式, 模式名称, 匹配数量), ...]
        """
        valid_patterns = []
        for pattern, name in self.CHAPTER_PATTERNS:
            matches = re.findall(pattern, content, re.MULTILINE)
            if len(matches) >= min_matches:
                valid_patterns.append((pattern, name, len(matches)))
        return valid_patterns
    
    def is_outline_format(self, content: str, pattern: str) -> bool:
        """
        检测是否为纯大纲格式（整个文档都是大纲）
        
        注意：此方法现在更保守，只有当绝大多数章节标记都是大纲项时才返回True
        混合格式（大纲+正文）会在 find_chapter_markers 中逐个过滤
        
        Args:
            content: 小说内容
            pattern: 章节正则模式
            
        Returns:
            是否为纯大纲格式
        """
        markers = list(re.finditer(pattern, content, re.MULTILINE))
        if len(markers) < 2:
            return False
        
        # 计算每个章节标记的间距
        positions = [m.start() for m in markers]
        gaps = [positions[i+1] - positions[i] for i in range(len(positions)-1)]
        
        # 统计正常间距的章节数量（间距 > 500 字符视为正文章节）
        normal_gaps = sum(1 for g in gaps if g > 500)
        
        # 如果有超过30%的章节间距正常，说明不是纯大纲，而是混合格式
        if normal_gaps >= len(gaps) * 0.3:
            return False
        
        # 只有当平均间距极小且几乎没有正常章节时，才判定为纯大纲
        avg_gap = sum(gaps) / len(gaps)
        if avg_gap < self.OUTLINE_MIN_GAP and normal_gaps < 2:
            return True
        
        return False
    
    def detect_all_potential_markers(self, content: str) -> Dict[str, Any]:
        """
        检测内容中所有可能的章节标记
        
        用于审核时发现未识别的章节格式
        
        Args:
            content: 小说内容
            
        Returns:
            各种模式的匹配结果
        """
        results = {}
        for pattern, name in self.CHAPTER_PATTERNS:
            matches = re.findall(pattern, content, re.MULTILINE)
            if matches:
                results[name] = {
                    "pattern": pattern,
                    "count": len(matches),
                    "samples": matches[:5]  # 最多显示5个样本
                }
        return results

    def find_chapter_markers(self, content: str, pattern: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        查找章节标记
        
        Args:
            content: 小说内容
            pattern: 自定义正则模式
            
        Returns:
            章节标记列表
        """
        if pattern is None:
            pattern, pattern_name, match_count = self.find_chapter_pattern(content)
            self._detected_pattern = pattern
            self._detected_pattern_name = pattern_name
        else:
            # 用户指定了模式，验证是否有效
            matches = re.findall(pattern, content, re.MULTILINE)
            if len(matches) < 2:
                # 用户指定的模式无效，尝试自动检测
                auto_pattern, auto_name, auto_count = self.find_chapter_pattern(content)
                if auto_pattern:
                    pattern = auto_pattern
                    self._detected_pattern = auto_pattern
                    self._detected_pattern_name = auto_name
                else:
                    self._detected_pattern = None
                    self._detected_pattern_name = None
            else:
                self._detected_pattern = pattern
                self._detected_pattern_name = "用户自定义"
        
        if pattern is None:
            return []
        
        # 检测是否为大纲格式
        if self.is_outline_format(content, pattern):
            self._is_outline = True
            return []  # 大纲格式不切割，返回空让 fallback 处理
        self._is_outline = False
        
        markers = []
        all_matches = list(re.finditer(pattern, content, re.MULTILINE))
        
        for idx, match in enumerate(all_matches):
            # 获取完整行作为标题
            line_start = content.rfind('\n', 0, match.start()) + 1
            line_end = content.find('\n', match.end())
            if line_end == -1:
                line_end = len(content)
            
            full_line = content[line_start:line_end].strip()
            
            # 判断是否为大纲项
            is_outline = False
            
            # 特征1: 标题后紧跟冒号和长描述（大纲特征）
            if '：' in full_line or ':' in full_line:
                colon_pos = max(full_line.find('：'), full_line.find(':'))
                after_colon = full_line[colon_pos+1:].strip()
                # 大纲描述通常较长且包含标点
                if len(after_colon) > 20 and ('，' in after_colon or '。' in after_colon):
                    is_outline = True
            
            # 特征2: 与下一个章节标记间距过小（<300字符）
            if idx + 1 < len(all_matches):
                next_pos = all_matches[idx + 1].start()
                gap = next_pos - match.start()
                if gap < 300:  # 间距小于300字符，很可能是大纲
                    is_outline = True
            
            # 特征3: 检查该章节标记后的内容是否像正文
            # 正文特征：有对话（「」）、有段落分隔、内容较长
            chapter_end = all_matches[idx + 1].start() if idx + 1 < len(all_matches) else len(content)
            chapter_content = content[match.end():chapter_end]
            
            # 如果章节内容包含对话或段落，说明是正文而非大纲
            has_dialogue = '「' in chapter_content or '」' in chapter_content or '"' in chapter_content
            has_paragraphs = '\n\n' in chapter_content or chapter_content.count('\n') > 5
            content_length = len(chapter_content.strip())
            
            # 正文章节的特征：内容长度>500 且 (有对话 或 有多段落)
            if content_length > 500 and (has_dialogue or has_paragraphs):
                is_outline = False  # 覆盖之前的判断，这是正文
            
            if not is_outline:
                markers.append({
                    "position": match.start(),
                    "end_position": line_end,
                    "title": full_line
                })
        
        # 去重
        markers.sort(key=lambda x: x["position"])
        deduplicated = []
        for marker in markers:
            if not deduplicated or marker["position"] - deduplicated[-1]["position"] > 10:
                deduplicated.append(marker)
        
        return deduplicated
    
    def split_chapters(self, content: str, pattern: Optional[str] = None, enable_multi_pattern: bool = False) -> List[ChapterInfo]:
        """
        切割章节
        
        Args:
            content: 小说内容
            pattern: 自定义正则模式（建议留空使用自动检测）
            enable_multi_pattern: 是否启用多模式混合切割
            
        Returns:
            章节列表
        """
        # 如果启用多模式，合并所有有效模式
        if enable_multi_pattern and pattern is None:
            all_patterns = self.find_all_chapter_patterns(content)
            if len(all_patterns) > 1:
                # 合并多个模式
                combined = '|'.join(f'({p[0]})' for p in all_patterns)
                pattern = combined
                self._detected_pattern = combined
                self._detected_pattern_name = "混合模式: " + ", ".join(p[1] for p in all_patterns)
        
        markers = self.find_chapter_markers(content, pattern)
        
        if not markers:
            # 没有找到章节标记，按段落分割
            # 但先记录原文中可能存在的章节格式供审核参考
            self._potential_markers = self.detect_all_potential_markers(content)
            return self.split_by_paragraphs(content)
        
        # 清空潜在标记（因为已经成功匹配）
        self._potential_markers = {}
        
        chapters = []
        
        # 跳过第一个章节之前的内容（前言/大纲），不作为章节输出
        # 如果需要保留，可以取消下面的注释
        # if markers[0]["position"] > 100:
        #     preface_content = content[:markers[0]["position"]].strip()
        #     if preface_content:
        #         chapters.append(ChapterInfo(
        #             index=0,
        #             title="前言/大纲",
        #             content=preface_content,
        #             start_position=0,
        #             end_position=markers[0]["position"],
        #             status=ChapterStatus.SPLIT
        #         ))
        
        # 按标记切割
        for i, marker in enumerate(markers):
            start_pos = marker["position"]
            end_pos = markers[i + 1]["position"] if i + 1 < len(markers) else len(content)
            
            chapter_content = content[start_pos:end_pos].strip()
            
            chapters.append(ChapterInfo(
                index=len(chapters),
                title=marker["title"],
                content=chapter_content,
                start_position=start_pos,
                end_position=end_pos,
                status=ChapterStatus.SPLIT
            ))
        
        return chapters

    def split_by_paragraphs(self, content: str, target_length: int = 5000) -> List[ChapterInfo]:
        """
        按段落分割（没有章节标记时的备选方案）
        
        Args:
            content: 小说内容
            target_length: 目标章节长度
            
        Returns:
            章节列表
        """
        paragraphs = content.split('\n\n')
        chapters = []
        current_content = []
        current_length = 0
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            
            para_length = len(para)
            
            if current_length > 0 and current_length + para_length > target_length * 1.5:
                # 开始新章节
                chapter_content = '\n\n'.join(current_content)
                chapters.append(ChapterInfo(
                    index=len(chapters),
                    title=f"第{len(chapters) + 1}节",
                    content=chapter_content,
                    status=ChapterStatus.SPLIT
                ))
                current_content = [para]
                current_length = para_length
            else:
                current_content.append(para)
                current_length += para_length
        
        # 处理剩余内容
        if current_content:
            chapter_content = '\n\n'.join(current_content)
            chapters.append(ChapterInfo(
                index=len(chapters),
                title=f"第{len(chapters) + 1}节",
                content=chapter_content,
                status=ChapterStatus.SPLIT
            ))
        
        return chapters
    
    def get_split_info(self) -> Dict[str, Any]:
        """
        获取切割信息
        
        Returns:
            切割相关信息（检测到的模式、潜在标记等）
        """
        info = {
            "detected_pattern": self._detected_pattern,
            "detected_pattern_name": self._detected_pattern_name,
            "used_fallback": self._detected_pattern is None,
            "is_outline": getattr(self, '_is_outline', False),
        }
        
        if hasattr(self, '_potential_markers') and self._potential_markers:
            info["potential_markers"] = self._potential_markers
        
        return info

    # ========================================================================
    # 章节审核
    # ========================================================================
    
    def review_chapters(self, chapters: List[ChapterInfo], raw_content: str = "") -> Dict[str, Any]:
        """
        审核章节
        
        Args:
            chapters: 章节列表
            raw_content: 原始内容（用于检测未识别的章节标记）
            
        Returns:
            审核结果
        """
        issues = []
        merge_suggestions = []
        split_suggestions = []
        
        # 检测是否为大纲格式
        is_outline = getattr(self, '_is_outline', False)
        
        for i, chapter in enumerate(chapters):
            chapter.issues = []  # 重置问题列表
            
            # 检查字数（大纲格式不检查短章节）
            if chapter.char_count < self.MIN_CHAPTER_LENGTH and not is_outline:
                issue = f"章节 {chapter.index} 过短 ({chapter.char_count} 字)"
                issues.append({"index": chapter.index, "issue": issue, "type": "too_short"})
                chapter.issues.append(issue)
                if i + 1 < len(chapters):
                    merge_suggestions.append([chapter.index, chapters[i + 1].index])
            
            if chapter.char_count > self.MAX_CHAPTER_LENGTH:
                issue = f"章节 {chapter.index} 过长 ({chapter.char_count} 字)"
                issues.append({"index": chapter.index, "issue": issue, "type": "too_long"})
                chapter.issues.append(issue)
                split_suggestions.append(chapter.index)
            
            # 检查标题
            if not chapter.title or len(chapter.title.strip()) < 2:
                issue = f"章节 {chapter.index} 标题异常"
                issues.append({"index": chapter.index, "issue": issue, "type": "bad_title"})
                chapter.issues.append(issue)
            
            # 检查内容开头（是否像大纲描述）- 更严格的检测
            if ('：' in chapter.title or ':' in chapter.title) and len(chapter.content) < 300:
                # 检查内容是否主要是列表
                list_lines = len(re.findall(r'^[\-•\*]\s', chapter.content, re.MULTILINE))
                total_lines = chapter.content.count('\n') + 1
                if list_lines > total_lines * 0.3:  # 超过30%是列表
                    issue = f"章节 {chapter.index} 可能是大纲描述而非正文"
                    issues.append({"index": chapter.index, "issue": issue, "type": "maybe_outline"})
                    chapter.issues.append(issue)
            
            chapter.status = ChapterStatus.REVIEWED
        
        # 检查是否使用了 fallback 切割（章节标题为"第X节"格式）
        fallback_used = all(
            re.match(r'^第\d+节$', ch.title) for ch in chapters
        )
        
        if fallback_used:
            issue = "警告：使用了按段落切割的备选方案，章节标题为通用格式"
            issues.append({"index": -1, "issue": issue, "type": "fallback_used"})
        
        # 检测原文中可能未识别的章节标记
        unrecognized_markers = {}
        if raw_content:
            all_potential = self.detect_all_potential_markers(raw_content)
            # 检查哪些模式有匹配但未被使用
            if self._detected_pattern_name:
                for name, info in all_potential.items():
                    if name != self._detected_pattern_name and info["count"] >= 2:
                        # 排除混合模式中已包含的
                        if "混合模式" in (self._detected_pattern_name or "") and name in self._detected_pattern_name:
                            continue
                        unrecognized_markers[name] = info
            elif all_potential:
                # 完全没有检测到模式，所有潜在标记都是未识别的
                unrecognized_markers = all_potential
        
        if unrecognized_markers:
            for name, info in unrecognized_markers.items():
                issue = f"发现未使用的章节标记格式 '{name}'（{info['count']}处），样本: {info['samples'][:3]}"
                issues.append({"index": -1, "issue": issue, "type": "unrecognized_markers", "pattern": info["pattern"]})
        
        passed = len(issues) == 0
        score = max(0, 1.0 - len(issues) * 0.1)
        
        result = {
            "passed": passed,
            "score": score,
            "total_chapters": len(chapters),
            "issues_count": len(issues),
            "issues": issues,
            "merge_suggestions": merge_suggestions,
            "split_suggestions": split_suggestions,
            "recommendation": "审核通过" if passed else f"需要处理 {len(issues)} 个问题",
            "detected_pattern": self._detected_pattern,
            "detected_pattern_name": self._detected_pattern_name,
            "fallback_used": fallback_used,
            "is_outline": is_outline,
        }
        
        if unrecognized_markers:
            result["unrecognized_markers"] = unrecognized_markers
            result["recommendation"] = f"发现 {len(unrecognized_markers)} 种未识别的章节格式，建议检查是否需要重新切割"
        
        return result

    # ========================================================================
    # 章节修改
    # ========================================================================
    
    def merge_chapters(self, chapters: List[ChapterInfo], indices: List[int]) -> Tuple[List[ChapterInfo], str]:
        """
        合并章节
        
        Args:
            chapters: 章节列表
            indices: 要合并的章节序号列表
            
        Returns:
            (新章节列表, 结果消息)
        """
        if len(indices) < 2:
            return chapters, "错误：至少需要2个章节"
        
        # 找到要合并的章节
        chapters_to_merge = []
        for idx in sorted(indices):
            for ch in chapters:
                if ch.index == idx:
                    chapters_to_merge.append(ch)
                    break
        
        if len(chapters_to_merge) != len(indices):
            return chapters, f"错误：未找到所有指定的章节 {indices}"
        
        # 合并内容
        merged_content = "\n\n".join(ch.content for ch in chapters_to_merge)
        merged_title = chapters_to_merge[0].title
        
        # 创建新章节
        merged_chapter = ChapterInfo(
            index=chapters_to_merge[0].index,
            title=merged_title,
            content=merged_content,
            start_position=chapters_to_merge[0].start_position,
            end_position=chapters_to_merge[-1].end_position,
            status=ChapterStatus.MODIFIED
        )
        
        # 更新章节列表
        new_chapters = []
        skip_indices = set(indices)
        first_merged = True
        
        for ch in chapters:
            if ch.index in skip_indices:
                if first_merged:
                    new_chapters.append(merged_chapter)
                    first_merged = False
            else:
                new_chapters.append(ch)
        
        # 重新编号
        for i, ch in enumerate(new_chapters):
            ch.index = i
        
        return new_chapters, f"成功合并章节 {indices}，现有 {len(new_chapters)} 个章节"
    
    def split_long_chapter(self, chapters: List[ChapterInfo], index: int, position: int = 0) -> Tuple[List[ChapterInfo], str]:
        """
        拆分长章节
        
        Args:
            chapters: 章节列表
            index: 要拆分的章节序号
            position: 拆分位置（0表示自动）
            
        Returns:
            (新章节列表, 结果消息)
        """
        target_chapter = None
        target_idx = None
        
        for i, ch in enumerate(chapters):
            if ch.index == index:
                target_chapter = ch
                target_idx = i
                break
        
        if target_chapter is None:
            return chapters, f"错误：未找到章节 {index}"
        
        content = target_chapter.content
        
        # 确定拆分位置
        if position == 0:
            # 自动在中间段落边界拆分
            mid_point = len(content) // 2
            # 找最近的段落边界
            para_break = content.find('\n\n', mid_point)
            if para_break == -1:
                para_break = content.rfind('\n\n', 0, mid_point)
            if para_break == -1:
                para_break = mid_point
            position = para_break
        
        # 拆分
        part1 = content[:position].strip()
        part2 = content[position:].strip()
        
        if not part1 or not part2:
            return chapters, "错误：拆分后某部分为空"
        
        # 创建两个新章节
        new_chapter1 = ChapterInfo(
            index=target_chapter.index,
            title=f"{target_chapter.title} (上)",
            content=part1,
            status=ChapterStatus.MODIFIED
        )
        
        new_chapter2 = ChapterInfo(
            index=target_chapter.index + 1,
            title=f"{target_chapter.title} (下)",
            content=part2,
            status=ChapterStatus.MODIFIED
        )
        
        # 更新章节列表
        new_chapters = (
            chapters[:target_idx] +
            [new_chapter1, new_chapter2] +
            chapters[target_idx + 1:]
        )
        
        # 重新编号
        for i, ch in enumerate(new_chapters):
            ch.index = i
        
        return new_chapters, f"成功拆分章节 {index}，现有 {len(new_chapters)} 个章节"
    
    def delete_chapter(self, chapters: List[ChapterInfo], index: int) -> Tuple[List[ChapterInfo], str]:
        """
        删除章节
        
        Args:
            chapters: 章节列表
            index: 要删除的章节序号
            
        Returns:
            (新章节列表, 结果消息)
        """
        target_idx = None
        
        for i, ch in enumerate(chapters):
            if ch.index == index:
                target_idx = i
                break
        
        if target_idx is None:
            return chapters, f"错误：未找到章节 {index}"
        
        new_chapters = chapters.copy()
        deleted = new_chapters.pop(target_idx)
        
        # 重新编号
        for i, ch in enumerate(new_chapters):
            ch.index = i
        
        return new_chapters, f"已删除章节 '{deleted.title}'，现有 {len(new_chapters)} 个章节"
    
    def reorder_chapters(self, chapters: List[ChapterInfo]) -> List[ChapterInfo]:
        """
        重新排序章节
        
        Args:
            chapters: 章节列表
            
        Returns:
            重新编号的章节列表
        """
        for i, ch in enumerate(chapters):
            ch.index = i
        return chapters

    # ========================================================================
    # 章节保存
    # ========================================================================
    
    def save_chapters(
        self, 
        chapters: List[ChapterInfo], 
        raw_content: str,
        input_info: Dict[str, Any],
        revision_count: int = 0
    ) -> Dict[str, Any]:
        """
        保存章节到 OutputManager
        
        Args:
            chapters: 章节列表
            raw_content: 原始内容
            input_info: 输入信息
            revision_count: 修订次数
            
        Returns:
            保存结果
        """
        # 构建元数据
        metadata = {
            "created_at": datetime.now().isoformat(),
            "input_info": input_info,
            "total_chars": len(raw_content),
            "chapter_count": len(chapters),
            "revision_count": revision_count,
            "detected_pattern": self._detected_pattern,
            "detected_pattern_name": self._detected_pattern_name,
            "chapters": [ch.to_dict() for ch in chapters]
        }
        
        saved_files = []
        
        # 保存每个章节文件
        for chapter in chapters:
            filename = f"chapter_{chapter.index:03d}.md"
            file_content = f"# {chapter.title}\n\n{chapter.content}"
            
            filepath = self.output_manager.save_file(
                artifact_type=ArtifactType.CHAPTERS,
                filename=filename,
                content=file_content,
                agent_name="splitter_agent"
            )
            
            saved_files.append({
                "filename": filename,
                "title": chapter.title,
                "char_count": chapter.char_count,
                "filepath": filepath
            })
            
            chapter.status = ChapterStatus.FINALIZED
        
        # 保存章节元数据
        artifact = self.output_manager.save_artifact(
            artifact_type=ArtifactType.CHAPTERS_METADATA,
            data=metadata,
            agent_name="splitter_agent",
            metadata={
                "chapter_count": len(chapters),
                "total_chars": metadata["total_chars"],
            }
        )
        
        # 获取输出目录
        output_dir = self.output_manager.root_dir / "phase1_analysis" / "chapters"
        
        return {
            "output_dir": str(output_dir),
            "total_files": len(saved_files) + 1,
            "files": saved_files,
            "artifact_id": artifact.id,
            "artifact_version": artifact.version,
        }

    # ========================================================================
    # 章节产物管理（增删改查）
    # ========================================================================
    
    def _get_chapters_dir(self) -> Path:
        """获取章节文件目录"""
        return self.output_manager.root_dir / "phase1_analysis" / "chapters"
    
    def _get_metadata_path(self) -> Path:
        """获取章节元数据文件路径"""
        return self.output_manager.root_dir / "phase1_analysis" / "chapters_metadata.json"
    
    def _load_metadata(self) -> Dict[str, Any]:
        """加载章节元数据"""
        metadata_path = self._get_metadata_path()
        if metadata_path.exists():
            with open(metadata_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    def _save_metadata(self, metadata: Dict[str, Any]):
        """保存章节元数据"""
        metadata_path = self._get_metadata_path()
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
    
    def list_saved_chapters(self) -> Dict[str, Any]:
        """
        列出所有已保存的章节文件
        
        Returns:
            章节列表信息
        """
        chapters_dir = self._get_chapters_dir()
        
        if not chapters_dir.exists():
            return {
                "success": False,
                "error": "章节目录不存在，请先执行章节切割",
                "chapters": []
            }
        
        # 查找所有章节文件
        chapter_files = sorted(chapters_dir.glob("chapter_*.md"))
        
        chapters = []
        total_chars = 0
        
        for filepath in chapter_files:
            content = filepath.read_text(encoding='utf-8')
            
            # 解析标题（第一行）
            lines = content.split('\n', 1)
            title = lines[0].lstrip('# ').strip() if lines else "未知标题"
            body = lines[1].strip() if len(lines) > 1 else ""
            
            char_count = len(body)
            total_chars += char_count
            
            # 从文件名提取索引
            try:
                index = int(filepath.stem.split('_')[1])
            except (IndexError, ValueError):
                index = -1
            
            chapters.append({
                "index": index,
                "filename": filepath.name,
                "title": title,
                "char_count": char_count,
                "filepath": str(filepath)
            })
        
        return {
            "success": True,
            "chapters_dir": str(chapters_dir),
            "total_chapters": len(chapters),
            "total_chars": total_chars,
            "chapters": chapters
        }
    
    def read_saved_chapter(self, index: int) -> Dict[str, Any]:
        """
        读取指定章节文件的内容
        
        Args:
            index: 章节序号
            
        Returns:
            章节内容
        """
        chapters_dir = self._get_chapters_dir()
        filepath = chapters_dir / f"chapter_{index:03d}.md"
        
        if not filepath.exists():
            return {
                "success": False,
                "error": f"章节文件不存在: {filepath.name}"
            }
        
        content = filepath.read_text(encoding='utf-8')
        
        # 解析标题和正文
        lines = content.split('\n', 1)
        title = lines[0].lstrip('# ').strip() if lines else "未知标题"
        body = lines[1].strip() if len(lines) > 1 else ""
        
        return {
            "success": True,
            "index": index,
            "filename": filepath.name,
            "title": title,
            "content": body,
            "char_count": len(body),
            "filepath": str(filepath)
        }
    
    def update_saved_chapter(
        self, 
        index: int, 
        new_title: Optional[str] = None,
        new_content: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        更新已保存的章节
        
        Args:
            index: 章节序号
            new_title: 新标题（可选）
            new_content: 新内容（可选）
            
        Returns:
            更新结果
        """
        chapters_dir = self._get_chapters_dir()
        filepath = chapters_dir / f"chapter_{index:03d}.md"
        
        if not filepath.exists():
            return {
                "success": False,
                "error": f"章节文件不存在: {filepath.name}"
            }
        
        # 读取现有内容
        content = filepath.read_text(encoding='utf-8')
        lines = content.split('\n', 1)
        current_title = lines[0].lstrip('# ').strip() if lines else ""
        current_body = lines[1].strip() if len(lines) > 1 else ""
        
        # 更新
        final_title = new_title if new_title is not None else current_title
        final_body = new_content if new_content is not None else current_body
        
        # 写入文件
        new_file_content = f"# {final_title}\n\n{final_body}"
        filepath.write_text(new_file_content, encoding='utf-8')
        
        # 更新元数据
        metadata = self._load_metadata()
        if "chapters" in metadata:
            for ch in metadata["chapters"]:
                if ch.get("index") == index:
                    ch["title"] = final_title
                    ch["char_count"] = len(final_body)
                    break
            metadata["updated_at"] = datetime.now().isoformat()
            self._save_metadata(metadata)
        
        return {
            "success": True,
            "index": index,
            "filename": filepath.name,
            "old_title": current_title,
            "new_title": final_title,
            "old_char_count": len(current_body),
            "new_char_count": len(final_body),
            "filepath": str(filepath)
        }
    
    def delete_saved_chapter(self, index: int, renumber: bool = True) -> Dict[str, Any]:
        """
        删除已保存的章节文件
        
        Args:
            index: 章节序号
            renumber: 是否重新编号后续章节
            
        Returns:
            删除结果
        """
        chapters_dir = self._get_chapters_dir()
        filepath = chapters_dir / f"chapter_{index:03d}.md"
        
        if not filepath.exists():
            return {
                "success": False,
                "error": f"章节文件不存在: {filepath.name}"
            }
        
        # 读取被删除章节的信息
        content = filepath.read_text(encoding='utf-8')
        lines = content.split('\n', 1)
        deleted_title = lines[0].lstrip('# ').strip() if lines else "未知标题"
        
        # 删除文件
        filepath.unlink()
        
        renamed_files = []
        
        # 重新编号后续章节
        if renumber:
            chapter_files = sorted(chapters_dir.glob("chapter_*.md"))
            for i, f in enumerate(chapter_files):
                new_name = f"chapter_{i:03d}.md"
                if f.name != new_name:
                    new_path = chapters_dir / new_name
                    f.rename(new_path)
                    renamed_files.append({
                        "old": f.name,
                        "new": new_name
                    })
        
        # 更新元数据
        metadata = self._load_metadata()
        if "chapters" in metadata:
            metadata["chapters"] = [ch for ch in metadata["chapters"] if ch.get("index") != index]
            # 重新编号
            if renumber:
                for i, ch in enumerate(metadata["chapters"]):
                    ch["index"] = i
            metadata["chapter_count"] = len(metadata["chapters"])
            metadata["updated_at"] = datetime.now().isoformat()
            self._save_metadata(metadata)
        
        return {
            "success": True,
            "deleted_index": index,
            "deleted_title": deleted_title,
            "renumbered": renumber,
            "renamed_files": renamed_files,
            "remaining_chapters": len(list(chapters_dir.glob("chapter_*.md")))
        }
    
    def add_saved_chapter(
        self, 
        title: str, 
        content: str, 
        position: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        添加新的章节文件
        
        Args:
            title: 章节标题
            content: 章节内容
            position: 插入位置（None表示追加到末尾）
            
        Returns:
            添加结果
        """
        chapters_dir = self._get_chapters_dir()
        chapters_dir.mkdir(parents=True, exist_ok=True)
        
        # 获取现有章节
        chapter_files = sorted(chapters_dir.glob("chapter_*.md"))
        total_chapters = len(chapter_files)
        
        # 确定插入位置
        if position is None:
            insert_index = total_chapters
        else:
            insert_index = max(0, min(position, total_chapters))
        
        renamed_files = []
        
        # 如果是插入，需要重命名后续文件
        if insert_index < total_chapters:
            # 从后往前重命名，避免冲突
            for i in range(total_chapters - 1, insert_index - 1, -1):
                old_path = chapters_dir / f"chapter_{i:03d}.md"
                if old_path.exists():
                    new_path = chapters_dir / f"chapter_{i+1:03d}.md"
                    old_path.rename(new_path)
                    renamed_files.append({
                        "old": old_path.name,
                        "new": new_path.name
                    })
        
        # 写入新章节
        new_filepath = chapters_dir / f"chapter_{insert_index:03d}.md"
        file_content = f"# {title}\n\n{content}"
        new_filepath.write_text(file_content, encoding='utf-8')
        
        # 更新元数据
        metadata = self._load_metadata()
        if "chapters" not in metadata:
            metadata["chapters"] = []
        
        new_chapter_info = {
            "index": insert_index,
            "title": title,
            "char_count": len(content),
            "content_preview": content[:100] + "..." if len(content) > 100 else content,
            "status": "finalized"
        }
        
        # 更新已有章节的索引
        for ch in metadata["chapters"]:
            if ch.get("index", 0) >= insert_index:
                ch["index"] = ch.get("index", 0) + 1
        
        metadata["chapters"].insert(insert_index, new_chapter_info)
        metadata["chapter_count"] = len(metadata["chapters"])
        metadata["updated_at"] = datetime.now().isoformat()
        self._save_metadata(metadata)
        
        return {
            "success": True,
            "index": insert_index,
            "filename": new_filepath.name,
            "title": title,
            "char_count": len(content),
            "filepath": str(new_filepath),
            "renamed_files": renamed_files,
            "total_chapters": total_chapters + 1
        }
    
    def rename_saved_chapter(self, index: int, new_title: str) -> Dict[str, Any]:
        """
        重命名章节标题
        
        Args:
            index: 章节序号
            new_title: 新标题
            
        Returns:
            重命名结果
        """
        return self.update_saved_chapter(index, new_title=new_title)
    
    def merge_saved_chapters(
        self, 
        indices: List[int], 
        new_title: Optional[str] = None,
        separator: str = "\n\n"
    ) -> Dict[str, Any]:
        """
        合并多个已保存的章节文件
        
        Args:
            indices: 要合并的章节序号列表（必须是相邻的）
            new_title: 合并后的新标题（可选，默认使用第一个章节的标题）
            separator: 内容分隔符（默认两个换行）
            
        Returns:
            合并结果
        """
        if len(indices) < 2:
            return {
                "success": False,
                "error": "至少需要2个章节才能合并"
            }
        
        # 排序索引
        sorted_indices = sorted(indices)
        
        # 检查是否相邻
        for i in range(len(sorted_indices) - 1):
            if sorted_indices[i + 1] - sorted_indices[i] != 1:
                return {
                    "success": False,
                    "error": f"章节必须相邻才能合并，{sorted_indices[i]} 和 {sorted_indices[i+1]} 不相邻"
                }
        
        chapters_dir = self._get_chapters_dir()
        
        if not chapters_dir.exists():
            return {
                "success": False,
                "error": "章节目录不存在"
            }
        
        # 读取所有要合并的章节
        chapters_to_merge = []
        for idx in sorted_indices:
            filepath = chapters_dir / f"chapter_{idx:03d}.md"
            if not filepath.exists():
                return {
                    "success": False,
                    "error": f"章节文件不存在: {filepath.name}"
                }
            
            content = filepath.read_text(encoding='utf-8')
            lines = content.split('\n', 1)
            title = lines[0].lstrip('# ').strip() if lines else "未知标题"
            body = lines[1].strip() if len(lines) > 1 else ""
            
            chapters_to_merge.append({
                "index": idx,
                "title": title,
                "content": body,
                "filepath": filepath
            })
        
        # 合并内容
        merged_content = separator.join(ch["content"] for ch in chapters_to_merge)
        merged_title = new_title if new_title else chapters_to_merge[0]["title"]
        
        # 保存到第一个章节的位置
        first_index = sorted_indices[0]
        first_filepath = chapters_dir / f"chapter_{first_index:03d}.md"
        file_content = f"# {merged_title}\n\n{merged_content}"
        first_filepath.write_text(file_content, encoding='utf-8')
        
        # 删除其他章节文件
        for idx in sorted_indices[1:]:
            filepath = chapters_dir / f"chapter_{idx:03d}.md"
            if filepath.exists():
                filepath.unlink()
        
        # 重新编号后续章节
        all_chapter_files = sorted(chapters_dir.glob("chapter_*.md"))
        renamed_files = []
        for i, f in enumerate(all_chapter_files):
            new_name = f"chapter_{i:03d}.md"
            if f.name != new_name:
                new_path = chapters_dir / new_name
                f.rename(new_path)
                renamed_files.append({
                    "old": f.name,
                    "new": new_name
                })
        
        # 更新元数据
        metadata = self._load_metadata()
        if "chapters" in metadata:
            # 移除被合并的章节（除了第一个）
            metadata["chapters"] = [
                ch for ch in metadata["chapters"] 
                if ch.get("index") not in sorted_indices[1:]
            ]
            # 更新第一个章节的信息
            for ch in metadata["chapters"]:
                if ch.get("index") == first_index:
                    ch["title"] = merged_title
                    ch["char_count"] = len(merged_content)
                    break
            # 重新编号
            for i, ch in enumerate(sorted(metadata["chapters"], key=lambda x: x.get("index", 0))):
                ch["index"] = i
            metadata["chapter_count"] = len(metadata["chapters"])
            metadata["updated_at"] = datetime.now().isoformat()
            self._save_metadata(metadata)
        
        return {
            "success": True,
            "merged_indices": sorted_indices,
            "new_index": first_index,
            "new_title": merged_title,
            "merged_char_count": len(merged_content),
            "original_titles": [ch["title"] for ch in chapters_to_merge],
            "renamed_files": renamed_files,
            "remaining_chapters": len(list(chapters_dir.glob("chapter_*.md")))
        }
    
    def merge_adjacent_chapters(self, start_index: int, count: int = 2) -> Dict[str, Any]:
        """
        合并指定位置开始的连续章节（便捷方法）
        
        Args:
            start_index: 起始章节序号
            count: 要合并的章节数量（默认2个）
            
        Returns:
            合并结果
        """
        if count < 2:
            return {
                "success": False,
                "error": "合并数量至少为2"
            }
        
        indices = list(range(start_index, start_index + count))
        return self.merge_saved_chapters(indices)
    
    def search_chapters(self, keyword: str) -> Dict[str, Any]:
        """
        在已保存章节中搜索关键词
        
        Args:
            keyword: 搜索关键词
            
        Returns:
            搜索结果
        """
        chapters_dir = self._get_chapters_dir()
        
        if not chapters_dir.exists():
            return {
                "success": False,
                "error": "章节目录不存在",
                "results": []
            }
        
        results = []
        chapter_files = sorted(chapters_dir.glob("chapter_*.md"))
        
        for filepath in chapter_files:
            content = filepath.read_text(encoding='utf-8')
            
            if keyword in content:
                # 解析标题
                lines = content.split('\n', 1)
                title = lines[0].lstrip('# ').strip() if lines else "未知标题"
                body = lines[1].strip() if len(lines) > 1 else ""
                
                # 提取索引
                try:
                    index = int(filepath.stem.split('_')[1])
                except (IndexError, ValueError):
                    index = -1
                
                # 统计匹配次数
                match_count = content.count(keyword)
                
                # 提取匹配上下文
                contexts = []
                pos = 0
                while len(contexts) < 3:  # 最多显示3个上下文
                    pos = body.find(keyword, pos)
                    if pos == -1:
                        break
                    start = max(0, pos - 30)
                    end = min(len(body), pos + len(keyword) + 30)
                    context = "..." + body[start:end] + "..."
                    contexts.append(context)
                    pos += len(keyword)
                
                results.append({
                    "index": index,
                    "filename": filepath.name,
                    "title": title,
                    "match_count": match_count,
                    "contexts": contexts
                })
        
        return {
            "success": True,
            "keyword": keyword,
            "total_matches": len(results),
            "results": results
        }
    
    def get_chapter_statistics(self) -> Dict[str, Any]:
        """
        获取章节统计信息
        
        Returns:
            统计信息
        """
        list_result = self.list_saved_chapters()
        
        if not list_result["success"]:
            return list_result
        
        chapters = list_result["chapters"]
        
        if not chapters:
            return {
                "success": True,
                "total_chapters": 0,
                "message": "没有章节数据"
            }
        
        char_counts = [ch["char_count"] for ch in chapters]
        
        return {
            "success": True,
            "total_chapters": len(chapters),
            "total_chars": sum(char_counts),
            "avg_chars": sum(char_counts) // len(chapters),
            "min_chars": min(char_counts),
            "max_chars": max(char_counts),
            "min_chapter": next((ch for ch in chapters if ch["char_count"] == min(char_counts)), None),
            "max_chapter": next((ch for ch in chapters if ch["char_count"] == max(char_counts)), None),
            "chapters_dir": list_result["chapters_dir"]
        }
    
    def split_saved_chapter(
        self,
        index: int,
        split_positions: List[int],
        new_titles: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        将一个已保存的章节拆分为多个章节
        
        Args:
            index: 要拆分的章节索引
            split_positions: 拆分位置（字符偏移量列表）
            new_titles: 拆分后的新标题列表（可选，长度应为拆分数量+1）
            
        Returns:
            拆分结果
            
        示例：将章节在位置 1000 和 2000 处拆分 → split_positions=[1000, 2000]
        这将产生3个新章节：[0:1000], [1000:2000], [2000:]
        """
        # 读取原章节内容
        read_result = self.read_saved_chapter(index)
        if not read_result["success"]:
            return {
                "success": False,
                "error": read_result.get("error", f"章节 {index} 不存在")
            }
        
        content = read_result.get("content", "")
        original_title = read_result.get("title", f"章节{index}")
        content_length = len(content)
        
        # 验证拆分位置
        sorted_positions = sorted(set(split_positions))
        invalid_positions = [p for p in sorted_positions if p <= 0 or p >= content_length]
        if invalid_positions:
            return {
                "success": False,
                "error": f"无效的拆分位置：{invalid_positions}，有效范围是 1-{content_length - 1}"
            }
        
        # 计算拆分后的片段
        split_count = len(sorted_positions) + 1
        positions = [0] + sorted_positions + [content_length]
        segments = []
        
        for i in range(split_count):
            start = positions[i]
            end = positions[i + 1]
            segment = content[start:end].strip()
            segments.append(segment)
        
        # 确定新标题
        if new_titles and len(new_titles) >= split_count:
            final_titles = new_titles[:split_count]
        else:
            final_titles = [f"{original_title} (第{i+1}部分)" for i in range(split_count)]
        
        # 删除原章节
        self.delete_saved_chapter(index, renumber=False)
        
        # 添加新章节（从后往前添加以保持顺序）
        for i in range(split_count - 1, -1, -1):
            self.add_saved_chapter(
                title=final_titles[i],
                content=segments[i],
                position=index
            )
        
        stats = self.get_chapter_statistics()
        
        return {
            "success": True,
            "original_index": index,
            "original_title": original_title,
            "split_count": split_count,
            "new_titles": final_titles,
            "affected_chapters": list(range(index, index + split_count)),
            "total_chapters": stats.get("total_chapters", 0) if stats.get("success") else 0
        }
    
    def move_saved_chapter(self, from_index: int, to_index: int) -> Dict[str, Any]:
        """
        移动章节到新位置（重排章节）
        
        Args:
            from_index: 原始位置索引
            to_index: 目标位置索引
            
        Returns:
            移动结果
            
        示例：将章节 5 移动到位置 2 → from_index=5, to_index=2
        """
        # 相同位置无需移动
        if from_index == to_index:
            return {
                "success": True,
                "message": "章节位置未变化",
                "from_index": from_index,
                "to_index": to_index,
                "affected_chapters": [from_index]
            }
        
        # 读取要移动的章节
        read_result = self.read_saved_chapter(from_index)
        if not read_result["success"]:
            return {
                "success": False,
                "error": read_result.get("error", f"章节 {from_index} 不存在")
            }
        
        title = read_result.get("title", "")
        content = read_result.get("content", "")
        
        # 删除原位置的章节
        self.delete_saved_chapter(from_index, renumber=True)
        
        # 在新位置添加章节
        # 由于删除后索引会变化，需要调整目标位置
        actual_to_index = to_index if from_index > to_index else to_index
        self.add_saved_chapter(
            title=title,
            content=content,
            position=actual_to_index
        )
        
        stats = self.get_chapter_statistics()
        
        # 计算影响的范围
        if from_index < to_index:
            affected_range = list(range(from_index, to_index + 1))
        else:
            affected_range = list(range(to_index, from_index + 1))
        
        return {
            "success": True,
            "title": title,
            "from_index": from_index,
            "to_index": to_index,
            "affected_chapters": affected_range,
            "total_chapters": stats.get("total_chapters", 0) if stats.get("success") else 0
        }