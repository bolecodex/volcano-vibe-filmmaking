"""
🔧 世界观构建Agent工具定义

定义 WorldbuildingAgent 使用的所有工具函数:
- 第一层：章节级线索提取工具
- 第二层：分组整合工具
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
    from .agent import WorldbuildingAgent


def create_agent_tools(agent: "WorldbuildingAgent"):
    """
    创建 Agent 工具集
    
    Args:
        agent: WorldbuildingAgent 实例
        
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
        用于辅助世界观分析。
        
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
    def load_narrative() -> str:
        """
        加载叙事结构数据（可选）
        
        从 NarrativeAgent 的输出中加载叙事结构，
        用于时间线对齐和历史事件参考。
        
        Returns:
            加载结果信息
        """
        try:
            result = agent.extractor.load_narrative()
            agent._log(f"📖 叙事数据: {'已加载' if result.get('has_narrative') else '未找到'}")
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return f"错误: {str(e)}"
    
    @tool
    def detect_novel_type() -> str:
        """
        检测小说类型
        
        基于章节标题、人物信息等推断小说类型，
        用于后续设定推断。
        
        Returns:
            检测结果信息
        """
        try:
            result = agent.extractor.detect_novel_type()
            if "error" not in result:
                agent._log(f"📚 检测到小说类型: {result.get('novel_type', '未知')}")
                agent._log(f"   置信度: {result.get('confidence', 0):.0%}")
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
    # 第一层：章节级线索提取工具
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
        if agent.state.chapters_dir is None:
            return json.dumps({"error": "请先调用 load_chapters 加载章节目录"}, ensure_ascii=False)
        return agent.extractor.read_chapter_content(chapter_id)
    
    @tool
    def extract_chapter_clues(chapter_id: int) -> str:
        """
        从单个章节提取世界观线索（第一层分析）
        
        提取地点、时间、力量、社会、物品、势力、规则、视觉等线索。
        
        Args:
            chapter_id: 章节编号
            
        Returns:
            章节线索提取结果（JSON格式）
            
        Token消耗: 
            输入: ~7K tokens (单章原文)
            输出: ~500-800 tokens (线索)
        """
        if agent.state.chapters_dir is None:
            return json.dumps({"error": "请先调用 load_chapters 加载章节目录"}, ensure_ascii=False)
        
        result = agent.extractor.extract_chapter_clues(chapter_id)
        
        if "error" in result:
            agent._log(f"❌ 章节 {chapter_id} 线索提取失败: {result['error']}")
        else:
            loc_count = len(result.get("locations_mentioned", []))
            power_count = len(result.get("power_mentions", []))
            agent._log(f"✅ 章节 {chapter_id} 线索提取完成: {loc_count} 地点, {power_count} 力量信息")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def analyze_all_chapters(max_concurrency: int = 30, max_retries: int = 3) -> str:
        """
        🚀 并发提取所有章节的世界观线索（第一层分析）
        
        使用 ThreadPoolExecutor 并发调用 LLM 提取每个章节的线索，
        比串行快 10-30 倍。
        
        Args:
            max_concurrency: 最大并发数（默认 30）
            max_retries: 失败重试次数（默认 3）
        
        Returns:
            分析结果摘要（JSON格式）
        """
        import time
        
        agent._log(f"🚀 开始第一层分析：并发提取所有章节线索 (并发数: {max_concurrency})")
        agent.state.current_layer = 1
        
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
        
        def extract_with_retry(chapter_id, retries_left):
            """提取线索（带重试）"""
            last_error = None
            for attempt in range(retries_left + 1):
                try:
                    result = agent.extractor.extract_chapter_clues(chapter_id)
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
                executor.submit(extract_with_retry, ch["index"], max_retries): ch["index"]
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
    # 第二层：分组整合工具
    # ========================================================================
    
    @tool
    def consolidate_group(group_id: int) -> str:
        """
        整合一组章节的世界观数据（第二层分析）
        
        将多个章节的线索合并整合，消除重复，标记矛盾。
        
        Args:
            group_id: 组编号（从0开始）
            
        Returns:
            分组整合结果（JSON格式）
            
        Token消耗:
            输入: ~5K-8K tokens (10章线索)
            输出: ~1.5K tokens
        """
        result = agent.extractor.consolidate_group(group_id)
        
        if "error" in result:
            agent._log(f"❌ 分组 {group_id} 整合失败: {result['error']}")
        else:
            loc_count = len(result.get("consolidated_locations", []))
            faction_count = len(result.get("faction_info", []))
            agent._log(f"✅ 分组 {group_id} 整合完成: "
                      f"章节 {result.get('chapter_range', [])}, "
                      f"{loc_count} 地点, {faction_count} 势力")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def analyze_all_groups(max_concurrency: int = 10, max_retries: int = 3) -> str:
        """
        🚀 并发整合所有分组（第二层分析）
        
        对所有章节分组进行并发整合。
        
        Args:
            max_concurrency: 最大并发数（默认 10）
            max_retries: 失败重试次数（默认 3）
        
        Returns:
            分析结果摘要（JSON格式）
        """
        import time
        
        if agent.state.processed_chapters == 0:
            return json.dumps({"error": "请先完成第一层章节线索提取"}, ensure_ascii=False)
        
        agent._log(f"🚀 开始第二层分析：并发整合所有分组 (并发数: {max_concurrency})")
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
        
        def consolidate_with_retry(gid, retries_left):
            """整合分组（带重试）"""
            last_error = None
            for attempt in range(retries_left + 1):
                try:
                    result = agent.extractor.consolidate_group(gid)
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
                executor.submit(consolidate_with_retry, gid, max_retries): gid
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
    def synthesize_era() -> str:
        """
        合成时代设定
        
        基于分组数据确定时代背景、历史事件等。
        
        Returns:
            时代设定（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组整合"}, ensure_ascii=False)
        
        agent._log("🕐 合成时代设定...")
        result = agent.extractor.synthesize_era()
        
        if "error" in result:
            agent._log(f"❌ 时代设定合成失败: {result['error']}")
        else:
            period_name = result.get("period_name", "未知")
            events_count = len(result.get("historical_events", []))
            agent._log(f"✅ 时代: {period_name}, 历史事件: {events_count}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def synthesize_geography() -> str:
        """
        合成地理设定
        
        基于分组数据构建世界地理、重要地点等。
        
        Returns:
            地理设定（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组整合"}, ensure_ascii=False)
        
        agent._log("🌍 合成地理设定...")
        result = agent.extractor.synthesize_geography()
        
        if "error" in result:
            agent._log(f"❌ 地理设定合成失败: {result['error']}")
        else:
            regions = len(result.get("main_regions", []))
            locations = len(result.get("special_locations", []))
            agent._log(f"✅ 区域: {regions}, 特殊地点: {locations}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def synthesize_society() -> str:
        """
        合成社会体系
        
        基于分组数据构建社会结构、阶层、文化等。
        
        Returns:
            社会体系设定（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组整合"}, ensure_ascii=False)
        
        agent._log("🏛️ 合成社会体系...")
        result = agent.extractor.synthesize_society()
        
        if "error" in result:
            agent._log(f"❌ 社会体系合成失败: {result['error']}")
        else:
            classes = len(result.get("social_classes", []))
            customs = len(result.get("cultural_practices", []))
            agent._log(f"✅ 阶层: {classes}, 习俗: {customs}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def synthesize_power_system() -> str:
        """
        合成力量体系
        
        基于分组数据构建力量等级、能力、规则等。
        
        Returns:
            力量体系设定（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组整合"}, ensure_ascii=False)
        
        agent._log("⚡ 合成力量体系...")
        result = agent.extractor.synthesize_power_system()
        
        if "error" in result:
            agent._log(f"❌ 力量体系合成失败: {result['error']}")
        else:
            system_name = result.get("system_name", "未知")
            levels = len(result.get("levels", []))
            agent._log(f"✅ 体系: {system_name}, 等级数: {levels}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def synthesize_factions() -> str:
        """
        合成势力组织
        
        基于分组数据构建势力列表、关系网络等。
        
        Returns:
            势力组织设定（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组整合"}, ensure_ascii=False)
        
        agent._log("🏴 合成势力组织...")
        result = agent.extractor.synthesize_factions()
        
        if "error" in result:
            agent._log(f"❌ 势力组织合成失败: {result['error']}")
        else:
            factions = len(result.get("factions", []))
            agent._log(f"✅ 势力数: {factions}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def synthesize_artifacts_creatures() -> str:
        """
        合成物品和生物种族
        
        基于分组数据整理重要物品、生物种族等。
        
        Returns:
            物品和生物设定（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组整合"}, ensure_ascii=False)
        
        agent._log("🗡️ 合成物品和生物...")
        result = agent.extractor.synthesize_artifacts_creatures()
        
        if "error" in result:
            agent._log(f"❌ 物品生物合成失败: {result['error']}")
        else:
            artifacts = len(result.get("artifacts", []))
            creatures = len(result.get("creatures", []))
            agent._log(f"✅ 物品: {artifacts}, 生物: {creatures}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def synthesize_visual_guidelines() -> str:
        """
        合成视觉指南
        
        生成视觉风格指南，用于后续设计参考。
        
        Returns:
            视觉指南（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组整合"}, ensure_ascii=False)
        
        agent._log("🎨 合成视觉指南...")
        result = agent.extractor.synthesize_visual_guidelines()
        
        if "error" in result:
            agent._log(f"❌ 视觉指南合成失败: {result['error']}")
        else:
            keywords = len(result.get("aesthetic_keywords", []))
            agent._log(f"✅ 美学关键词: {keywords}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def synthesize_worldbuilding() -> str:
        """
        执行完整的第三层全局合成
        
        一次性完成所有合成步骤：
        1. 时代设定
        2. 地理设定
        3. 社会体系
        4. 力量体系
        5. 势力组织
        6. 物品生物
        7. 语言术语
        8. 视觉指南
        
        Returns:
            完整世界观设定（JSON格式）
        """
        if agent.state.processed_groups == 0:
            return json.dumps({"error": "请先完成第二层分组整合"}, ensure_ascii=False)
        
        agent._log("🔮 开始第三层全局合成...")
        agent.state.current_layer = 3
        
        result = agent.extractor.synthesize_worldbuilding()
        
        if "error" in result:
            agent._log(f"❌ 全局合成失败: {result['error']}")
        else:
            agent._log(f"✅ 全局合成完成！")
            wb = result.get("worldbuilding_data", {})
            agent._log(f"   势力: {len(wb.get('factions', []))}")
            agent._log(f"   地点: {len(wb.get('locations', []))}")
            agent._log(f"   物品: {len(wb.get('artifacts', []))}")
            agent._log(f"   力量等级: {len(wb.get('power_system', {}).get('levels', []))}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 查询工具
    # ========================================================================
    
    @tool
    def get_chapter_clues(chapter_id: int) -> str:
        """
        获取指定章节的线索
        
        Args:
            chapter_id: 章节编号
            
        Returns:
            章节线索（JSON格式）
        """
        clues = agent.state.get_chapter_clues(chapter_id)
        if clues:
            return json.dumps(clues.to_dict(), ensure_ascii=False, indent=2)
        return json.dumps({"error": f"未找到章节 {chapter_id} 的线索"}, ensure_ascii=False)
    
    @tool
    def get_group_data(group_id: int) -> str:
        """
        获取指定分组的数据
        
        Args:
            group_id: 分组编号
            
        Returns:
            分组数据（JSON格式）
        """
        data = agent.state.get_group_data(group_id)
        if data:
            return json.dumps(data.to_dict(), ensure_ascii=False, indent=2)
        return json.dumps({"error": f"未找到分组 {group_id} 的数据"}, ensure_ascii=False)
    
    @tool
    def get_worldbuilding_data() -> str:
        """
        获取最终的世界观设定
        
        Returns:
            完整世界观设定（JSON格式）
        """
        if agent.state.worldbuilding_data:
            return json.dumps(
                agent.state.worldbuilding_data.to_dict(),
                ensure_ascii=False,
                indent=2
            )
        return json.dumps({"error": "世界观设定尚未生成"}, ensure_ascii=False)
    
    @tool
    def load_worldbuilding() -> str:
        """
        从文件加载已有的世界观数据
        
        用于在已完成分析后，重新加载数据进行编辑。
        
        Returns:
            加载结果信息（JSON格式）
        """
        result = agent.extractor.load_worldbuilding_from_file()
        if result.get("success"):
            agent._log(f"📂 已加载世界观数据: {result.get('file')}")
        else:
            agent._log(f"❌ 加载失败: {result.get('error')}")
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_worldbuilding_summary() -> str:
        """
        获取世界观摘要
        
        Returns:
            世界观摘要信息（JSON格式）
        """
        result = agent.extractor.get_worldbuilding_summary()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def list_all_clues_summary() -> str:
        """
        列出所有章节的线索摘要
        
        Returns:
            章节线索摘要列表（JSON格式）
        """
        summaries = []
        for clues in agent.state.chapter_clues:
            summaries.append({
                "chapter_id": clues.chapter_id,
                "title": clues.chapter_title,
                "locations_count": len(clues.locations_mentioned),
                "power_count": len(clues.power_mentions),
                "faction_count": len(clues.faction_mentions),
                "artifact_count": len(clues.artifact_mentions),
                "confidence": clues.confidence
            })
        return json.dumps(summaries, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # CRUD 管理工具 - 势力
    # ========================================================================
    
    @tool
    def list_factions() -> str:
        """
        列出所有势力组织
        
        Returns:
            势力列表（JSON格式）
        """
        result = agent.extractor.list_factions()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_faction_detail(name: str) -> str:
        """
        获取指定势力的详细信息
        
        Args:
            name: 势力名称
            
        Returns:
            势力详情（JSON格式）
        """
        result = agent.extractor.get_faction(name)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def create_faction(
        name: str,
        faction_type: str = "organization",
        description: str = "",
        power_level: str = "",
        territory: str = "",
        leader: str = "",
        key_members: str = "",
        allies: str = "",
        enemies: str = ""
    ) -> str:
        """
        创建新势力
        
        Args:
            name: 势力名称（必需）
            faction_type: 势力类型 (sect/clan/guild/gang/family/government/organization)
            description: 描述
            power_level: 势力等级
            territory: 领地
            leader: 领导者
            key_members: 核心成员（逗号分隔）
            allies: 盟友（逗号分隔）
            enemies: 敌人（逗号分隔）
            
        Returns:
            创建结果（JSON格式）
        """
        key_members_list = [m.strip() for m in key_members.split(",") if m.strip()] if key_members else []
        allies_list = [a.strip() for a in allies.split(",") if a.strip()] if allies else []
        enemies_list = [e.strip() for e in enemies.split(",") if e.strip()] if enemies else []
        
        result = agent.extractor.create_faction(
            name=name,
            faction_type=faction_type,
            description=description,
            power_level=power_level,
            territory=territory,
            leader=leader,
            key_members=key_members_list,
            allies=allies_list,
            enemies=enemies_list
        )
        
        if result.get("success"):
            agent._log(f"✅ 创建势力: {name}")
        else:
            agent._log(f"❌ 创建势力失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def update_faction(
        name: str,
        description: str = "",
        power_level: str = "",
        territory: str = "",
        leader: str = ""
    ) -> str:
        """
        更新势力信息
        
        Args:
            name: 势力名称（用于定位）
            description: 新的描述
            power_level: 新的势力等级
            territory: 新的领地
            leader: 新的领导者
            
        Returns:
            更新结果（JSON格式）
        """
        kwargs = {}
        if description:
            kwargs["description"] = description
        if power_level:
            kwargs["power_level"] = power_level
        if territory:
            kwargs["territory"] = territory
        if leader:
            kwargs["leader"] = leader
        
        result = agent.extractor.update_faction(name, **kwargs)
        
        if result.get("success"):
            agent._log(f"✏️ 更新势力: {name}")
        else:
            agent._log(f"❌ 更新势力失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def delete_faction(name: str) -> str:
        """
        删除势力
        
        Args:
            name: 势力名称
            
        Returns:
            删除结果（JSON格式）
        """
        result = agent.extractor.delete_faction(name)
        
        if result.get("success"):
            agent._log(f"🗑️ 删除势力: {name}")
        else:
            agent._log(f"❌ 删除势力失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # CRUD 管理工具 - 地点
    # ========================================================================
    
    @tool
    def list_locations() -> str:
        """
        列出所有重要地点
        
        Returns:
            地点列表（JSON格式）
        """
        result = agent.extractor.list_locations()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_location_detail(name: str) -> str:
        """
        获取指定地点的详细信息
        
        Args:
            name: 地点名称
            
        Returns:
            地点详情（JSON格式）
        """
        result = agent.extractor.get_location(name)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def create_location(
        name: str,
        location_type: str = "landmark",
        region: str = "",
        description: str = "",
        visual_description: str = "",
        atmosphere: str = "",
        significance: str = ""
    ) -> str:
        """
        创建新地点
        
        Args:
            name: 地点名称（必需）
            location_type: 地点类型 (city/village/sect/mountain/river/forest/landmark/building/dimension)
            region: 所属区域
            description: 描述
            visual_description: 视觉描述
            atmosphere: 氛围
            significance: 重要性说明
            
        Returns:
            创建结果（JSON格式）
        """
        result = agent.extractor.create_location(
            name=name,
            location_type=location_type,
            region=region,
            description=description,
            visual_description=visual_description,
            atmosphere=atmosphere,
            significance=significance
        )
        
        if result.get("success"):
            agent._log(f"✅ 创建地点: {name}")
        else:
            agent._log(f"❌ 创建地点失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def update_location(
        name: str,
        description: str = "",
        visual_description: str = "",
        atmosphere: str = "",
        significance: str = ""
    ) -> str:
        """
        更新地点信息
        
        Args:
            name: 地点名称（用于定位）
            description: 新的描述
            visual_description: 新的视觉描述
            atmosphere: 新的氛围
            significance: 新的重要性说明
            
        Returns:
            更新结果（JSON格式）
        """
        kwargs = {}
        if description:
            kwargs["description"] = description
        if visual_description:
            kwargs["visual_description"] = visual_description
        if atmosphere:
            kwargs["atmosphere"] = atmosphere
        if significance:
            kwargs["significance"] = significance
        
        result = agent.extractor.update_location(name, **kwargs)
        
        if result.get("success"):
            agent._log(f"✏️ 更新地点: {name}")
        else:
            agent._log(f"❌ 更新地点失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def delete_location(name: str) -> str:
        """
        删除地点
        
        Args:
            name: 地点名称
            
        Returns:
            删除结果（JSON格式）
        """
        result = agent.extractor.delete_location(name)
        
        if result.get("success"):
            agent._log(f"🗑️ 删除地点: {name}")
        else:
            agent._log(f"❌ 删除地点失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # CRUD 管理工具 - 物品
    # ========================================================================
    
    @tool
    def list_artifacts() -> str:
        """
        列出所有重要物品
        
        Returns:
            物品列表（JSON格式）
        """
        result = agent.extractor.list_artifacts()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_artifact_detail(name: str) -> str:
        """
        获取指定物品的详细信息
        
        Args:
            name: 物品名称
            
        Returns:
            物品详情（JSON格式）
        """
        result = agent.extractor.get_artifact(name)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def create_artifact(
        name: str,
        artifact_type: str = "treasure",
        rarity: str = "",
        description: str = "",
        visual_description: str = "",
        abilities: str = "",
        owner: str = "",
        significance: str = ""
    ) -> str:
        """
        创建新物品
        
        Args:
            name: 物品名称（必需）
            artifact_type: 物品类型 (weapon/armor/treasure/tool/elixir/material/book/currency)
            rarity: 稀有度
            description: 描述
            visual_description: 视觉描述
            abilities: 能力（逗号分隔）
            owner: 拥有者
            significance: 重要性说明
            
        Returns:
            创建结果（JSON格式）
        """
        abilities_list = [a.strip() for a in abilities.split(",") if a.strip()] if abilities else []
        
        result = agent.extractor.create_artifact(
            name=name,
            artifact_type=artifact_type,
            rarity=rarity,
            description=description,
            visual_description=visual_description,
            abilities=abilities_list,
            owner=owner,
            significance=significance
        )
        
        if result.get("success"):
            agent._log(f"✅ 创建物品: {name}")
        else:
            agent._log(f"❌ 创建物品失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def update_artifact(
        name: str,
        description: str = "",
        visual_description: str = "",
        owner: str = "",
        significance: str = ""
    ) -> str:
        """
        更新物品信息
        
        Args:
            name: 物品名称（用于定位）
            description: 新的描述
            visual_description: 新的视觉描述
            owner: 新的拥有者
            significance: 新的重要性说明
            
        Returns:
            更新结果（JSON格式）
        """
        kwargs = {}
        if description:
            kwargs["description"] = description
        if visual_description:
            kwargs["visual_description"] = visual_description
        if owner:
            kwargs["owner"] = owner
        if significance:
            kwargs["significance"] = significance
        
        result = agent.extractor.update_artifact(name, **kwargs)
        
        if result.get("success"):
            agent._log(f"✏️ 更新物品: {name}")
        else:
            agent._log(f"❌ 更新物品失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def delete_artifact(name: str) -> str:
        """
        删除物品
        
        Args:
            name: 物品名称
            
        Returns:
            删除结果（JSON格式）
        """
        result = agent.extractor.delete_artifact(name)
        
        if result.get("success"):
            agent._log(f"🗑️ 删除物品: {name}")
        else:
            agent._log(f"❌ 删除物品失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # CRUD 管理工具 - 生物种族
    # ========================================================================
    
    @tool
    def list_creatures() -> str:
        """
        列出所有生物种族
        
        Returns:
            生物列表（JSON格式）
        """
        result = agent.extractor.list_creatures()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_creature_detail(name: str) -> str:
        """
        获取指定生物种族的详细信息
        
        Args:
            name: 生物名称
            
        Returns:
            生物详情（JSON格式）
        """
        result = agent.extractor.get_creature(name)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def create_creature(
        name: str,
        creature_type: str = "beast",
        description: str = "",
        visual_description: str = "",
        abilities: str = "",
        habitat: str = "",
        relation_to_humans: str = ""
    ) -> str:
        """
        创建新生物种族
        
        Args:
            name: 生物名称（必需）
            creature_type: 生物类型 (beast/monster/spirit/demon/divine/plant/undead)
            description: 描述
            visual_description: 视觉描述
            abilities: 能力（逗号分隔）
            habitat: 栖息地
            relation_to_humans: 与人类的关系
            
        Returns:
            创建结果（JSON格式）
        """
        abilities_list = [a.strip() for a in abilities.split(",") if a.strip()] if abilities else []
        
        result = agent.extractor.create_creature(
            name=name,
            creature_type=creature_type,
            description=description,
            visual_description=visual_description,
            abilities=abilities_list,
            habitat=habitat,
            relation_to_humans=relation_to_humans
        )
        
        if result.get("success"):
            agent._log(f"✅ 创建生物: {name}")
        else:
            agent._log(f"❌ 创建生物失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def update_creature(
        name: str,
        description: str = "",
        visual_description: str = "",
        habitat: str = "",
        relation_to_humans: str = ""
    ) -> str:
        """
        更新生物信息
        
        Args:
            name: 生物名称（用于定位）
            description: 新的描述
            visual_description: 新的视觉描述
            habitat: 新的栖息地
            relation_to_humans: 新的与人类关系
            
        Returns:
            更新结果（JSON格式）
        """
        kwargs = {}
        if description:
            kwargs["description"] = description
        if visual_description:
            kwargs["visual_description"] = visual_description
        if habitat:
            kwargs["habitat"] = habitat
        if relation_to_humans:
            kwargs["relation_to_humans"] = relation_to_humans
        
        result = agent.extractor.update_creature(name, **kwargs)
        
        if result.get("success"):
            agent._log(f"✏️ 更新生物: {name}")
        else:
            agent._log(f"❌ 更新生物失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def delete_creature(name: str) -> str:
        """
        删除生物
        
        Args:
            name: 生物名称
            
        Returns:
            删除结果（JSON格式）
        """
        result = agent.extractor.delete_creature(name)
        
        if result.get("success"):
            agent._log(f"🗑️ 删除生物: {name}")
        else:
            agent._log(f"❌ 删除生物失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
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
        执行完整的世界观分析流程
        
        自动执行以下步骤:
        1. 加载章节
        2. 加载人物数据
        3. 检测小说类型
        4. 第一层：并发提取所有章节线索
        5. 第二层：并发整合所有分组
        6. 第三层：全局合成
        7. 保存结果
        
        Returns:
            完整分析结果（JSON格式）
        """
        agent._log("\n" + "=" * 60)
        agent._log("🌍 开始完整世界观构建分析流程")
        agent._log("=" * 60)
        
        result = agent.extractor.run_full_analysis()
        
        agent._log("\n" + "=" * 60)
        agent._log("✅ 完整分析流程结束")
        agent._log("=" * 60)
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # 返回所有工具
    return [
        # 初始化
        load_chapters,
        load_characters,
        load_narrative,
        load_worldbuilding,
        detect_novel_type,
        get_analysis_status,
        
        # 第一层：章节线索提取
        read_chapter_content,
        extract_chapter_clues,
        analyze_all_chapters,
        
        # 第二层：分组整合
        consolidate_group,
        analyze_all_groups,
        
        # 第三层：全局合成
        synthesize_era,
        synthesize_geography,
        synthesize_society,
        synthesize_power_system,
        synthesize_factions,
        synthesize_artifacts_creatures,
        synthesize_visual_guidelines,
        synthesize_worldbuilding,
        
        # 查询
        get_chapter_clues,
        get_group_data,
        get_worldbuilding_data,
        get_worldbuilding_summary,
        list_all_clues_summary,
        
        # CRUD - 势力
        list_factions,
        get_faction_detail,
        create_faction,
        update_faction,
        delete_faction,
        
        # CRUD - 地点
        list_locations,
        get_location_detail,
        create_location,
        update_location,
        delete_location,
        
        # CRUD - 物品
        list_artifacts,
        get_artifact_detail,
        create_artifact,
        update_artifact,
        delete_artifact,
        
        # CRUD - 生物
        list_creatures,
        get_creature_detail,
        create_creature,
        update_creature,
        delete_creature,
        
        # 保存
        save_results,
        
        # 完整流程
        run_full_analysis,
    ]

