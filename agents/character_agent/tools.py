"""
🔧 Agent 工具定义 (LLM 驱动版)

定义 CharacterAgent 使用的所有工具函数:
- 章节加载
- LLM 角色提取
- 角色合并判断
- 过滤一次性角色
- 描述精炼
- 最终去重
- 分类与保存
"""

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
    from .agent import CharacterAgent


def create_agent_tools(agent: "CharacterAgent"):
    """
    创建 Agent 工具集
    
    Args:
        agent: CharacterAgent 实例
        
    Returns:
        工具列表
    """
    
    # ========================================================================
    # Phase 1: 章节加载
    # ========================================================================
    
    @tool
    def load_chapters() -> str:
        """
        加载章节目录
        
        自动从当前项目加载所有章节文件。
        
        Returns:
            加载结果信息（JSON格式）
        """
        try:
            result = agent.extractor.load_chapters_from_project()
            agent._log(f"📂 已加载章节目录: {result['chapters_dir']}")
            agent._log(f"   共 {result['chapter_count']} 个章节")
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return f"错误: {str(e)}"
    
    @tool
    def get_chapter_count() -> str:
        """
        获取章节总数
        
        Returns:
            章节数量信息
        """
        return json.dumps({
            "chapter_count": agent.extractor.state.chapter_count,
            "processed_chapters": agent.extractor.state.processed_chapters
        }, ensure_ascii=False)
    
    # ========================================================================
    # Phase 2: LLM 角色提取
    # ========================================================================
    
    @tool
    def extract_chapter_characters(chapter_index: int) -> str:
        """
        使用 LLM 从单个章节提取角色
        
        这是核心提取工具，会调用 LLM 分析章节内容，
        识别所有出场角色并提取其信息。
        
        Args:
            chapter_index: 章节索引（从0开始）
            
        Returns:
            提取结果（JSON格式）
        """
        result = agent.extractor.extract_chapter_characters(chapter_index)
        
        if "error" in result:
            agent._log(f"❌ 章节 {chapter_index} 提取失败: {result['error']}")
        else:
            agent._log(f"✅ 章节 {chapter_index}: 发现 {result['characters_found']} 个角色, "
                      f"新增 {result['new_characters']}, 合并 {result['merged_characters']}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def extract_all_chapters(max_concurrency: int = 50, max_retries: int = 3) -> str:
        """
        从所有章节并发提取角色（批量处理，带重试）
        
        使用 ThreadPoolExecutor 并发调用 LLM 提取角色信息，
        并自动合并到全局角色库。比串行快 10-20 倍。
        失败的章节会自动重试。
        
        Args:
            max_concurrency: 最大并发数（默认 50，建议不超过 100）
            max_retries: 失败重试次数（默认 3）
        
        Returns:
            提取结果摘要（JSON格式）
        """
        from concurrent.futures import ThreadPoolExecutor, as_completed
        import time
        
        agent._log(f"🚀 开始并发提取所有章节 (并发数: {max_concurrency}, 重试: {max_retries}次)...")
        
        chapters = agent.extractor.read_all_chapters()
        if not chapters:
            return json.dumps({"error": "没有章节可处理"}, ensure_ascii=False)
        
        results = {
            "total_chapters": len(chapters),
            "processed": 0,
            "failed": 0,
            "retried": 0,
            "total_characters": 0,
            "mode": "concurrent",
            "failed_chapters": []
        }
        
        def extract_single_with_retry(chapter_data, retries_left):
            """提取单个章节（带重试）"""
            index, content = chapter_data
            last_error = None
            
            for attempt in range(retries_left + 1):
                try:
                    result = agent.extractor.extract_chapter_characters(index, content)
                    if "error" not in result:
                        return index, result, attempt > 0  # 返回是否是重试成功
                    last_error = result.get("error", "未知错误")
                    
                    if attempt < retries_left:
                        time.sleep(1)  # 重试前等待1秒
                        
                except Exception as e:
                    last_error = str(e)
                    if attempt < retries_left:
                        time.sleep(1)
            
            return index, {"error": last_error, "chapter_index": index}, False
        
        # 并发执行
        chapters_dict = {idx: content for idx, content in chapters}
        
        with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
            future_to_chapter = {
                executor.submit(extract_single_with_retry, (index, content), max_retries): index
                for index, content in chapters
            }
            
            for future in as_completed(future_to_chapter):
                chapter_index = future_to_chapter[future]
                try:
                    index, result, was_retry = future.result()
                    if "error" not in result:
                        results["processed"] += 1
                        if was_retry:
                            results["retried"] += 1
                            agent._log(f"   ✅ 章节 {index}: {result['characters_found']} 角色 (重试成功)")
                        else:
                            agent._log(f"   ✅ 章节 {index}: {result['characters_found']} 角色")
                    else:
                        results["failed"] += 1
                        results["failed_chapters"].append(index)
                        agent._log(f"   ❌ 章节 {index}: {result.get('error', '未知错误')} (已重试{max_retries}次)")
                except Exception as e:
                    results["failed"] += 1
                    results["failed_chapters"].append(chapter_index)
                    agent._log(f"   ❌ 章节 {chapter_index}: 执行异常 {str(e)}")
        
        results["total_characters"] = len(agent.extractor.state.characters)
        
        agent._log(f"\n✅ 并发提取完成: {results['processed']}/{results['total_chapters']} 章节")
        agent._log(f"   成功: {results['processed']}, 重试成功: {results['retried']}, 失败: {results['failed']}")
        agent._log(f"   共 {results['total_characters']} 个角色")
        
        if results["failed_chapters"]:
            agent._log(f"   失败章节: {results['failed_chapters']}")
        
        return json.dumps(results, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # Phase 3: 过滤一次性角色
    # ========================================================================
    
    @tool
    def filter_one_time_characters(min_appearances: int = 2, min_dialogues: int = 3) -> str:
        """
        过滤一次性角色
        
        移除只出场1次且对白少于3条的角色。
        这些角色通常是路人或不重要的配角。
        
        Args:
            min_appearances: 最小出场章节数（默认2）
            min_dialogues: 最小对白数量（默认3）
            
        Returns:
            过滤结果（JSON格式）
        """
        result = agent.extractor.filter_one_time_characters(min_appearances, min_dialogues)
        
        agent._log(f"🗑️ 过滤一次性角色:")
        agent._log(f"   过滤前: {result['before_count']} 个角色")
        agent._log(f"   过滤后: {result['after_count']} 个角色")
        agent._log(f"   移除: {result['filtered_count']} 个")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # Phase 4: 描述精炼
    # ========================================================================
    
    @tool
    def refine_character(name_or_id: str) -> str:
        """
        使用 LLM 精炼单个角色的描述
        
        整合该角色在各章节的描述片段，
        生成简洁精准的角色档案。
        
        Args:
            name_or_id: 角色名称或ID
            
        Returns:
            精炼结果（JSON格式）
        """
        char = agent.extractor.state.characters.get(name_or_id)
        if not char:
            char = agent.extractor.state.get_character_by_name(name_or_id)
        
        if not char:
            return f"错误: 未找到角色 {name_or_id}"
        
        result = agent.extractor.refine_character(char)
        
        if result["status"] == "refined":
            agent._log(f"✨ 精炼角色 {char.name} 完成")
        else:
            agent._log(f"⚠️ 精炼角色 {char.name}: {result['status']}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def refine_all_characters() -> str:
        """
        精炼所有角色的描述（批量处理）
        
        对所有未精炼的角色调用 LLM 进行描述精炼。
        这是生成精准角色档案的关键步骤。
        
        Returns:
            精炼结果摘要（JSON格式）
        """
        agent._log("✨ 开始精炼所有角色描述...")
        
        result = agent.extractor.refine_all_characters()
        
        agent._log(f"✅ 精炼完成:")
        agent._log(f"   成功: {result['refined']} 个")
        agent._log(f"   跳过: {result['skipped']} 个")
        agent._log(f"   失败: {result['errors']} 个")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # Phase 5: 去重与合并
    # ========================================================================
    
    @tool
    def check_same_character(name_a: str, name_b: str) -> str:
        """
        使用 LLM 判断两个角色是否是同一人
        
        当发现可能是同一人的不同称呼时使用。
        例如: "老李" 和 "李大明"
        
        Args:
            name_a: 第一个角色名
            name_b: 第二个角色名
            
        Returns:
            判断结果（JSON格式）
        """
        char_a = agent.extractor.state.get_character_by_name(name_a)
        char_b = agent.extractor.state.get_character_by_name(name_b)
        
        if not char_a:
            return f"错误: 未找到角色 {name_a}"
        if not char_b:
            return f"错误: 未找到角色 {name_b}"
        
        result = agent.extractor.check_same_character_llm(char_a, char_b)
        
        agent._log(f"🔍 判断 {name_a} vs {name_b}: "
                  f"{'是同一人' if result['same_person'] else '不是同一人'}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def merge_characters(keep_name: str, remove_name: str) -> str:
        """
        合并两个角色
        
        将 remove_name 角色合并到 keep_name 角色，
        remove_name 会成为 keep_name 的别名。
        
        Args:
            keep_name: 保留的主名称
            remove_name: 要合并的角色名（会成为别名）
            
        Returns:
            合并结果
        """
        keep_char = agent.extractor.state.get_character_by_name(keep_name)
        remove_char = agent.extractor.state.get_character_by_name(remove_name)
        
        if not keep_char:
            return f"错误: 未找到角色 {keep_name}"
        if not remove_char:
            return f"错误: 未找到角色 {remove_name}"
        if keep_char.id == remove_char.id:
            return f"错误: 这是同一个角色"
        
        agent.extractor._merge_characters(keep_char, remove_char)
        agent.extractor.state.add_merge_log(remove_name, keep_name, "手动合并")
        
        agent._log(f"🔗 合并角色: {remove_name} -> {keep_name}")
        
        return f"成功将 '{remove_name}' 合并到 '{keep_name}'"
    
    @tool
    def final_dedup_check() -> str:
        """
        最终去重检查
        
        使用 LLM 检查是否有遗漏的重复角色，
        并自动执行合并。
        
        Returns:
            去重结果（JSON格式）
        """
        agent._log("🔍 执行最终去重检查...")
        
        result = agent.extractor.final_dedup_check()
        
        if result.get("duplicates_found", 0) > 0:
            agent._log(f"✅ 发现并合并 {result['duplicates_found']} 对重复角色")
        else:
            agent._log("✅ 未发现重复角色")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # Phase 6: 分类与关系
    # ========================================================================
    
    @tool
    def classify_characters() -> str:
        """
        对角色进行分类
        
        使用 LLM 根据出场次数和剧情重要性，
        将角色分为主角、配角、次要角色等。
        
        Returns:
            分类结果（JSON格式）
        """
        agent._log("🏷️ 开始角色分类...")
        
        result = agent.extractor.classify_characters()
        
        if "error" not in result:
            agent._log(f"✅ 分类完成: {result['classified_count']} 个角色")
        else:
            agent._log(f"❌ 分类失败: {result['error']}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def analyze_relationships() -> str:
        """
        分析角色关系
        
        使用 LLM 分析角色之间的关系，
        如家人、朋友、敌人、师徒等。
        
        Returns:
            关系分析结果（JSON格式）
        """
        agent._log("🔗 开始分析角色关系...")
        
        result = agent.extractor.analyze_relationships()
        
        if "error" not in result:
            agent._log(f"✅ 发现 {result['relationships_found']} 个关系")
        else:
            agent._log(f"❌ 关系分析失败: {result['error']}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 查询工具
    # ========================================================================
    
    @tool
    def list_characters(sort_by: str = "appearance") -> str:
        """
        列出所有角色
        
        Args:
            sort_by: 排序方式 - "appearance"(出场次数), "dialogue"(对白数), "name"(名称)
            
        Returns:
            角色列表（JSON格式）
        """
        chars = list(agent.extractor.state.characters.values())
        
        if sort_by == "appearance":
            chars.sort(key=lambda c: c.appearance_count, reverse=True)
        elif sort_by == "dialogue":
            chars.sort(key=lambda c: c.dialogue_count, reverse=True)
        elif sort_by == "name":
            chars.sort(key=lambda c: c.name)
        
        result = [
            {
                "name": c.name,
                "aliases": c.aliases,
                "type": c.character_type.value,
                "appearances": c.appearance_count,
                "dialogues": c.dialogue_count,
                "is_refined": c.is_refined,
                "gender": c.gender,
                "species": c.species,
            }
            for c in chars
        ]
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_character_detail(name_or_id: str) -> str:
        """
        获取角色详细信息
        
        Args:
            name_or_id: 角色名称或ID
            
        Returns:
            角色详情（JSON格式）
        """
        char = agent.extractor.state.characters.get(name_or_id)
        if not char:
            char = agent.extractor.state.get_character_by_name(name_or_id)
        
        if not char:
            return f"未找到角色: {name_or_id}"
        
        return json.dumps(char.to_dict(), ensure_ascii=False, indent=2)
    
    @tool
    def get_extraction_summary() -> str:
        """
        获取提取摘要
        
        Returns:
            摘要信息（JSON格式）
        """
        summary = agent.extractor.state.get_summary()
        return json.dumps(summary, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # CRUD 管理工具
    # ========================================================================
    
    @tool
    def create_character(
        name: str,
        gender: str = "",
        species: str = "",
        appearance: str = "",
        personality: str = "",
        background: str = "",
        character_type: str = "minor",
        aliases: str = "",
        affiliation: str = "",
        title: str = ""
    ) -> str:
        """
        手动创建新角色
        
        当自动提取遗漏了某个角色时使用此工具手动添加。
        
        Args:
            name: 角色名称（必需）
            gender: 性别（如：男、女、未知）
            species: 种族（如：人类、妖怪、精灵）
            appearance: 外貌描述
            personality: 性格特点（逗号分隔，如：勇敢,正直,热血）
            background: 背景故事
            character_type: 角色类型 (protagonist/deuteragonist/antagonist/supporting/minor)
            aliases: 别名（逗号分隔，如：老李,李大哥）
            affiliation: 所属势力
            title: 头衔/职位
            
        Returns:
            创建结果（JSON格式）
        """
        # 解析逗号分隔的字段
        personality_list = [p.strip() for p in personality.split(",") if p.strip()] if personality else None
        aliases_list = [a.strip() for a in aliases.split(",") if a.strip()] if aliases else None
        
        result = agent.extractor.create_character(
            name=name,
            gender=gender or None,
            species=species or None,
            appearance=appearance or None,
            personality=personality_list,
            background=background or None,
            character_type=character_type,
            aliases=aliases_list,
            affiliation=affiliation or None,
            title=title or None,
        )
        
        if result["success"]:
            agent._log(f"✅ 创建角色: {name} (ID: {result['character_id']})")
        else:
            agent._log(f"❌ 创建角色失败: {result.get('error', '未知错误')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def delete_character(name_or_id: str) -> str:
        """
        删除指定角色
        
        彻底删除一个角色及其所有关系。请谨慎使用。
        
        Args:
            name_or_id: 角色名称或ID
            
        Returns:
            删除结果（JSON格式）
        """
        result = agent.extractor.delete_character(name_or_id)
        
        if result["success"]:
            agent._log(f"🗑️ 删除角色: {result['deleted_character']['name']}")
            if result.get("removed_relationships", 0) > 0:
                agent._log(f"   同时移除 {result['removed_relationships']} 个关系")
        else:
            agent._log(f"❌ 删除角色失败: {result.get('error', '未知错误')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def restore_filtered_character(name: str) -> str:
        """
        恢复被过滤的角色
        
        将之前被自动过滤的一次性角色恢复到角色列表中。
        
        Args:
            name: 被过滤角色的名称
            
        Returns:
            恢复结果（JSON格式）
        """
        result = agent.extractor.restore_filtered_character(name)
        
        if result["success"]:
            agent._log(f"♻️ 恢复角色: {name} (ID: {result['character_id']})")
        else:
            agent._log(f"❌ 恢复角色失败: {result.get('error', '未知错误')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def list_filtered_characters() -> str:
        """
        列出所有被过滤的角色
        
        查看哪些角色被自动过滤了，可用于决定是否恢复。
        
        Returns:
            过滤角色列表（JSON格式）
        """
        result = agent.extractor.list_filtered_characters()
        
        agent._log(f"📋 被过滤角色: 共 {result['total']} 个")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 手动更新工具
    # ========================================================================
    
    @tool
    def update_character(
        name_or_id: str,
        gender: str = "",
        species: str = "",
        appearance: str = "",
        personality: str = "",
        background: str = "",
        character_type: str = ""
    ) -> str:
        """
        手动更新角色信息
        
        Args:
            name_or_id: 角色名称或ID
            gender: 性别
            species: 种族
            appearance: 外貌描述
            personality: 性格特点（逗号分隔）
            background: 背景故事
            character_type: 角色类型 (protagonist/supporting/minor)
            
        Returns:
            更新结果
        """
        char = agent.extractor.state.characters.get(name_or_id)
        if not char:
            char = agent.extractor.state.get_character_by_name(name_or_id)
        
        if not char:
            return f"未找到角色: {name_or_id}"
        
        updated = []
        if gender:
            char.gender = gender
            updated.append("gender")
        if species:
            char.species = species
            updated.append("species")
        if appearance:
            char.appearance = appearance
            updated.append("appearance")
        if personality:
            char.personality = [p.strip() for p in personality.split(",")]
            updated.append("personality")
        if background:
            char.background = background
            updated.append("background")
        if character_type:
            try:
                from .models import CharacterType
                char.character_type = CharacterType(character_type)
                updated.append("character_type")
            except ValueError:
                pass
        
        agent._log(f"✏️ 更新角色 {char.name}: {updated}")
        
        return f"已更新角色 {char.name}: {updated}"
    
    @tool
    def add_character_alias(name_or_id: str, alias: str) -> str:
        """
        为角色添加别名
        
        Args:
            name_or_id: 角色名称或ID
            alias: 要添加的别名
            
        Returns:
            操作结果
        """
        char = agent.extractor.state.characters.get(name_or_id)
        if not char:
            char = agent.extractor.state.get_character_by_name(name_or_id)
        
        if not char:
            return f"未找到角色: {name_or_id}"
        
        char.add_alias(alias)
        agent._log(f"➕ 为 {char.name} 添加别名: {alias}")
        
        return f"已为 '{char.name}' 添加别名: '{alias}'"
    
    # ========================================================================
    # 保存工具
    # ========================================================================
    
    @tool
    def save_results() -> str:
        """
        保存提取结果到文件
        
        Returns:
            保存结果信息（JSON格式）
        """
        result = agent.extractor.save_results()
        agent._log(f"💾 保存结果到: {result['output_file']}")
        agent._log(f"   角色数: {result['character_count']}")
        agent._log(f"   关系数: {result['relationship_count']}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 完整流程工具
    # ========================================================================
    
    @tool
    def run_full_extraction() -> str:
        """
        执行完整的提取流程
        
        自动执行以下步骤:
        1. 逐章节 LLM 提取角色
        2. 过滤一次性角色
        3. 精炼角色描述
        4. 最终去重检查
        5. 角色分类
        
        Returns:
            完整提取结果（JSON格式）
        """
        agent._log("\n" + "=" * 60)
        agent._log("🚀 开始完整角色提取流程")
        agent._log("=" * 60)
        
        result = agent.extractor.extract_all()
        
        agent._log("\n" + "=" * 60)
        agent._log("✅ 完整提取流程结束")
        agent._log("=" * 60)
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # 创建并发提取工具
    from .concurrent_extractor import create_concurrent_extraction_tool
    extract_chapters_concurrent = create_concurrent_extraction_tool(agent)
    
    # 返回所有工具
    return [
        # Phase 1: 加载
        load_chapters,
        get_chapter_count,
        
        # Phase 2: 提取（包含并发版本）
        extract_chapter_characters,
        extract_all_chapters,
        extract_chapters_concurrent,  # 🚀 LangGraph 并发提取（推荐）
        
        # Phase 3: 过滤
        filter_one_time_characters,
        
        # Phase 4: 精炼
        refine_character,
        refine_all_characters,
        
        # Phase 5: 去重合并
        check_same_character,
        merge_characters,
        final_dedup_check,
        
        # Phase 6: 分类关系
        classify_characters,
        analyze_relationships,
        
        # 查询
        list_characters,
        get_character_detail,
        get_extraction_summary,
        
        # CRUD 管理
        create_character,
        delete_character,
        restore_filtered_character,
        list_filtered_characters,
        
        # 手动更新
        update_character,
        add_character_alias,
        
        # 保存
        save_results,
        
        # 完整流程
        run_full_extraction,
    ]
