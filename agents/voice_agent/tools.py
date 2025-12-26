"""
🔧 VoiceAgent 工具定义

定义 VoiceAgent 使用的所有工具函数
"""

import json
from typing import TYPE_CHECKING

try:
    from langchain_core.tools import tool
except Exception:
    def tool(func=None, **_kwargs):
        if func is None:
            return lambda f: f
        return func

if TYPE_CHECKING:
    from .agent import VoiceAgent


def create_agent_tools(agent: "VoiceAgent"):
    """创建 Agent 工具集"""
    
    # ========================================================================
    # 加载工具
    # ========================================================================
    
    @tool
    def load_screenplay(screenplay_path: str = "") -> str:
        """
        加载剧本文件
        
        Args:
            screenplay_path: 剧本文件路径（可选，不提供则自动查找）
            
        Returns:
            加载结果（JSON格式）
        """
        try:
            if screenplay_path:
                result = agent.extractor.load_screenplay(screenplay_path)
            else:
                result = agent.extractor.load_screenplay_from_project()
            agent._log(f"📄 已加载剧本: {result['path']}")
            agent._log(f"   字符数: {result['char_count']}, 行数: {result['line_count']}")
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return f"错误: {str(e)}"
    
    @tool
    def load_character_info() -> str:
        """
        加载角色信息（从 characters.json）
        
        Returns:
            角色信息（JSON格式）
        """
        result = agent.extractor.load_character_info()
        if result.get("path"):
            agent._log(f"👤 已加载角色信息: {result['path']}")
        else:
            agent._log("👤 未找到角色信息文件")
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def load_voice_profiles(profiles_path: str = "") -> str:
        """
        加载角色声线档案
        
        Args:
            profiles_path: 声线档案文件路径（可选）
            
        Returns:
            加载结果（JSON格式）
        """
        result = agent.extractor.load_voice_profiles(profiles_path if profiles_path else None)
        if result.get("path"):
            agent._log(f"🎙️ 已加载声线档案: {result['path']}")
            agent._log(f"   角色数: {result['profiles_count']}")
        else:
            agent._log("🎙️ 未找到声线档案文件")
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def load_style_anchor(style_path: str = "") -> str:
        """
        加载整体风格
        
        Args:
            style_path: 风格文件路径（可选）
            
        Returns:
            加载结果（JSON格式）
        """
        result = agent.extractor.load_style_anchor(style_path if style_path else None)
        if result.get("style"):
            agent._log(f"🎨 已加载整体风格: {result['style'][:50]}...")
        else:
            agent._log("🎨 未找到整体风格文件")
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 场景A：生成配音角色
    # ========================================================================
    
    @tool
    def generate_voice_profile(
        character_name: str,
        gender: str = "",
        age: str = "",
        personality: str = "",
        background: str = "",
        dialogue_samples: str = "",
    ) -> str:
        """
        生成单个角色的声线档案
        
        Args:
            character_name: 角色名
            gender: 性别
            age: 年龄
            personality: 性格特点
            background: 背景描述
            dialogue_samples: 台词示例
            
        Returns:
            生成结果（JSON格式）
        """
        result = agent.extractor.generate_voice_profile(
            character_name=character_name,
            gender=gender,
            age=age,
            personality=personality,
            background=background,
            dialogue_samples=dialogue_samples,
        )
        
        if result.get("status") == "success":
            agent._log(f"✅ 生成 {character_name} 声线档案成功")
        else:
            agent._log(f"❌ 生成 {character_name} 声线档案失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def generate_all_voice_profiles() -> str:
        """
        批量生成所有角色的声线档案
        
        自动从剧本中识别角色并生成声线档案。
        
        Returns:
            生成结果（JSON格式）
        """
        # 先尝试加载角色信息
        char_info = agent.extractor.load_character_info()
        
        result = agent.extractor.generate_all_voice_profiles(
            char_info.get("characters")
        )
        
        if result.get("status") == "success":
            agent._log(f"✅ 批量生成声线档案成功")
            agent._log(f"   生成数量: {result['generated_count']}")
            agent._log(f"   角色: {', '.join(result['characters'])}")
        else:
            agent._log(f"❌ 批量生成声线档案失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)

    # ========================================================================
    # 场景B：生成台词描述词
    # ========================================================================
    
    @tool
    def extract_dialogues() -> str:
        """
        从剧本中提取所有台词
        
        Returns:
            提取结果（JSON格式）
        """
        result = agent.extractor.extract_dialogues()
        
        if result.get("status") == "success":
            agent._log(f"📝 提取台词成功")
            agent._log(f"   台词数量: {result['dialogue_count']}")
            agent._log(f"   涉及角色: {', '.join(result['characters'])}")
        else:
            agent._log(f"❌ 提取台词失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def generate_all_voice_scripts() -> str:
        """
        批量生成所有配音描述词
        
        为每条台词生成完整的配音描述词，包含：
        - 风格
        - 注意事项
        - 角色声线（全量展开）
        - 表演参数
        - 台词
        
        Returns:
            生成结果（JSON格式）
        """
        result = agent.extractor.generate_all_voice_scripts()
        
        if result.get("status") == "success":
            agent._log(f"✅ 批量生成配音描述词成功")
            agent._log(f"   生成数量: {result['generated_count']}")
            agent._log(f"   错误数量: {result['error_count']}")
        else:
            agent._log(f"❌ 批量生成配音描述词失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 保存工具
    # ========================================================================
    
    @tool
    def save_voice_profiles(output_path: str = "") -> str:
        """
        保存角色声线档案到 Markdown 文件
        
        Args:
            output_path: 输出路径（可选，默认为 配音角色.md）
            
        Returns:
            保存结果（JSON格式）
        """
        result = agent.extractor.save_voice_profiles(
            output_path if output_path else None
        )
        
        if result.get("output_file"):
            agent._log(f"💾 保存声线档案到: {result['output_file']}")
            agent._log(f"   角色数: {result['profiles_count']}")
        else:
            agent._log(f"❌ 保存失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def save_voice_scripts(output_path: str = "") -> str:
        """
        保存配音描述词到 Markdown 文件
        
        Args:
            output_path: 输出路径（可选，默认为 配音角色台词描述词.md）
            
        Returns:
            保存结果（JSON格式）
        """
        result = agent.extractor.save_voice_scripts(
            output_path if output_path else None
        )
        
        if result.get("output_file"):
            agent._log(f"💾 保存配音描述词到: {result['output_file']}")
            agent._log(f"   台词数: {result['scripts_count']}")
        else:
            agent._log(f"❌ 保存失败: {result.get('error')}")
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 查询工具
    # ========================================================================
    
    @tool
    def list_voice_profiles() -> str:
        """
        列出所有角色声线档案
        
        Returns:
            声线档案列表（JSON格式）
        """
        profiles = [
            {
                "character_name": p.character_name,
                "gender": p.gender,
                "age": p.age,
                "pitch_range": p.pitch_range,
                "character_aura": p.character_aura,
            }
            for p in agent.extractor.state.voice_profiles.values()
        ]
        return json.dumps(profiles, ensure_ascii=False, indent=2)
    
    @tool
    def get_voice_profile(character_name: str) -> str:
        """
        获取指定角色的声线档案
        
        Args:
            character_name: 角色名
            
        Returns:
            声线档案详情（JSON格式）
        """
        profile = agent.extractor.state.get_voice_profile(character_name)
        if profile:
            return json.dumps(profile.to_dict(), ensure_ascii=False, indent=2)
        return f"未找到角色: {character_name}"
    
    @tool
    def get_summary() -> str:
        """
        获取处理摘要
        
        Returns:
            摘要信息（JSON格式）
        """
        summary = agent.extractor.state.get_summary()
        return json.dumps(summary, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # 更新工具
    # ========================================================================
    
    @tool
    def update_voice_profile(
        character_name: str,
        pitch_range: str = "",
        resonance: str = "",
        timbre: str = "",
        vocal_state: str = "",
        breathiness: str = "",
        articulation: str = "",
        character_aura: str = "",
        speech_style: str = "",
        forbidden: str = "",
    ) -> str:
        """
        更新角色声线档案
        
        Args:
            character_name: 角色名
            pitch_range: 音域
            resonance: 共鸣位置
            timbre: 音色质感
            vocal_state: 声带状态
            breathiness: 气声比例
            articulation: 咬字风格
            character_aura: 角色气质
            speech_style: 口吻类型
            forbidden: 禁忌项（逗号分隔）
            
        Returns:
            更新结果
        """
        profile = agent.extractor.state.get_voice_profile(character_name)
        if not profile:
            return f"未找到角色: {character_name}"
        
        updated = []
        if pitch_range:
            profile.pitch_range = pitch_range
            updated.append("pitch_range")
        if resonance:
            profile.resonance = resonance
            updated.append("resonance")
        if timbre:
            profile.timbre = timbre
            updated.append("timbre")
        if vocal_state:
            profile.vocal_state = vocal_state
            updated.append("vocal_state")
        if breathiness:
            profile.breathiness = breathiness
            updated.append("breathiness")
        if articulation:
            profile.articulation = articulation
            updated.append("articulation")
        if character_aura:
            profile.character_aura = character_aura
            updated.append("character_aura")
        if speech_style:
            profile.speech_style = speech_style
            updated.append("speech_style")
        if forbidden:
            profile.forbidden = [f.strip() for f in forbidden.split(",")]
            updated.append("forbidden")
        
        agent._log(f"✏️ 更新 {character_name} 声线档案: {updated}")
        return f"已更新 {character_name}: {updated}"
    
    # ========================================================================
    # 完整流程工具
    # ========================================================================
    
    @tool
    def run_scene_a(screenplay_path: str = "") -> str:
        """
        执行场景A完整流程：生成配音角色
        
        自动执行：
        1. 加载剧本
        2. 加载角色信息
        3. 生成所有角色声线档案
        4. 保存到 配音角色.md
        
        Args:
            screenplay_path: 剧本路径（可选）
            
        Returns:
            处理结果（JSON格式）
        """
        agent._log("\n" + "=" * 60)
        agent._log("🎙️ 场景A：生成配音角色")
        agent._log("=" * 60)
        
        result = agent.extractor.process_scene_a(
            screenplay_path if screenplay_path else None
        )
        
        agent._log("\n✅ 场景A完成")
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @tool
    def run_scene_b(screenplay_path: str = "", profiles_path: str = "") -> str:
        """
        执行场景B完整流程：生成配音台词描述词
        
        自动执行：
        1. 加载剧本
        2. 加载角色声线档案
        3. 加载整体风格
        4. 提取所有台词
        5. 生成所有配音描述词
        6. 保存到 配音角色台词描述词.md
        
        Args:
            screenplay_path: 剧本路径（可选）
            profiles_path: 声线档案路径（可选）
            
        Returns:
            处理结果（JSON格式）
        """
        agent._log("\n" + "=" * 60)
        agent._log("🎙️ 场景B：生成配音台词描述词")
        agent._log("=" * 60)
        
        result = agent.extractor.process_scene_b(
            screenplay_path if screenplay_path else None,
            profiles_path if profiles_path else None,
        )
        
        agent._log("\n✅ 场景B完成")
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # 返回所有工具
    return [
        # 加载
        load_screenplay,
        load_character_info,
        load_voice_profiles,
        load_style_anchor,
        
        # 场景A
        generate_voice_profile,
        generate_all_voice_profiles,
        
        # 场景B
        extract_dialogues,
        generate_all_voice_scripts,
        
        # 保存
        save_voice_profiles,
        save_voice_scripts,
        
        # 查询
        list_voice_profiles,
        get_voice_profile,
        get_summary,
        
        # 更新
        update_voice_profile,
        
        # 完整流程
        run_scene_a,
        run_scene_b,
    ]
