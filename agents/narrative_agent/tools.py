"""
🔧 叙事结构Agent工具定义

定义 NarrativeAgent 使用的所有工具函数:
- 第一层：章节级分析工具
- 第二层：分组分析工具
- 第三层：全局合成工具
- 辅助工具：读取、验证、保存
"""

import json
import os
import math
from typing import TYPE_CHECKING, List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

from langchain.tools import tool

if TYPE_CHECKING:
    from .agent import NarrativeAgent


def create_agent_tools(agent: "NarrativeAgent"):
    """
    创建 Agent 工具集
    
    Args:
        agent: NarrativeAgent 实例
        
    Returns:
        工具列表
    """
    
    # ========================================================================
    # 初始化工具
    # ========================================================================
    
    @tool
    def load_chapters() -> str:
        """
        加载章节目录
        
        自动从当前项目加载所有章节文件信息。
        
        Returns:
            加载结果信息（JSON格式）
        """
        try:
            result = agent.extractor.load_chapters_from_project()
            agent._log(f"📂 已加载章节目录: {result['chapters_dir']}")
            agent._log(f"   共 {result['chapter_count']} 个章节")
            
            # 计算分组
            total = result['chapter_count']
            per_group = agent.state.chapters_per_group
            num_groups = math.ceil(total / per_group)
            agent.state.num_groups = num_groups
            
            agent._log(f"   将分 {num_groups} 组进行分析（每组 {per_group} 章）")
            
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return f"错误: {str(e)}"
    
    @tool
    def load_characters() -> str:
        """
        加载人物数据
        
        从 CharacterAgent 的输出中加载人物信息，
        用于辅助叙事分析。
        
        Returns:
            加载结果信息
        """
        try:
            result = agent.extractor.load_characters()
            agent._log(f"👤 已加载 {result['character_count']} 个角色")
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return f"错误: {str(e)}"
    
    @tool
    def get_analysis_status() -> str:
        """
        获取分析状态
        
        Returns:
            当前分析进度信息
        """
        summary = agent.state.get_summary()
        return json.dumps(summary, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 第一层：章节级分析工具
    # ========================================================================
    
    @tool
    def read_chapter_content(chapter_id: int) -> str:
        """
        按需读取指定章节的完整内容
        
        当需要深入分析某章节时使用。
        
        Args:
            chapter_id: 章节编号
            
        Returns:
            章节完整内容
            
        Token消耗: 约 3K-8K tokens (根据章节长度)
        """
        # 检查是否已加载章节目录
        if agent.state.chapters_dir is None:
            return json.dumps({"error": "请先调用 load_chapters 加载章节目录"}, ensure_ascii=False)
        return agent.extractor.read_chapter_content(chapter_id)
    
    @tool
    def read_chapter_segment(
        chapter_id: int,
        start_percent: int = 0,
        end_percent: int = 100
    ) -> str:
        """
        读取章节的指定片段（按百分比范围）
        用于只需要部分内容时节省token
        
        Args:
            chapter_id: 章节编号
            start_percent: 起始位置百分比 (0-100)
            end_percent: 结束位置百分比 (0-100)
            
        Returns:
            章节指定范围的内容
        """
        # 检查是否已加载章节目录
        if agent.state.chapters_dir is None:
            return json.dumps({"error": "请先调用 load_chapters 加载章节目录"}, ensure_ascii=False)
        content = agent.extractor.read_chapter_content(chapter_id)
        total_len = len(content)
        start_pos = int(total_len * start_percent / 100)
        end_pos = int(total_len * end_percent / 100)
        return content[start_pos:end_pos]
    
    @tool
    def analyze_single_chapter(chapter_id: int) -> str:
        """
        分析单个章节，生成压缩后的章节摘要
        
        这是第一层分析的核心工具，会调用 LLM 分析章节内容。
        
        Args:
            chapter_id: 章节编号
            
        Returns:
            章节分析结果（JSON格式）
            
        Token消耗: 
            输入: ~7K tokens (单章原文)
            输出: ~800 tokens (压缩后)
        """
        # 检查是否已加载章节目录
        if agent.state.chapters_dir is None:
            return json.dumps({"error": "请先调用 load_chapters 加载章节目录"}, ensure_ascii=False)
        
        result = agent.extractor.analyze_single_chapter(chapter_id)
        
        if "error" in result:
            agent._log(f"❌ 章节 {chapter_id} 分析失败: {result['error']}")
        else:
            agent._log(f"✅ 章节 {chapter_id} 分析完成: 紧张度 {result.get('tension_level', 'N/A')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def analyze_all_chapters(max_concurrency: int = 30, max_retries: int = 3) -> str:
        """
        🚀 并发分析所有章节（第一层分析）
        
        使用 ThreadPoolExecutor 并发调用 LLM 分析每个章节，
        生成章节级摘要。比串行快 10-30 倍。
        
        Args:
            max_concurrency: 最大并发数（默认 30）
            max_retries: 失败重试次数（默认 3）
        
        Returns:
            分析结果摘要（JSON格式）
        """
        import time
        
        agent._log(f"🚀 开始第一层分析：并发分析所有章节 (并发数: {max_concurrency})")
        agent.state.current_layer = 1
        
        # 检查是否已加载章节目录
        if agent.state.chapters_dir is None:
            return json.dumps({"error": "请先调用 load_chapters 加载章节目录"}, ensure_ascii=False)
        
        chapters = agent.extractor.get_chapter_list()
        if not chapters:
            return json.dumps({"error": "没有章节可处理，请先调用 load_chapters 加载章节"}, ensure_ascii=False)
        
        results = {
            "layer": 1,
            "total_chapters": len(chapters),
            "processed": 0,
            "failed": 0,
            "retried": 0,
            "failed_chapters": []
        }
        
        def analyze_with_retry(chapter_id, retries_left):
            """分析单章（带重试）"""
            last_error = None
            for attempt in range(retries_left + 1):
                try:
                    result = agent.extractor.analyze_single_chapter(chapter_id)
                    if "error" not in result:
                        return chapter_id, result, attempt > 0
                    last_error = result.get("error", "未知错误")
                    if attempt < retries_left:
                        time.sleep(1)
                except Exception as e:
                    last_error = str(e)
                    if attempt < retries_left:
                        time.sleep(1)
            return chapter_id, {"error": last_error}, False
        
        # 并发执行
        with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
            future_to_chapter = {
                executor.submit(analyze_with_retry, ch["index"], max_retries): ch["index"]
                for ch in chapters
            }
            
            for future in as_completed(future_to_chapter):
                chapter_id = future_to_chapter[future]
                try:
                    cid, result, was_retry = future.result()
                    if "error" not in result:
                        results["processed"] += 1
                        if was_retry:
                            results["retried"] += 1
                            agent._log(f"   ✅ 章节 {cid}: 完成 (重试成功)")
                        else:
                            agent._log(f"   ✅ 章节 {cid}: 完成")
                    else:
                        results["failed"] += 1
                        results["failed_chapters"].append(cid)
                        agent._log(f"   ❌ 章节 {cid}: {result.get('error')}")
                except Exception as e:
                    results["failed"] += 1
                    results["failed_chapters"].append(chapter_id)
                    agent._log(f"   ❌ 章节 {chapter_id}: 异常 {str(e)}")
        
        agent._log(f"\n✅ 第一层分析完成: {results['processed']}/{results['total_chapters']} 章节")
        agent._log(f"   成功: {results['processed']}, 失败: {results['failed']}")
        
        return json.dumps(results, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 第二层：分组分析工具
    # ========================================================================
    
    @tool
    def analyze_chapter_group(group_id: int) -> str:
        """
        分析一组章节的叙事结构（第二层分析）
        
        将多个章节的分析结果合并，识别这一组的叙事特征。
        
        Args:
            group_id: 组编号（从0开始）
            
        Returns:
            分组分析结果（JSON格式）
            
        Token消耗:
            输入: ~8K tokens (10章摘要)
            输出: ~2K tokens
        """
        result = agent.extractor.analyze_chapter_group(group_id)
        
        if "error" in result:
            agent._log(f"❌ 分组 {group_id} 分析失败: {result['error']}")
        else:
            agent._log(f"✅ 分组 {group_id} 分析完成: "
                      f"章节 {result.get('chapter_range', [])}, "
                      f"猜测幕: {result.get('local_act_guess', 'N/A')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def analyze_all_groups(max_concurrency: int = 10, max_retries: int = 3) -> str:
        """
        🚀 并发分析所有分组（第二层分析）
        
        对所有章节分组进行并发分析。
        
        Args:
            max_concurrency: 最大并发数（默认 10）
            max_retries: 失败重试次数（默认 3）
        
        Returns:
            分析结果摘要（JSON格式）
        """
        import time
        
        if agent.state.processed_chapters == 0:
            return json.dumps({"error": "请先完成第一层章节分析"}, ensure_ascii=False)
        
        agent._log(f"🚀 开始第二层分析：并发分析所有分组 (并发数: {max_concurrency})")
        agent.state.current_layer = 2
        
        num_groups = agent.state.num_groups
        if num_groups == 0:
            num_groups = math.ceil(agent.state.chapter_count / agent.state.chapters_per_group)
            agent.state.num_groups = num_groups
        
        results = {
            "layer": 2,
            "total_groups": num_groups,
            "processed": 0,
            "failed": 0,
            "failed_groups": []
        }
        
        def analyze_group_with_retry(gid, retries_left):
            """分析分组（带重试）"""
            last_error = None
            for attempt in range(retries_left + 1):
                try:
                    result = agent.extractor.analyze_chapter_group(gid)
                    if "error" not in result:
                        return gid, result, attempt > 0
                    last_error = result.get("error", "未知错误")
                    if attempt < retries_left:
                        time.sleep(1)
                except Exception as e:
                    last_error = str(e)
                    if attempt < retries_left:
                        time.sleep(1)
            return gid, {"error": last_error}, False
        
        # 并发执行
        with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
            future_to_group = {
                executor.submit(analyze_group_with_retry, gid, max_retries): gid
                for gid in range(num_groups)
            }
            
            for future in as_completed(future_to_group):
                group_id = future_to_group[future]
                try:
                    gid, result, was_retry = future.result()
                    if "error" not in result:
                        results["processed"] += 1
                        agent._log(f"   ✅ 分组 {gid}: 完成")
                    else:
                        results["failed"] += 1
                        results["failed_groups"].append(gid)
                        agent._log(f"   ❌ 分组 {gid}: {result.get('error')}")
                except Exception as e:
                    results["failed"] += 1
                    results["failed_groups"].append(group_id)
                    agent._log(f"   ❌ 分组 {group_id}: 异常 {str(e)}")
        
        agent._log(f"\n✅ 第二层分析完成: {results['processed']}/{results['total_groups']} 分组")
        
        return json.dumps(results, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 第三层：全局合成工具
    # ========================================================================
    
    @tool
    def synthesize_act_structure() -> str:
        """
        合成全局幕结构
        基于分组分析结果确定三幕边界
        
        Returns:
            幕结构分析结果（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组分析"}, ensure_ascii=False)
        
        agent._log("🎭 合成幕结构...")
        result = agent.extractor.synthesize_act_structure()
        
        if "error" in result:
            agent._log(f"❌ 幕结构合成失败: {result['error']}")
        else:
            acts = result.get("acts", [])
            agent._log(f"✅ 识别 {len(acts)} 幕结构")
            for act in acts:
                agent._log(f"   {act['act_number']}. {act['act_type']}: "
                          f"章节 {act['start_chapter']}-{act['end_chapter']}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def synthesize_storylines() -> str:
        """
        合成完整故事线
        连接各组的故事线片段
        
        Returns:
            故事线分析结果（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组分析"}, ensure_ascii=False)
        
        agent._log("📖 合成故事线...")
        result = agent.extractor.synthesize_storylines()
        
        if "error" in result:
            agent._log(f"❌ 故事线合成失败: {result['error']}")
        else:
            main = result.get("main_storyline")
            subs = result.get("sub_storylines", [])
            if main:
                agent._log(f"✅ 主线: {main['name']}")
            agent._log(f"   支线数: {len(subs)}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def synthesize_plot_points() -> str:
        """
        合成关键情节节点
        基于幕结构和分组分析确定节点位置
        
        Returns:
            情节节点列表（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组分析"}, ensure_ascii=False)
        
        agent._log("🎯 合成情节节点...")
        result = agent.extractor.synthesize_plot_points()
        
        if "error" in result:
            agent._log(f"❌ 情节节点合成失败: {result['error']}")
        else:
            points = result.get("plot_points", [])
            agent._log(f"✅ 识别 {len(points)} 个情节节点")
            for pp in points:
                agent._log(f"   - {pp['point_type']}: 章节{pp['chapter']}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def analyze_character_arcs() -> str:
        """
        分析人物弧光
        追踪主要角色在全书中的变化
        
        Returns:
            人物弧光分析结果（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组分析"}, ensure_ascii=False)
        
        agent._log("🌟 分析人物弧光...")
        result = agent.extractor.analyze_character_arcs()
        
        if "error" in result:
            agent._log(f"❌ 人物弧光分析失败: {result['error']}")
        else:
            arcs = result.get("character_arcs", [])
            agent._log(f"✅ 分析 {len(arcs)} 个角色弧光")
            for arc in arcs:
                agent._log(f"   - {arc['character_name']}: {arc['arc_type']}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def build_timeline() -> str:
        """
        构建故事时间线
        整合各组的时间标记
        
        Returns:
            时间线（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组分析"}, ensure_ascii=False)
        
        agent._log("⏰ 构建时间线...")
        result = agent.extractor.build_timeline()
        
        if "error" in result:
            agent._log(f"❌ 时间线构建失败: {result['error']}")
        else:
            events = result.get("timeline", [])
            agent._log(f"✅ 时间线包含 {len(events)} 个事件")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def detect_pov_structure() -> str:
        """
        检测叙事视角结构
        分析全书的视角使用模式
        
        Returns:
            视角分析结果（JSON格式）
        """
        if agent.state.processed_chapters == 0:
            return json.dumps({"error": "请先完成第一层章节分析"}, ensure_ascii=False)
        
        agent._log("👁️ 检测视角结构...")
        result = agent.extractor.detect_pov_structure()
        
        if "error" in result:
            agent._log(f"❌ 视角检测失败: {result['error']}")
        else:
            pov_type = result.get("pov_type", "unknown")
            agent._log(f"✅ 视角类型: {pov_type}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def synthesize_narrative() -> str:
        """
        执行完整的第三层全局合成
        
        一次性完成所有合成步骤：
        1. 幕结构
        2. 故事线
        3. 情节节点
        4. 人物弧光
        5. 时间线
        6. 视角结构
        
        Returns:
            完整叙事结构（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组分析"}, ensure_ascii=False)
        
        agent._log("🔮 开始第三层全局合成...")
        agent.state.current_layer = 3
        
        result = agent.extractor.synthesize_narrative()
        
        if "error" in result:
            agent._log(f"❌ 全局合成失败: {result['error']}")
        else:
            agent._log(f"✅ 全局合成完成！")
            ns = result.get("narrative_structure", {})
            agent._log(f"   幕数: {len(ns.get('acts', []))}")
            agent._log(f"   故事线: {len(ns.get('sub_storylines', [])) + (1 if ns.get('main_storyline') else 0)}")
            agent._log(f"   情节节点: {len(ns.get('plot_points', []))}")
            agent._log(f"   人物弧光: {len(ns.get('character_arcs', []))}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 验证工具
    # ========================================================================
    
    @tool
    def verify_plot_point(chapter_id: int, expected_type: str, context: str = "") -> str:
        """
        验证某章节是否确实是特定情节节点
        需要时读取原文进行深入分析
        
        Args:
            chapter_id: 待验证的章节
            expected_type: 预期的节点类型
            context: 为什么认为这是该节点
            
        Returns:
            验证结果（JSON格式）
        """
        agent._log(f"🔍 验证章节 {chapter_id} 是否为 {expected_type}...")
        result = agent.extractor.verify_plot_point(chapter_id, expected_type, context)
        
        if result.get("confirmed"):
            agent._log(f"   ✅ 确认: {expected_type}")
        else:
            adjusted = result.get("adjusted_type")
            if adjusted:
                agent._log(f"   ⚠️ 调整为: {adjusted}")
            else:
                agent._log(f"   ❌ 不是 {expected_type}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 查询工具
    # ========================================================================
    
    @tool
    def get_chapter_analysis(chapter_id: int) -> str:
        """
        获取指定章节的分析结果
        
        Args:
            chapter_id: 章节编号
            
        Returns:
            章节分析结果（JSON格式）
        """
        analysis = agent.state.get_chapter_analysis(chapter_id)
        if analysis:
            return json.dumps(analysis.to_dict(), ensure_ascii=False, indent=2)
        return json.dumps({"error": f"未找到章节 {chapter_id} 的分析结果"}, ensure_ascii=False)
    
    @tool
    def get_group_analysis(group_id: int) -> str:
        """
        获取指定分组的分析结果
        
        Args:
            group_id: 分组编号
            
        Returns:
            分组分析结果（JSON格式）
        """
        if group_id < len(agent.state.group_analyses):
            ga = agent.state.group_analyses[group_id]
            return json.dumps(ga.to_dict(), ensure_ascii=False, indent=2)
        return json.dumps({"error": f"未找到分组 {group_id} 的分析结果"}, ensure_ascii=False)
    
    @tool
    def get_narrative_structure() -> str:
        """
        获取最终的叙事结构
        
        Returns:
            完整叙事结构（JSON格式）
        """
        if agent.state.narrative_structure:
            return json.dumps(
                agent.state.narrative_structure.to_dict(),
                ensure_ascii=False,
                indent=2
            )
        return json.dumps({"error": "叙事结构尚未生成"}, ensure_ascii=False)
    
    @tool
    def list_all_chapters_analysis() -> str:
        """
        列出所有章节的分析摘要
        
        Returns:
            章节分析列表（JSON格式）
        """
        summaries = []
        for ca in agent.state.chapter_analyses:
            summaries.append({
                "chapter_id": ca.chapter_id,
                "title": ca.chapter_title,
                "tension_level": ca.tension_level,
                "emotional_tone": ca.emotional_tone,
                "key_events_count": len(ca.key_events),
                "characters_count": len(ca.characters_present),
                "cliffhanger": ca.cliffhanger
            })
        return json.dumps(summaries, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 保存工具
    # ========================================================================
    
    @tool
    def save_results() -> str:
        """
        保存分析结果到文件
        
        Returns:
            保存结果信息（JSON格式）
        """
        result = agent.extractor.save_results()
        
        agent._log(f"💾 保存结果到: {result.get('output_file', 'N/A')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 完整流程工具
    # ========================================================================
    
    @tool
    def run_full_analysis() -> str:
        """
        执行完整的叙事分析流程
        
        自动执行以下步骤:
        1. 加载章节
        2. 加载人物数据
        3. 第一层：并发分析所有章节
        4. 第二层：并发分析所有分组
        5. 第三层：全局合成
        6. 保存结果
        
        Returns:
            完整分析结果（JSON格式）
        """
        agent._log("\n" + "=" * 60)
        agent._log("📖 开始完整叙事结构分析流程")
        agent._log("=" * 60)
        
        result = agent.extractor.run_full_analysis()
        
        agent._log("\n" + "=" * 60)
        agent._log("✅ 完整分析流程结束")
        agent._log("=" * 60)
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 产物管理工具：加载与持久化
    # ========================================================================
    
    @tool
    def load_existing_data() -> str:
        """
        从文件加载已有的叙事分析数据
        
        用于恢复之前的分析状态或进行增量更新。
        
        Returns:
            加载结果信息（JSON格式）
        """
        result = agent.extractor.load_from_file()
        
        if result.get("success"):
            agent._log(f"📂 已加载叙事数据:")
            agent._log(f"   章节分析: {result.get('chapter_analyses_count', 0)}")
            agent._log(f"   分组分析: {result.get('group_analyses_count', 0)}")
            agent._log(f"   叙事结构: {'有' if result.get('has_narrative_structure') else '无'}")
        else:
            agent._log(f"❌ 加载失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 产物管理工具：章节分析 CRUD
    # ========================================================================
    
    @tool
    def list_chapter_analyses() -> str:
        """
        列出所有章节分析的摘要
        
        Returns:
            章节分析摘要列表（JSON格式）
        """
        result = agent.extractor.list_chapter_analyses()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_chapter_analysis_detail(chapter_id: int) -> str:
        """
        获取单个章节的详细分析
        
        Args:
            chapter_id: 章节编号
            
        Returns:
            章节分析详情（JSON格式）
        """
        result = agent.extractor.get_chapter_analysis_detail(chapter_id)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def update_chapter_analysis(chapter_id: int, summary: str = None, emotional_tone: str = None, tension_level: int = None) -> str:
        """
        更新章节分析
        
        Args:
            chapter_id: 章节编号
            summary: 新的摘要（可选）
            emotional_tone: 新的情感基调（可选）
            tension_level: 新的紧张度（可选，1-10）
            
        Returns:
            更新结果（JSON格式）
        """
        update_data = {}
        if summary is not None:
            update_data["summary"] = summary
        if emotional_tone is not None:
            update_data["emotional_tone"] = emotional_tone
        if tension_level is not None:
            update_data["tension_level"] = tension_level
        
        result = agent.extractor.update_chapter_analysis(chapter_id, update_data)
        
        if result.get("success"):
            agent._log(f"✅ 章节 {chapter_id} 分析已更新")
        else:
            agent._log(f"❌ 更新失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def delete_chapter_analysis(chapter_id: int) -> str:
        """
        删除章节分析
        
        Args:
            chapter_id: 章节编号
            
        Returns:
            删除结果（JSON格式）
        """
        result = agent.extractor.delete_chapter_analysis(chapter_id)
        
        if result.get("success"):
            agent._log(f"🗑️ 章节 {chapter_id} 分析已删除")
        else:
            agent._log(f"❌ 删除失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 产物管理工具：分组分析 CRUD
    # ========================================================================
    
    @tool
    def list_group_analyses() -> str:
        """
        列出所有分组分析的摘要
        
        Returns:
            分组分析摘要列表（JSON格式）
        """
        result = agent.extractor.list_group_analyses()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_group_analysis_detail(group_id: int) -> str:
        """
        获取单个分组的详细分析
        
        Args:
            group_id: 分组编号
            
        Returns:
            分组分析详情（JSON格式）
        """
        result = agent.extractor.get_group_analysis_detail(group_id)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def update_group_analysis(group_id: int, group_summary: str = None, local_act_guess: str = None) -> str:
        """
        更新分组分析
        
        Args:
            group_id: 分组编号
            group_summary: 新的分组摘要（可选）
            local_act_guess: 新的幕猜测（可选）
            
        Returns:
            更新结果（JSON格式）
        """
        update_data = {}
        if group_summary is not None:
            update_data["group_summary"] = group_summary
        if local_act_guess is not None:
            update_data["local_act_guess"] = local_act_guess
        
        result = agent.extractor.update_group_analysis(group_id, update_data)
        
        if result.get("success"):
            agent._log(f"✅ 分组 {group_id} 分析已更新")
        else:
            agent._log(f"❌ 更新失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def delete_group_analysis(group_id: int) -> str:
        """
        删除分组分析
        
        Args:
            group_id: 分组编号
            
        Returns:
            删除结果（JSON格式）
        """
        result = agent.extractor.delete_group_analysis(group_id)
        
        if result.get("success"):
            agent._log(f"🗑️ 分组 {group_id} 分析已删除")
        else:
            agent._log(f"❌ 删除失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 产物管理工具：叙事结构组件
    # ========================================================================
    
    @tool
    def get_acts() -> str:
        """
        获取幕结构列表
        
        Returns:
            幕结构列表（JSON格式）
        """
        result = agent.extractor.get_acts()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def update_act(act_number: int, summary: str = None, start_chapter: int = None, end_chapter: int = None) -> str:
        """
        更新幕结构
        
        Args:
            act_number: 幕编号
            summary: 新的摘要（可选）
            start_chapter: 新的起始章节（可选）
            end_chapter: 新的结束章节（可选）
            
        Returns:
            更新结果（JSON格式）
        """
        update_data = {}
        if summary is not None:
            update_data["summary"] = summary
        if start_chapter is not None:
            update_data["start_chapter"] = start_chapter
        if end_chapter is not None:
            update_data["end_chapter"] = end_chapter
        
        result = agent.extractor.update_act(act_number, update_data)
        
        if result.get("success"):
            agent._log(f"✅ 幕 {act_number} 已更新")
        else:
            agent._log(f"❌ 更新失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_storylines() -> str:
        """
        获取故事线（主线和支线）
        
        Returns:
            故事线列表（JSON格式）
        """
        result = agent.extractor.get_storylines()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def update_storyline(storyline_name: str, description: str = None, is_main: bool = False) -> str:
        """
        更新故事线
        
        Args:
            storyline_name: 故事线名称
            description: 新的描述（可选）
            is_main: 是否是主线（默认 False）
            
        Returns:
            更新结果（JSON格式）
        """
        update_data = {}
        if description is not None:
            update_data["description"] = description
        
        result = agent.extractor.update_storyline(storyline_name, update_data, is_main)
        
        if result.get("success"):
            agent._log(f"✅ 故事线 '{storyline_name}' 已更新")
        else:
            agent._log(f"❌ 更新失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_plot_points() -> str:
        """
        获取情节节点列表
        
        Returns:
            情节节点列表（JSON格式）
        """
        result = agent.extractor.get_plot_points()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def update_plot_point(index: int, description: str = None, impact: str = None) -> str:
        """
        更新情节节点
        
        Args:
            index: 节点索引
            description: 新的描述（可选）
            impact: 新的影响描述（可选）
            
        Returns:
            更新结果（JSON格式）
        """
        update_data = {}
        if description is not None:
            update_data["description"] = description
        if impact is not None:
            update_data["impact"] = impact
        
        result = agent.extractor.update_plot_point(index, update_data)
        
        if result.get("success"):
            agent._log(f"✅ 情节节点 {index} 已更新")
        else:
            agent._log(f"❌ 更新失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_character_arcs_list() -> str:
        """
        获取人物弧光列表
        
        Returns:
            人物弧光列表（JSON格式）
        """
        result = agent.extractor.get_character_arcs()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def update_character_arc(character_name: str, initial_state: str = None, final_state: str = None) -> str:
        """
        更新人物弧光
        
        Args:
            character_name: 角色名称
            initial_state: 新的初始状态（可选）
            final_state: 新的最终状态（可选）
            
        Returns:
            更新结果（JSON格式）
        """
        update_data = {}
        if initial_state is not None:
            update_data["initial_state"] = initial_state
        if final_state is not None:
            update_data["final_state"] = final_state
        
        result = agent.extractor.update_character_arc(character_name, update_data)
        
        if result.get("success"):
            agent._log(f"✅ 角色 '{character_name}' 弧光已更新")
        else:
            agent._log(f"❌ 更新失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_timeline_events() -> str:
        """
        获取时间线事件列表
        
        Returns:
            时间线事件列表（JSON格式）
        """
        result = agent.extractor.get_timeline()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_conflicts_list() -> str:
        """
        获取冲突列表
        
        Returns:
            冲突列表（JSON格式）
        """
        result = agent.extractor.get_conflicts()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_narrative_summary() -> str:
        """
        获取叙事分析摘要
        
        Returns:
            摘要信息（JSON格式）
        """
        result = agent.extractor.get_summary()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # 返回所有工具
    return [
        # 初始化
        load_chapters,
        load_characters,
        get_analysis_status,
        
        # 第一层：章节分析
        read_chapter_content,
        read_chapter_segment,
        analyze_single_chapter,
        analyze_all_chapters,
        
        # 第二层：分组分析
        analyze_chapter_group,
        analyze_all_groups,
        
        # 第三层：全局合成
        synthesize_act_structure,
        synthesize_storylines,
        synthesize_plot_points,
        analyze_character_arcs,
        build_timeline,
        detect_pov_structure,
        synthesize_narrative,
        
        # 验证
        verify_plot_point,
        
        # 查询（原有）
        get_chapter_analysis,
        get_group_analysis,
        get_narrative_structure,
        list_all_chapters_analysis,
        
        # 保存
        save_results,
        
        # 完整流程
        run_full_analysis,
        
        # 产物管理：加载
        load_existing_data,
        
        # 产物管理：章节分析 CRUD
        list_chapter_analyses,
        get_chapter_analysis_detail,
        update_chapter_analysis,
        delete_chapter_analysis,
        
        # 产物管理：分组分析 CRUD
        list_group_analyses,
        get_group_analysis_detail,
        update_group_analysis,
        delete_group_analysis,
        
        # 产物管理：叙事结构组件
        get_acts,
        update_act,
        get_storylines,
        update_storyline,
        get_plot_points,
        update_plot_point,
        get_character_arcs_list,
        update_character_arc,
        get_timeline_events,
        get_conflicts_list,
        get_narrative_summary,
    ]

