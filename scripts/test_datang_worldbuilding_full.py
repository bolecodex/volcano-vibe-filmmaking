#!/usr/bin/env python3
"""
完整测试脚本 - 《大唐第一家丁》世界观构建

测试 WorldbuildingAgent 完整流程并生成 HTML 可视化

使用方法:
    python scripts/test_datang_worldbuilding_full.py
    python scripts/test_datang_worldbuilding_full.py --chapters 5
    python scripts/test_datang_worldbuilding_full.py --output ./my_output
    
参数:
    --chapters: 处理的章节数量 (默认: 10)
    --output: 输出目录 (默认: ./test_output)
"""

import sys
import os
import json
import time
import argparse
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
import html

# 添加项目根目录到 path
sys.path.insert(0, str(Path(__file__).parent.parent))


# ============================================================================
# 数据模型
# ============================================================================

@dataclass
class StepResult:
    """单个处理步骤的结果"""
    step_name: str
    success: bool
    duration: float
    output_path: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class TestResult:
    """完整测试运行的结果"""
    success: bool
    total_duration: float
    chapters_count: int
    characters_count: int
    worldbuilding_summary: Dict[str, Any]
    html_output_path: str
    errors: List[str] = field(default_factory=list)


# ============================================================================
# ProgressReporter 类
# ============================================================================

