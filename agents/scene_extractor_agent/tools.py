# -*- coding: utf-8 -*-
"""
🎬 场景提取工具

定义场景提取相关的工具函数，供 Agent 调用。
所有数据库操作通过 backend/db_tools/ 进行。
"""

import json
import re
from typing import Optional, List

from langchain_core.tools import tool

from backend.db_tools.base_tools import get_current_db_id
from backend.db_tools.scene_tools import (
    create_scene,
    batch_create_scene_camera_angles,
)



# ============================================================================
#                              Stage 1: 场景列表提取工具
# ============================================================================

@tool
def save_extracted_scene(
    scene_number: int,
    name: str,
    scene_type: str,
    location: str,
    time_of_day: str,
    atmosphere: str,
    environment_elements: str,
    spatial_structure: str,
    lighting_description: str,
    description: str,
    prompt: str,
    source_text: str,
    weather: str = "",
    texture_quality: str = "",
    matched_props_json: str = "[]",
    appearing_character_ids_json: str = "[]",
) -> str:
    """
    保存一个提取的场景到数据库
    
    Args:
        scene_number: 场景序号（从1开始）
        name: 场景名称（4-8字）
        scene_type: 场景类型，必须是 "室内" 或 "室外" 或 "室内外"
        location: 具体地点描述
        time_of_day: 时间段，可选值: dawn/morning/noon/afternoon/dusk/night
        atmosphere: 氛围情绪描述
        environment_elements: 环境元素详细描述
        spatial_structure: 空间结构描述
        lighting_description: 光线描述
        description: 场景综合描述（2-3句话）
        prompt: 四段式中文绘图提示词
        source_text: 对应的剧本原文片段
        weather: 天气状况（可选）
        texture_quality: 质感描述（可选）
        matched_props_json: 匹配的道具名称 JSON 数组，如 ["道具1", "道具2"]
        appearing_character_ids_json: 出场角色 ID JSON 数组，如 [1, 2, 3]
        
    Returns:
        创建结果 JSON，包含 scene_id
    """
    db_id = get_current_db_id()
    if not db_id:
        return json.dumps({
            "success": False,
            "error": "未设置项目上下文，请先调用 set_project_context"
        }, ensure_ascii=False)
    
    try:
        # 解析 JSON 数组
        matched_props = json.loads(matched_props_json) if matched_props_json else []
        appearing_character_ids = json.loads(appearing_character_ids_json) if appearing_character_ids_json else []
        
        # 构建 extra_data
        extra_data = {
            "scene_type": scene_type,
            "environment_elements": environment_elements,
            "spatial_structure": spatial_structure,
            "lighting_description": lighting_description,
            "texture_quality": texture_quality,
            "matched_props": matched_props,
            "appearing_character_ids": appearing_character_ids,
        }
        
        # 调用 db_tools 创建场景
        result = create_scene.invoke({
            "name": name,
            "scene_number": scene_number,
            "location": location,
            "time_of_day": time_of_day,
            "weather": weather,
            "atmosphere": atmosphere,
            "description": description,
            "source_text": source_text,
            "prompt": prompt,
            "extra_data_json": json.dumps(extra_data, ensure_ascii=False),
        })
        
        # 解析结果获取 scene_id
        id_match = re.search(r'ID:\s*(\d+)', result)
        if id_match:
            scene_id = int(id_match.group(1))
            return json.dumps({
                "success": True,
                "scene_id": scene_id,
                "scene_number": scene_number,
                "name": name,
                "message": f"场景 '{name}' 已保存，ID: {scene_id}"
            }, ensure_ascii=False)
        
        # 检查是否成功但无法解析 ID
        if "成功" in result:
            return json.dumps({
                "success": True,
                "scene_id": None,
                "scene_number": scene_number,
                "name": name,
                "message": result
            }, ensure_ascii=False)
        
        return json.dumps({
            "success": False,
            "error": result,
        }, ensure_ascii=False)
        
    except json.JSONDecodeError as e:
        return json.dumps({
            "success": False,
            "error": f"JSON 解析错误: {str(e)}"
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)


@tool
def finish_scene_extraction(extracted_scene_ids_json: str, total_scenes: int) -> str:
    """
    完成场景列表提取阶段
    
    在所有场景都通过 save_extracted_scene 保存后调用此工具。
    
    Args:
        extracted_scene_ids_json: 已提取的场景 ID 列表 JSON，如 [1, 2, 3, 4, 5]
        total_scenes: 提取的场景总数
        
    Returns:
        提取完成确认 JSON
    """
    try:
        scene_ids = json.loads(extracted_scene_ids_json)
        return json.dumps({
            "success": True,
            "status": "scene_extraction_complete",
            "message": f"场景列表提取完成，共 {len(scene_ids)} 个场景",
            "scene_ids": scene_ids,
            "total_scenes": total_scenes,
            "next_step": "camera_angles_generation"
        }, ensure_ascii=False)
    except json.JSONDecodeError as e:
        return json.dumps({
            "success": False,
            "error": f"JSON 解析错误: {str(e)}"
        }, ensure_ascii=False)


# ============================================================================
#                              Stage 2: 多角度镜头生成工具
# ============================================================================

@tool
def save_camera_angles_for_scene(scene_id: int, angles_json: str) -> str:
    """
    为场景保存多角度镜头到数据库
    
    Args:
        scene_id: 场景数据库 ID
        angles_json: 镜头角度列表 JSON，格式如下:
            [
                {
                    "angle_index": 0,
                    "angle_name": "正对",
                    "shot_type": "wide",
                    "camera_position": "正对中轴线",
                    "camera_height": "人眼高度",
                    "focal_length": "24–35mm广角",
                    "shooting_distance": "远",
                    "depth_of_field": "中深景深",
                    "focus_point": "主体中心",
                    "camera_angle_sentence": "全景，正对中轴线...",
                    "composition_description": "居中对称构图",
                    "prompt": "四段式中文绘图提示词"
                }
            ]
        
    Returns:
        保存结果 JSON
    """
    try:
        # 调用 db_tools 批量创建镜头角度
        result = batch_create_scene_camera_angles.invoke({
            "scene_id": scene_id,
            "angles_json": angles_json,
        })
        
        # 解析结果
        try:
            result_data = json.loads(result)
            if result_data.get("success"):
                return json.dumps({
                    "success": True,
                    "scene_id": scene_id,
                    "angles_count": result_data.get("count", 0),
                    "angle_ids": result_data.get("ids", []),
                    "message": f"场景 {scene_id} 的 {result_data.get('count', 0)} 个镜头角度已保存"
                }, ensure_ascii=False)
            else:
                return json.dumps({
                    "success": False,
                    "scene_id": scene_id,
                    "error": result_data.get("error", "未知错误")
                }, ensure_ascii=False)
        except json.JSONDecodeError:
            # 如果返回不是 JSON，检查是否包含成功信息
            if "成功" in result:
                return json.dumps({
                    "success": True,
                    "scene_id": scene_id,
                    "message": result
                }, ensure_ascii=False)
            return json.dumps({
                "success": False,
                "scene_id": scene_id,
                "error": result
            }, ensure_ascii=False)
            
    except Exception as e:
        return json.dumps({
            "success": False,
            "scene_id": scene_id,
            "error": str(e)
        }, ensure_ascii=False)


# ============================================================================
#                              工具列表导出
# ============================================================================

# Stage 1 工具
SCENE_LIST_TOOLS = [
    save_extracted_scene,
    finish_scene_extraction,
]

# Stage 2 工具
CAMERA_ANGLE_TOOLS = [
    save_camera_angles_for_scene,
]

# 所有工具
ALL_TOOLS = SCENE_LIST_TOOLS + CAMERA_ANGLE_TOOLS

