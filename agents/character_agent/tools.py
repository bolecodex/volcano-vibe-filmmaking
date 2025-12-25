"""
🔧 Agent 工具定义

定义 CharacterAgent 使用的所有工具函数
"""

import json
from typing import TYPE_CHECKING

from langchain.tools import tool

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
    
    @tool
    def load_chapters(chapters_dir: str = "") -> str:
        """
        加载章节目录
        
        如果不提供 chapters_dir 参数，将自动从当前项目加载章节。
        
        Args:
            chapters_dir: 章节目录路径（可选，留空则自动从项目加载）
            
        Returns:
            加载结果信息（JSON格式）
        """
        try:
            if chapters_dir:
                result = agent.extractor.load_chapters_dir(chapters_dir)
            else:
                # 自动从项目加载
                result = agent.extractor.load_chapters_from_project()
            
            agent._log(f"📂 已加载章节目录: {result['chapters_dir']}")
            agent._log(f"   共 {result['chapter_count']} 个章节")
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return f"错误: {str(e)}"
    
    @tool
    def extract_characters_from_chapter(chapter_index: int) -> str:
        """
        从单个章节提取角色信息
        
        Args:
            chapter_index: 章节索引（从0开始）
            
        Returns:
            提取结果（JSON格式）
        """
        content = agent.extractor.read_chapter(chapter_index)
        if not content:
            return f"错误: 无法读取章节 {chapter_index}"
        
        result = agent.extractor.extract_from_chapter(chapter_index, content)
        agent._log(f"✅ 处理章节 {chapter_index}: 发现 {len(result['characters_found'])} 个角色")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def extract_all_characters() -> str:
        """
        从所有章节提取角色信息
        
        这是主要的提取工具，会遍历所有章节进行角色识别。
        
        Returns:
            提取结果摘要（JSON格式）
        """
        result = agent.extractor.extract_all()
        
        if "error" in result:
            return f"错误: {result['error']}"
        
        agent._log(f"✅ 批量提取完成:")
        agent._log(f"   处理章节: {result['processed_chapters']}")
        agent._log(f"   发现角色: {result['total_characters']}")
        agent._log(f"   对白总数: {result['total_dialogues']}")
        
        # 返回简化的结果（避免太长）
        summary = {
            "processed_chapters": result["processed_chapters"],
            "total_characters": result["total_characters"],
            "total_dialogues": result["total_dialogues"],
        }
        return json.dumps(summary, ensure_ascii=False, indent=2)
    
    @tool
    def list_characters(sort_by: str = "appearance") -> str:
        """
        列出所有已识别的角色
        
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
                "id": c.id,
                "name": c.name,
                "aliases": c.aliases,
                "type": c.character_type.value,
                "appearances": c.appearance_count,
                "dialogues": c.dialogue_count,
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
    def update_character(
        name_or_id: str,
        gender: str = "",
        species: str = "",
        affiliation: str = "",
        title: str = "",
        appearance_desc: str = "",
        personality: str = "",
        abilities: str = "",
        character_type: str = "",
        character_arc: str = "",
        background: str = ""
    ) -> str:
        """
        更新角色信息
        
        Args:
            name_or_id: 角色名称或ID
            gender: 性别（如: "男", "女", "公", "母"）
            species: 种族（如: "人类", "狗", "狼妖"）
            affiliation: 所属势力（如: "太虚门", "狼妖族"）
            title: 头衔（如: "掌门", "大长老"）
            appearance_desc: 外貌描述（如: "一条金色的大型犬，毛发光滑"）
            personality: 性格特点（逗号分隔，如: "勇敢,忠诚,机智"）
            abilities: 能力技能（逗号分隔，如: "吞噬,化形,语言"）
            character_type: 角色类型 (protagonist/antagonist/supporting/minor)
            character_arc: 角色发展弧线描述（如: "从普通狗成长为修仙狗王"）
            background: 背景故事（如: "原为太虚门弟子陈宇，被杀后重生为狗"）
            
        Returns:
            更新结果
        """
        char = agent.extractor.state.characters.get(name_or_id)
        if not char:
            char = agent.extractor.state.get_character_by_name(name_or_id)
        
        if not char:
            return f"未找到角色: {name_or_id}"
        
        updates = {}
        if gender:
            updates["gender"] = gender
        if species:
            updates["species"] = species
        if affiliation:
            updates["affiliation"] = affiliation
        if title:
            updates["title"] = title
        if appearance_desc:
            updates["appearance"] = appearance_desc
        if personality:
            updates["personality"] = [p.strip() for p in personality.split(",")]
        if abilities:
            updates["abilities"] = [a.strip() for a in abilities.split(",")]
        if character_type:
            updates["character_type"] = character_type
        if character_arc:
            updates["character_arc"] = character_arc
        if background:
            updates["background"] = background
        
        agent.extractor.update_character_from_llm(char.id, updates)
        agent._log(f"✏️ 更新角色 {char.name}: {list(updates.keys())}")
        
        return f"已更新角色 {char.name}: {list(updates.keys())}"
    
    @tool
    def merge_characters(primary_name: str, alias_name: str) -> str:
        """
        合并两个角色（当同一角色有不同称呼时使用）
        
        例如: "大黄" 和 "陈宇" 是同一角色
        
        Args:
            primary_name: 主要名称（合并后使用的名称）
            alias_name: 别名（会合并到主角色）
            
        Returns:
            合并结果
        """
        success = agent.extractor.merge_character_names(primary_name, alias_name)
        
        if success:
            agent._log(f"🔗 合并角色: {alias_name} -> {primary_name}")
            return f"成功将 '{alias_name}' 合并到 '{primary_name}'"
        else:
            return f"合并失败: 请检查角色名称是否正确"
    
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
    
    @tool
    def analyze_relationships() -> str:
        """
        分析角色之间的关系
        
        基于文本共现和关键词分析角色关系。
        
        Returns:
            关系分析结果（JSON格式）
        """
        agent.extractor.analyze_all_relationships()
        
        relationships = agent.extractor.state.relationships
        agent._log(f"🔍 分析完成，发现 {len(relationships)} 个关系")
        
        result = [rel.to_dict() for rel in relationships]
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def add_relationship(
        from_name: str,
        to_name: str,
        relation_type: str,
        description: str = "",
        is_mutual: bool = False
    ) -> str:
        """
        添加角色关系
        
        Args:
            from_name: 关系发起者名称
            to_name: 关系对象名称
            relation_type: 关系类型，可选值:
                - lover (恋人)
                - spouse (配偶)
                - family (家人)
                - friend (朋友)
                - ally (盟友)
                - master (师父)
                - disciple (徒弟)
                - enemy (仇敌)
                - rival (对手)
            description: 关系描述
            is_mutual: 是否双向关系
            
        Returns:
            添加结果
        """
        agent.extractor.add_relationship_from_llm(
            from_name, to_name, relation_type, description, is_mutual
        )
        agent._log(f"🔗 添加关系: {from_name} --[{relation_type}]--> {to_name}")
        
        return f"已添加关系: {from_name} --[{relation_type}]--> {to_name}"
    
    @tool
    def get_extraction_summary() -> str:
        """
        获取提取摘要信息
        
        Returns:
            摘要信息（JSON格式）
        """
        summary = agent.extractor.state.get_summary()
        return json.dumps(summary, ensure_ascii=False, indent=2)
    
    @tool
    def save_results() -> str:
        """
        保存提取结果到文件
        
        保存到 OutputManager 管理的项目目录中。
            
        Returns:
            保存结果信息（JSON格式）
        """
        result = agent.extractor.save_results()
        agent._log(f"💾 保存结果到: {result['output_file']}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def get_context_for_analysis() -> str:
        """
        获取用于 LLM 深度分析的上下文
        
        返回已识别角色的摘要信息，方便后续进行角色分析。
        
        Returns:
            角色摘要信息
        """
        return agent.extractor.get_analysis_context()
    
    @tool
    def read_chapter_content(chapter_index: int, max_length: int = 2000) -> str:
        """
        读取章节内容（用于分析）
        
        Args:
            chapter_index: 章节索引
            max_length: 最大返回长度
            
        Returns:
            章节内容
        """
        content = agent.extractor.read_chapter(chapter_index)
        if not content:
            return f"无法读取章节 {chapter_index}"
        
        if len(content) > max_length:
            return content[:max_length] + f"\n\n... (共 {len(content)} 字符，已截断)"
        
        return content
    
    @tool
    def set_character_type(name_or_id: str, char_type: str) -> str:
        """
        设置角色类型
        
        Args:
            name_or_id: 角色名称或ID
            char_type: 角色类型，可选:
                - protagonist (主角)
                - deuteragonist (第二主角)
                - antagonist (反派)
                - supporting (配角)
                - minor (次要角色)
                
        Returns:
            操作结果
        """
        from .models import CharacterType
        
        char = agent.extractor.state.characters.get(name_or_id)
        if not char:
            char = agent.extractor.state.get_character_by_name(name_or_id)
        
        if not char:
            return f"未找到角色: {name_or_id}"
        
        try:
            char.character_type = CharacterType(char_type)
            agent._log(f"🏷️ 设置 {char.name} 类型为: {char_type}")
            return f"已设置 '{char.name}' 为 {char_type}"
        except ValueError:
            return f"无效的角色类型: {char_type}"
    
    @tool
    def collect_appearance_snippets(character_name: str) -> str:
        """
        收集角色在所有章节中的外貌描述片段
        
        从所有章节中自动提取包含该角色的外貌/视觉描述片段，
        用于帮助生成完整的外貌描述。
        
        Args:
            character_name: 角色名称
            
        Returns:
            外貌描述片段列表（JSON格式）
            包含每个片段的章节来源和内容
        """
        result = agent.extractor.collect_all_appearance_snippets(character_name)
        
        if result["total_count"] == 0:
            return f"未找到 {character_name} 的外貌描述片段"
        
        agent._log(f"🔍 收集到 {character_name} 的 {result['total_count']} 个外貌描述片段")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def analyze_character_appearance(character_name: str) -> str:
        """
        深度分析角色外貌，从所有章节收集并整合外貌描述
        
        这是一个综合工具，会：
        1. 收集所有章节中该角色的外貌描述片段
        2. 返回可用于生成完整外貌描述的原始素材
        
        Args:
            character_name: 角色名称
            
        Returns:
            角色外貌分析结果，包含所有收集到的片段和建议
        """
        # 收集外貌片段
        snippets_result = agent.extractor.collect_all_appearance_snippets(character_name)
        
        # 获取角色信息
        char = agent.extractor.state.get_character_by_name(character_name)
        
        analysis = {
            "character": character_name,
            "current_appearance": char.appearance if char else None,
            "species": char.species if char else None,
            "collected_snippets": snippets_result["snippets"],
            "snippet_count": snippets_result["total_count"],
            "suggestion": "请基于以上片段，综合生成一段完整的外貌描述，然后调用 update_character 更新 appearance_desc 字段"
        }
        
        agent._log(f"📊 分析 {character_name} 外貌: 收集到 {snippets_result['total_count']} 个描述片段")
        
        return json.dumps(analysis, ensure_ascii=False, indent=2)
    
    # 返回所有工具
    return [
        load_chapters,
        extract_characters_from_chapter,
        extract_all_characters,
        list_characters,
        get_character_detail,
        update_character,
        merge_characters,
        add_character_alias,
        analyze_relationships,
        add_relationship,
        get_extraction_summary,
        save_results,
        get_context_for_analysis,
        read_chapter_content,
        set_character_type,
        collect_appearance_snippets,
        analyze_character_appearance,
    ]
