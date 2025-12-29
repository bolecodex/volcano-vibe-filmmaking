"""
🔧 CharacterVisualAgent 工具定义

定义 CharacterVisualAgent 使用的所有 LangChain 工具:
- 数据加载工具
- 风格融合工具
- 提示词生成工具
- 图像生成工具
- 结果保存工具
"""

import json
from typing import TYPE_CHECKING

try:
    from langchain_core.tools import tool
except ImportError:
    def tool(func=None, **_kwargs):
        if func is None:
            def decorator(f):
                return f
            return decorator
        return func

if TYPE_CHECKING:
    from .agent import CharacterVisualAgent


def create_agent_tools(agent: "CharacterVisualAgent"):
    """
    创建 Agent 工具集
    
    Args:
        agent: CharacterVisualAgent 实例
        
    Returns:
        工具列表
    """
    
    # ========================================================================
    # Phase 1: 数据加载
    # ========================================================================
    
    @tool
    def load_inputs() -> str:
        """
        加载角色和风格数据
        
        自动从项目目录加载:
        - characters.json (角色信息)
        - style_anchor.json (风格锚点)
        - worldbuilding.json (世界观设定，可选)
        
        Returns:
            加载结果信息（JSON格式）
        """
        try:
            result = agent.load_inputs()
            agent._log(f"📂 已加载数据:")
            agent._log(f"   角色数: {result['character_count']}")
            agent._log(f"   风格锚点: {'已加载' if result['style_anchor_loaded'] else '未找到'}")
            agent._log(f"   世界观设定: {'已加载' if result['worldbuilding_loaded'] else '未找到'}")
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
    
    @tool
    def get_target_characters(types: str = "protagonist,deuteragonist,antagonist,supporting") -> str:
        """
        获取目标角色列表
        
        只返回需要生成视觉的角色类型。
        
        Args:
            types: 角色类型，逗号分隔
                - protagonist: 主角
                - deuteragonist: 第二主角
                - antagonist: 反派
                - supporting: 配角
                
        Returns:
            目标角色列表（JSON格式）
        """
        type_list = [t.strip() for t in types.split(",")]
        characters = agent.get_target_characters(type_list)
        
        agent._log(f"🎯 目标角色: {len(characters)} 个")
        for char in characters[:5]:
            agent._log(f"   - {char.get('name')} ({char.get('type', 'unknown')})")
        if len(characters) > 5:
            agent._log(f"   ... 共 {len(characters)} 个")
        
        return json.dumps({
            "count": len(characters),
            "characters": [
                {
                    "id": c.get("id"),
                    "name": c.get("name"),
                    "type": c.get("type"),
                    "gender": c.get("gender"),
                    "has_visual_profile": bool(c.get("visual_profile")),
                }
                for c in characters
            ]
        }, ensure_ascii=False, indent=2)
    
    # ========================================================================
    # Phase 2: 风格融合
    # ========================================================================
    
    @tool
    def merge_style() -> str:
        """
        融合风格信息
        
        根据 style_anchor 和 worldbuilding 生成统一的风格上下文。
        
        Returns:
            风格上下文（JSON格式）
        """
        try:
            result = agent.merge_style()
            agent._log(f"🎨 风格融合完成:")
            agent._log(f"   时代: {result.get('era', 'N/A')}")
            agent._log(f"   画风: {result.get('art_style', 'N/A')}")
            agent._log(f"   色调: {result.get('color_tone', 'N/A')}")
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
    
    # ========================================================================
    # Phase 3: 提示词生成
    # ========================================================================
    
    @tool
    def generate_prompts_for_character(character_name: str) -> str:
        """
        为单个角色生成视觉提示词
        
        Args:
            character_name: 角色名称
            
        Returns:
            提示词（JSON格式）
        """
        try:
            result = agent.generate_prompts_for_character(character_name)
            
            if "error" in result:
                agent._log(f"❌ 提示词生成失败: {character_name}")
            else:
                agent._log(f"✨ 提示词生成完成: {character_name}")
                agent._log(f"   Portrait: {result.get('portrait_en', '')[:50]}...")
            
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
    
    @tool
    def generate_prompts_batch() -> str:
        """
        为所有目标角色批量生成提示词
        
        Returns:
            生成结果摘要（JSON格式）
        """
        try:
            agent._log("✨ 开始批量生成提示词...")
            result = agent.generate_prompts_batch()
            
            agent._log(f"✅ 提示词生成完成:")
            agent._log(f"   成功: {result.get('success', 0)} 个")
            agent._log(f"   失败: {result.get('failed', 0)} 个")
            
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
    
    # ========================================================================
    # Phase 4: 图像生成
    # ========================================================================
    
    @tool
    def generate_portrait(character_name: str) -> str:
        """
        生成单个角色的头像
        
        使用 Seedream 4.5 文生图生成角色头像。
        
        Args:
            character_name: 角色名称
            
        Returns:
            生成结果（JSON格式）
        """
        try:
            result = agent.generate_portrait(character_name)
            
            if result.get("success"):
                agent._log(f"✅ 头像生成完成: {character_name}")
                if result.get("files"):
                    agent._log(f"   文件: {result['files'][0]}")
            else:
                agent._log(f"❌ 头像生成失败: {character_name}")
                agent._log(f"   错误: {result.get('error', 'Unknown')}")
            
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
    
    @tool
    def generate_full_body(character_name: str) -> str:
        """
        生成单个角色的全身照
        
        使用 Seedream 4.5 图生图，基于头像生成全身照以保持一致性。
        
        Args:
            character_name: 角色名称
            
        Returns:
            生成结果（JSON格式）
        """
        try:
            result = agent.generate_full_body(character_name)
            
            if result.get("success"):
                agent._log(f"✅ 全身照生成完成: {character_name}")
                if result.get("files"):
                    agent._log(f"   文件: {result['files'][0]}")
            else:
                agent._log(f"❌ 全身照生成失败: {character_name}")
                agent._log(f"   错误: {result.get('error', 'Unknown')}")
            
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
    
    @tool
    def generate_images_concurrent(
        max_concurrency: int = 10,
        output_types: str = "portrait,full_body"
    ) -> str:
        """
        并发生成所有角色的图像
        
        对所有目标角色并发生成图像，最大并发数为 10。
        每个角色内部保持串行（头像 → 全身照）。
        
        Args:
            max_concurrency: 最大并发数（默认 10）
            output_types: 输出类型，逗号分隔（默认 portrait,full_body）
            
        Returns:
            生成结果摘要（JSON格式）
        """
        try:
            types_list = [t.strip() for t in output_types.split(",")]
            agent._log(f"🚀 开始并发生成图像 (并发数: {max_concurrency})...")
            
            result = agent.generate_images_concurrent(
                max_concurrency=max_concurrency,
                output_types=types_list
            )
            
            agent._log(f"✅ 图像生成完成:")
            agent._log(f"   成功: {result.get('success', 0)} 个")
            agent._log(f"   失败: {result.get('failed', 0)} 个")
            agent._log(f"   总耗时: {result.get('elapsed_time', 'N/A')}")
            
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
    
    # ========================================================================
    # Phase 5: 结果保存
    # ========================================================================
    
    @tool
    def save_results() -> str:
        """
        保存生成结果
        
        保存:
        - character_visuals.json (结果汇总)
        - README.md (生成说明)
        
        Returns:
            保存结果信息（JSON格式）
        """
        try:
            result = agent.save_results()
            agent._log(f"💾 结果已保存:")
            agent._log(f"   JSON: {result.get('output_file', 'N/A')}")
            agent._log(f"   README: {result.get('readme_file', 'N/A')}")
            agent._log(f"   角色数: {result.get('total_characters', 0)}")
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
    
    # ========================================================================
    # 查询工具
    # ========================================================================
    
    @tool
    def list_results() -> str:
        """
        列出所有生成结果
        
        Returns:
            结果列表（JSON格式）
        """
        results = agent.get_results()
        
        return json.dumps({
            "total": len(results),
            "success": sum(1 for r in results if r.get("status") == "success"),
            "failed": sum(1 for r in results if r.get("status") == "failed"),
            "results": [
                {
                    "character_name": r.get("character_name"),
                    "status": r.get("status"),
                    "has_portrait": "portrait" in r.get("images", {}),
                    "has_full_body": "full_body" in r.get("images", {}),
                }
                for r in results
            ]
        }, ensure_ascii=False, indent=2)
    
    @tool
    def get_character_result(character_name: str) -> str:
        """
        获取单个角色的生成结果
        
        Args:
            character_name: 角色名称
            
        Returns:
            角色生成结果（JSON格式）
        """
        result = agent.get_character_result(character_name)
        
        if result:
            return json.dumps(result, ensure_ascii=False, indent=2)
        else:
            return json.dumps({"error": f"未找到角色: {character_name}"}, ensure_ascii=False)
    
    @tool
    def get_prompts(character_name: str) -> str:
        """
        获取角色的提示词
        
        Args:
            character_name: 角色名称
            
        Returns:
            提示词（JSON格式）
        """
        prompts = agent.get_prompts(character_name)
        
        if prompts:
            return json.dumps(prompts, ensure_ascii=False, indent=2)
        else:
            return json.dumps({"error": f"未找到角色提示词: {character_name}"}, ensure_ascii=False)
    
    # ========================================================================
    # 产物管理工具
    # ========================================================================
    
    @tool
    def load_saved_results() -> str:
        """
        从文件加载已保存的视觉生成结果
        
        Returns:
            加载结果信息（JSON格式）
        """
        try:
            result = agent.load_saved_results()
            if result.get("success"):
                agent._log(f"📂 已加载保存的结果:")
                agent._log(f"   角色数: {result.get('total', 0)}")
                agent._log(f"   生成时间: {result.get('generated_at', 'N/A')}")
            else:
                agent._log(f"⚠️ 加载结果失败: {result.get('error', 'Unknown')}")
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    
    @tool
    def get_all_visuals() -> str:
        """
        获取所有角色的视觉数据
        
        Returns:
            角色视觉数据列表（JSON格式）
        """
        visuals = agent.get_all_visuals()
        return json.dumps({
            "total": len(visuals),
            "visuals": [
                {
                    "character_name": v.get("character_name"),
                    "status": v.get("status"),
                    "has_portrait": bool(v.get("images", {}).get("portrait", {}).get("files")),
                    "has_full_body": bool(v.get("images", {}).get("full_body", {}).get("files")),
                }
                for v in visuals
            ]
        }, ensure_ascii=False, indent=2)
    
    @tool
    def get_visual_detail(character_name: str) -> str:
        """
        获取指定角色的视觉数据详情
        
        Args:
            character_name: 角色名称
            
        Returns:
            角色视觉数据详情（JSON格式）
        """
        visual = agent.get_visual_by_character(character_name)
        if visual:
            return json.dumps(visual, ensure_ascii=False, indent=2)
        else:
            return json.dumps({"error": f"未找到角色视觉数据: {character_name}"}, ensure_ascii=False)
    
    @tool
    def update_character_prompts(character_name: str, prompts_json: str) -> str:
        """
        更新角色的提示词
        
        Args:
            character_name: 角色名称
            prompts_json: 新的提示词 JSON 字符串，包含 portrait_cn, portrait_en, full_body_cn, full_body_en
            
        Returns:
            更新结果（JSON格式）
        """
        try:
            prompts = json.loads(prompts_json)
            result = agent.update_prompts(character_name, prompts)
            
            if result.get("success"):
                agent._log(f"✅ 提示词更新成功: {character_name}")
            else:
                agent._log(f"❌ 提示词更新失败: {result.get('error', 'Unknown')}")
            
            return json.dumps(result, ensure_ascii=False, indent=2)
        except json.JSONDecodeError as e:
            return json.dumps({"success": False, "error": f"JSON 解析错误: {e}"}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    
    @tool
    def delete_character_visual(character_name: str) -> str:
        """
        删除角色的视觉数据（包括图像文件）
        
        Args:
            character_name: 角色名称
            
        Returns:
            删除结果（JSON格式）
        """
        try:
            result = agent.delete_visual(character_name)
            
            if result.get("success"):
                agent._log(f"🗑️ 视觉数据已删除: {character_name}")
                agent._log(f"   删除文件数: {len(result.get('deleted_files', []))}")
            else:
                agent._log(f"❌ 删除失败: {result.get('error', 'Unknown')}")
            
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    
    @tool
    def regenerate_character_visual(
        character_name: str,
        output_types: str = "portrait,full_body"
    ) -> str:
        """
        重新生成单个角色的图像
        
        Args:
            character_name: 角色名称
            output_types: 输出类型，逗号分隔（默认 portrait,full_body）
            
        Returns:
            生成结果（JSON格式）
        """
        try:
            types_list = [t.strip() for t in output_types.split(",")]
            agent._log(f"🔄 重新生成角色图像: {character_name}")
            
            result = agent.regenerate_character(character_name, types_list)
            
            if result.get("success"):
                agent._log(f"✅ 重新生成完成: {character_name}")
            else:
                agent._log(f"❌ 重新生成失败: {result.get('error', 'Unknown')}")
            
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    
    @tool
    def get_image_path(character_name: str, image_type: str = "portrait") -> str:
        """
        获取角色的图像文件路径
        
        Args:
            character_name: 角色名称
            image_type: 图像类型 (portrait / full_body)
            
        Returns:
            图像文件路径（JSON格式）
        """
        path = agent.get_image_file(character_name, image_type)
        if path:
            return json.dumps({
                "success": True,
                "character_name": character_name,
                "image_type": image_type,
                "path": path
            }, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                "success": False,
                "error": f"未找到 {character_name} 的 {image_type} 图像"
            }, ensure_ascii=False)
    
    @tool
    def get_visual_statistics() -> str:
        """
        获取视觉生成统计信息
        
        Returns:
            统计信息（JSON格式）
        """
        stats = agent.get_statistics()
        agent._log(f"📊 视觉生成统计:")
        agent._log(f"   总角色数: {stats.get('total_characters', 0)}")
        agent._log(f"   成功: {stats.get('success_count', 0)}")
        agent._log(f"   失败: {stats.get('failed_count', 0)}")
        agent._log(f"   头像数: {stats.get('portrait_count', 0)}")
        agent._log(f"   全身照数: {stats.get('full_body_count', 0)}")
        return json.dumps(stats, ensure_ascii=False, indent=2)
    
    @tool
    def export_character_visuals(export_dir: str = "") -> str:
        """
        导出所有视觉数据到指定目录
        
        Args:
            export_dir: 导出目录路径（空则使用默认路径）
            
        Returns:
            导出结果（JSON格式）
        """
        try:
            result = agent.export_visuals(export_dir if export_dir else None)
            
            if result.get("success"):
                agent._log(f"📤 导出完成:")
                agent._log(f"   目录: {result.get('export_dir')}")
                agent._log(f"   文件数: {result.get('total_files', 0)}")
            else:
                agent._log(f"❌ 导出失败: {result.get('error', 'Unknown')}")
            
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    
    # ========================================================================
    # 完整流程工具
    # ========================================================================
    
    @tool
    def run_full_process(generate_images: bool = True) -> str:
        """
        执行完整的视觉生成流程
        
        自动执行以下步骤:
        1. 加载数据
        2. 融合风格
        3. 生成提示词
        4. 生成图像（可选）
        5. 保存结果
        
        Args:
            generate_images: 是否生成图像（默认 True）
            
        Returns:
            完整处理结果（JSON格式）
        """
        try:
            agent._log("\n" + "=" * 60)
            agent._log("🎨 开始完整视觉生成流程")
            agent._log("=" * 60)
            
            result = agent.run_full_process(generate_images=generate_images)
            
            agent._log("\n" + "=" * 60)
            agent._log("✅ 完整流程结束")
            agent._log("=" * 60)
            
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
    
    # 返回所有工具
    return [
        # Phase 1: 加载
        load_inputs,
        get_target_characters,
        
        # Phase 2: 风格融合
        merge_style,
        
        # Phase 3: 提示词生成
        generate_prompts_for_character,
        generate_prompts_batch,
        
        # Phase 4: 图像生成
        generate_portrait,
        generate_full_body,
        generate_images_concurrent,
        
        # Phase 5: 保存
        save_results,
        
        # 查询
        list_results,
        get_character_result,
        get_prompts,
        
        # 产物管理
        load_saved_results,
        get_all_visuals,
        get_visual_detail,
        update_character_prompts,
        delete_character_visual,
        regenerate_character_visual,
        get_image_path,
        get_visual_statistics,
        export_character_visuals,
        
        # 完整流程
        run_full_process,
    ]