class ProgressReporter:
    """报告测试执行进度"""
    
    WIDTH = 70
    
    def __init__(self, verbose: bool = True):
        """
        初始化报告器
        
        Args:
            verbose: 是否输出详细日志
        """
        self.verbose = verbose
        self.start_time: Optional[float] = None
    
    def print_header(self, title: str, novel_title: str = "") -> None:
        """
        打印测试头部
        
        Args:
            title: 测试标题
            novel_title: 小说标题
        """
        if not self.verbose:
            return
        
        self.start_time = time.time()
        
        print()
        print("╔" + "═" * (self.WIDTH - 2) + "╗")
        print("║" + f" {title} ".center(self.WIDTH - 2) + "║")
        if novel_title:
            print("║" + f" {novel_title} ".center(self.WIDTH - 2) + "║")
        print("╚" + "═" * (self.WIDTH - 2) + "╝")
        print()
    
    def print_step_start(self, step_name: str) -> None:
        """
        打印步骤开始
        
        Args:
            step_name: 步骤名称
        """
        if not self.verbose:
            return
        
        print()
        print("─" * self.WIDTH)
        print(f"▶ {step_name}")
        print("─" * self.WIDTH)
    
    def print_step_complete(
        self, 
        step_name: str, 
        duration: float, 
        success: bool,
        details: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        打印步骤完成
        
        Args:
            step_name: 步骤名称
            duration: 耗时（秒）
            success: 是否成功
            details: 额外详情
        """
        if not self.verbose:
            return
        
        status = "✅ 成功" if success else "❌ 失败"
        print(f"  {status} | 耗时: {duration:.1f}s")
        
        if details:
            for key, value in details.items():
                print(f"  • {key}: {value}")
    
    def print_summary(self, result: TestResult) -> None:
        """
        打印最终总结
        
        Args:
            result: 测试结果
        """
        if not self.verbose:
            return
        
        print()
        print("═" * self.WIDTH)
        print(" 测试总结 ".center(self.WIDTH))
        print("═" * self.WIDTH)
        print()
        
        status = "✅ 成功" if result.success else "❌ 失败"
        print(f"  状态: {status}")
        print(f"  总耗时: {result.total_duration:.1f}s")
        print(f"  章节数: {result.chapters_count}")
        print(f"  角色数: {result.characters_count}")
        
        if result.worldbuilding_summary:
            print()
            print("  世界观数据:")
            for key, value in result.worldbuilding_summary.items():
                print(f"    • {key}: {value}")
        
        if result.html_output_path:
            print()
            print(f"  📄 HTML 输出: {result.html_output_path}")
        
        if result.errors:
            print()
            print("  ⚠️ 错误:")
            for error in result.errors:
                print(f"    • {error}")
        
        print()
        print("═" * self.WIDTH)
    
    def print_error(self, message: str) -> None:
        """
        打印错误消息
        
        Args:
            message: 错误消息
        """
        print(f"  ❌ 错误: {message}")
    
    def print_warning(self, message: str) -> None:
        """
        打印警告消息
        
        Args:
            message: 警告消息
        """
        if self.verbose:
            print(f"  ⚠️  警告: {message}")
    
    def print_info(self, message: str) -> None:
        """
        打印信息消息
        
        Args:
            message: 信息消息
        """
        if self.verbose:
            print(f"  ℹ️  {message}")


# ============================================================================
# TestRunner 类
# ============================================================================

class TestRunner:
    """测试运行器 - 编排完整测试流程"""
    
    def __init__(
        self,
        novel_file: str,
        output_dir: str,
        max_chapters: Optional[int] = None
    ):
        """
        初始化测试运行器
        
        Args:
            novel_file: 小说文件路径
            output_dir: 输出目录
            max_chapters: 最大处理章节数 (None = 全部)
        """
        self.novel_file = Path(novel_file)
        self.output_dir = Path(output_dir)
        self.max_chapters = max_chapters
        
        self.reporter = ProgressReporter(verbose=True)
        self.output_manager = None
        self.step_results: List[StepResult] = []
        self.errors: List[str] = []
        
        # 结果数据
        self.chapters_count = 0
        self.characters_count = 0
        self.worldbuilding_data: Optional[Dict] = None
    
    def run(self) -> TestResult:
        """
        执行完整测试流程
        
        Returns:
            测试结果
        """
        start_time = time.time()
        
        # 打印头部
        novel_title = self.novel_file.stem if self.novel_file.exists() else "未知小说"
        self.reporter.print_header("WorldbuildingAgent 完整测试", novel_title)
        
        # 检查小说文件
        if not self.novel_file.exists():
            self.reporter.print_error(f"小说文件不存在: {self.novel_file}")
            return TestResult(
                success=False,
                total_duration=time.time() - start_time,
                chapters_count=0,
                characters_count=0,
                worldbuilding_summary={},
                html_output_path="",
                errors=[f"小说文件不存在: {self.novel_file}"]
            )
        
        # 初始化输出管理器
        try:
            self._init_output_manager()
        except Exception as e:
            error_msg = f"初始化输出管理器失败: {str(e)}"
            self.reporter.print_error(error_msg)
            return TestResult(
                success=False,
                total_duration=time.time() - start_time,
                chapters_count=0,
                characters_count=0,
                worldbuilding_summary={},
                html_output_path="",
                errors=[error_msg]
            )
        
        # 执行各步骤 - 使用优雅降级策略
        chapters_success = False
        characters_success = False
        worldbuilding_success = False
        
        # Step 1: 分割章节 (必需步骤)
        try:
            result = self.step_split_chapters()
            self.step_results.append(result)
            if result.success:
                chapters_success = True
            else:
                self.errors.append(result.error or "章节分割失败")
        except Exception as e:
            error_msg = f"章节分割异常: {str(e)}"
            self.errors.append(error_msg)
            self.reporter.print_error(error_msg)
        
        # Step 2: 提取角色 (可选步骤 - 失败不阻止后续)
        if chapters_success:
            try:
                result = self.step_extract_characters()
                self.step_results.append(result)
                if result.success:
                    characters_success = True
                else:
                    # 角色提取失败不阻止后续步骤，只记录警告
                    self.errors.append(f"角色提取失败 (非致命): {result.error or '未知错误'}")
                    self.reporter.print_info("角色提取失败，继续执行世界观分析...")
            except Exception as e:
                error_msg = f"角色提取异常 (非致命): {str(e)}"
                self.errors.append(error_msg)
                self.reporter.print_info("角色提取异常，继续执行世界观分析...")
        
        # Step 3: 分析世界观 (必需步骤)
        if chapters_success:
            try:
                result = self.step_analyze_worldbuilding()
                self.step_results.append(result)
                if result.success:
                    worldbuilding_success = True
                else:
                    self.errors.append(result.error or "世界观分析失败")
            except Exception as e:
                error_msg = f"世界观分析异常: {str(e)}"
                self.errors.append(error_msg)
                self.reporter.print_error(error_msg)
        
        # Step 4: 生成 HTML (可选步骤 - 需要世界观数据)
        html_path = ""
        if worldbuilding_success and self.worldbuilding_data:
            try:
                result = self.step_generate_html()
                self.step_results.append(result)
                if result.success:
                    html_path = result.output_path or ""
                else:
                    self.errors.append(f"HTML 生成失败 (非致命): {result.error or '未知错误'}")
            except Exception as e:
                error_msg = f"HTML 生成异常 (非致命): {str(e)}"
                self.errors.append(error_msg)
                self.reporter.print_error(error_msg)
        
        # 计算总耗时
        total_duration = time.time() - start_time
        
        # 构建世界观摘要
        worldbuilding_summary = {}
        if self.worldbuilding_data:
            worldbuilding_summary = {
                "势力数": len(self.worldbuilding_data.get("factions", [])),
                "地点数": len(self.worldbuilding_data.get("locations", [])),
                "物品数": len(self.worldbuilding_data.get("artifacts", [])),
                "小说类型": self.worldbuilding_data.get("meta", {}).get("novel_type", "未知"),
            }
        
        # 判断整体成功状态 - 只要核心步骤成功就算成功
        overall_success = chapters_success and worldbuilding_success
        
        # 创建结果
        test_result = TestResult(
            success=overall_success,
            total_duration=total_duration,
            chapters_count=self.chapters_count,
            characters_count=self.characters_count,
            worldbuilding_summary=worldbuilding_summary,
            html_output_path=html_path,
            errors=self.errors
        )
        
        # 打印总结
        self.reporter.print_summary(test_result)
        
        return test_result
    
    def _init_output_manager(self) -> None:
        """初始化输出管理器"""
        from schemas import OutputManager
        
        # 创建输出目录
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建项目目录
        project_name = self.novel_file.stem.replace("《", "").replace("》", "").split("作者")[0].strip()
        project_dir = self.output_dir / project_name
        project_dir.mkdir(parents=True, exist_ok=True)
        
        self.output_manager = OutputManager(str(project_dir))
        self.output_manager.ensure_initialized(
            project_name=project_name,
            source_novel=str(self.novel_file)
        )
    
    def step_split_chapters(self) -> StepResult:
        """
        Step 1: 分割章节
        
        Returns:
            步骤结果
        """
        self.reporter.print_step_start("Step 1: 分割章节 (ChapterSplitterAgent)")
        start_time = time.time()
        
        try:
            from agents.splitter_agent import ChapterSplitterAgent
            
            agent = ChapterSplitterAgent(
                output_manager=self.output_manager,
                verbose=True
            )
            
            result = agent.process_quick(
                novel_file=str(self.novel_file),
                project_name=self.output_manager._load_manifest()["project_name"]
            )
            
            duration = time.time() - start_time
            
            if result.get("success"):
                state = result.get("state", {})
                chapters = state.get("chapters", [])
                total_chapters = len(chapters)
                
                # 应用章节限制
                if self.max_chapters and total_chapters > self.max_chapters:
                    self.chapters_count = self.max_chapters
                    self.reporter.print_info(f"章节限制: 仅处理前 {self.max_chapters} 章 (共 {total_chapters} 章)")
                    
                    # 限制章节文件 - 删除超出限制的章节文件
                    self._limit_chapter_files(self.max_chapters)
                else:
                    self.chapters_count = total_chapters
                
                self.reporter.print_step_complete(
                    "章节分割",
                    duration,
                    True,
                    {"总章节数": total_chapters, "处理章节数": self.chapters_count}
                )
                
                return StepResult(
                    step_name="split_chapters",
                    success=True,
                    duration=duration,
                    output_path=state.get("output_dir"),
                    details={"chapters_count": self.chapters_count, "total_chapters": total_chapters}
                )
            else:
                error = result.get("error", "未知错误")
                self.reporter.print_step_complete("章节分割", duration, False)
                self.reporter.print_error(error)
                
                return StepResult(
                    step_name="split_chapters",
                    success=False,
                    duration=duration,
                    error=error
                )
                
        except Exception as e:
            duration = time.time() - start_time
            error = str(e)
            self.reporter.print_step_complete("章节分割", duration, False)
            self.reporter.print_error(error)
            
            return StepResult(
                step_name="split_chapters",
                success=False,
                duration=duration,
                error=error
            )
    
    def _limit_chapter_files(self, max_chapters: int) -> None:
        """
        限制章节文件数量
        
        删除超出限制的章节文件，并更新 index.json
        
        Args:
            max_chapters: 最大章节数
        """
        chapters_dir = self.output_manager.root_dir / "phase1_analysis" / "chapters"
        
        if not chapters_dir.exists():
            return
        
        # 获取所有章节文件
        chapter_files = sorted(chapters_dir.glob("chapter_*.txt"))
        
        # 删除超出限制的章节文件
        for chapter_file in chapter_files[max_chapters:]:
            try:
                chapter_file.unlink()
                self.reporter.print_info(f"删除章节文件: {chapter_file.name}")
            except Exception as e:
                self.reporter.print_warning(f"无法删除章节文件 {chapter_file.name}: {e}")
        
        # 更新 index.json
        index_file = chapters_dir / "index.json"
        if index_file.exists():
            try:
                with open(index_file, 'r', encoding='utf-8') as f:
                    index_data = json.load(f)
                
                # Handle both possible index.json formats
                if "chapters" in index_data:
                    index_data["chapters"] = index_data["chapters"][:max_chapters]
                    index_data["total_chapters"] = max_chapters
                
                if "files" in index_data:
                    index_data["files"] = index_data["files"][:max_chapters]
                    index_data["file_count"] = max_chapters
                
                with open(index_file, 'w', encoding='utf-8') as f:
                    json.dump(index_data, f, ensure_ascii=False, indent=2)
                    
            except Exception as e:
                self.reporter.print_warning(f"无法更新 index.json: {e}")
    
    def step_extract_characters(self) -> StepResult:
        """
        Step 2: 提取角色
        
        Returns:
            步骤结果
        """
        self.reporter.print_step_start("Step 2: 提取角色 (CharacterAgent)")
        start_time = time.time()
        
        try:
            from agents.character_agent import CharacterAgent
            
            agent = CharacterAgent(
                output_manager=self.output_manager,
                verbose=True
            )
            
            result = agent.process()
            
            duration = time.time() - start_time
            
            if result.get("success"):
                characters = agent.get_characters()
                self.characters_count = len(characters)
                
                self.reporter.print_step_complete(
                    "角色提取",
                    duration,
                    True,
                    {"角色数": self.characters_count}
                )
                
                return StepResult(
                    step_name="extract_characters",
                    success=True,
                    duration=duration,
                    details={"characters_count": self.characters_count}
                )
            else:
                error = result.get("error", "未知错误")
                self.reporter.print_step_complete("角色提取", duration, False)
                self.reporter.print_error(error)
                
                return StepResult(
                    step_name="extract_characters",
                    success=False,
                    duration=duration,
                    error=error
                )
                
        except Exception as e:
            duration = time.time() - start_time
            error = str(e)
            self.reporter.print_step_complete("角色提取", duration, False)
            self.reporter.print_error(error)
            
            return StepResult(
                step_name="extract_characters",
                success=False,
                duration=duration,
                error=error
            )
    
    def step_analyze_worldbuilding(self) -> StepResult:
        """
        Step 3: 分析世界观
        
        Returns:
            步骤结果
        """
        self.reporter.print_step_start("Step 3: 分析世界观 (WorldbuildingAgent)")
        start_time = time.time()
        
        try:
            from agents.worldbuilding_agent import WorldbuildingAgent
            
            agent = WorldbuildingAgent(
                output_manager=self.output_manager,
                verbose=True,
                chapters_per_group=5
            )
            
            result = agent.process()
            
            duration = time.time() - start_time
            
            if result.get("success"):
                self.worldbuilding_data = agent.get_worldbuilding_data()
                
                details = {}
                if self.worldbuilding_data:
                    details = {
                        "势力数": len(self.worldbuilding_data.get("factions", [])),
                        "地点数": len(self.worldbuilding_data.get("locations", [])),
                        "物品数": len(self.worldbuilding_data.get("artifacts", [])),
                    }
                
                self.reporter.print_step_complete(
                    "世界观分析",
                    duration,
                    True,
                    details
                )
                
                return StepResult(
                    step_name="analyze_worldbuilding",
                    success=True,
                    duration=duration,
                    details=details
                )
            else:
                error = result.get("error", "未知错误")
                self.reporter.print_step_complete("世界观分析", duration, False)
                self.reporter.print_error(error)
                
                return StepResult(
                    step_name="analyze_worldbuilding",
                    success=False,
                    duration=duration,
                    error=error
                )
                
        except Exception as e:
            duration = time.time() - start_time
            error = str(e)
            self.reporter.print_step_complete("世界观分析", duration, False)
            self.reporter.print_error(error)
            
            return StepResult(
                step_name="analyze_worldbuilding",
                success=False,
                duration=duration,
                error=error
            )
    
    def step_generate_html(self) -> StepResult:
        """
        Step 4: 生成 HTML 可视化
        
        Returns:
            步骤结果
        """
        self.reporter.print_step_start("Step 4: 生成 HTML 可视化")
        start_time = time.time()
        
        try:
            from scripts.html_generator import HTMLGenerator
            
            if not self.worldbuilding_data:
                return StepResult(
                    step_name="generate_html",
                    success=False,
                    duration=time.time() - start_time,
                    error="没有世界观数据可生成 HTML"
                )
            
            # 获取小说标题
            novel_title = self.novel_file.stem.replace("《", "").replace("》", "").split("作者")[0].strip()
            
            # 生成 HTML 文件路径
            html_path = self.output_dir / f"{novel_title}_worldbuilding.html"
            
            # 同时保存 JSON 数据
            json_path = self.output_dir / f"{novel_title}_worldbuilding.json"
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(self.worldbuilding_data, f, ensure_ascii=False, indent=2)
            
            # 使用 HTMLGenerator 生成 HTML
            generator = HTMLGenerator(self.worldbuilding_data, novel_title)
            generator.generate()
            generator.save(str(html_path))
            
            duration = time.time() - start_time
            
            self.reporter.print_step_complete(
                "HTML 生成",
                duration,
                True,
                {"输出文件": str(html_path)}
            )
            
            return StepResult(
                step_name="generate_html",
                success=True,
                duration=duration,
                output_path=str(html_path),
                details={"json_path": str(json_path)}
            )
            
        except Exception as e:
            duration = time.time() - start_time
            error = str(e)
            self.reporter.print_step_complete("HTML 生成", duration, False)
            self.reporter.print_error(error)
            
            return StepResult(
                step_name="generate_html",
                success=False,
                duration=duration,
                error=error
            )


# ============================================================================
# CLI 入口
# ============================================================================

def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="WorldbuildingAgent 完整测试脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python scripts/test_datang_worldbuilding_full.py
  python scripts/test_datang_worldbuilding_full.py --chapters 5
  python scripts/test_datang_worldbuilding_full.py --output ./my_output
  python scripts/test_datang_worldbuilding_full.py --chapters 10 --output ./test_results
  python scripts/test_datang_worldbuilding_full.py --novel ./my_novel.txt
        """
    )
    
    parser.add_argument(
        "--chapters",
        type=int,
        default=10,
        help="处理的章节数量 (默认: 10)"
    )
    
    parser.add_argument(
        "--output",
        type=str,
        default="./test_output",
        help="输出目录 (默认: ./test_output)"
    )
    
    parser.add_argument(
        "--novel",
        type=str,
        default=None,
        help="小说文件路径 (默认: test-xiaoshuo/《大唐第一家丁》作者：君如意.txt)"
    )
    
    return parser.parse_args()


def main():
    """主函数"""
    args = parse_args()
    
    # 确定小说文件路径
    if args.novel:
        novel_file = Path(args.novel)
    else:
        # 默认小说文件路径
        novel_file = Path(__file__).parent.parent / "test-xiaoshuo" / "《大唐第一家丁》作者：君如意.txt"
    
    # 检查小说文件是否存在 (早期检查，提供清晰的错误消息)
    if not novel_file.exists():
        print()
        print("╔" + "═" * 68 + "╗")
        print("║" + " ❌ 错误: 小说文件不存在 ".center(68) + "║")
        print("╚" + "═" * 68 + "╝")
        print()
        print(f"  文件路径: {novel_file}")
        print()
        print("  请确保小说文件存在于以下位置:")
        print(f"    {novel_file.parent}/")
        print()
        sys.exit(1)
    
    # 创建测试运行器
    runner = TestRunner(
        novel_file=str(novel_file),
        output_dir=args.output,
        max_chapters=args.chapters
    )
    
    # 执行测试
    result = runner.run()
    
    # 返回退出码
    sys.exit(0 if result.success else 1)


if __name__ == "__main__":
    main()
