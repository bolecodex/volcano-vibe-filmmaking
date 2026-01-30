# -*- coding: utf-8 -*-
"""
[QUEUE] VideoDirectorAgent - 视频生成包工头 (DeepAgent 版本)

基于 DeepAgent 框架，具备 TodoList 规划和 LLM 自主决策能力。
接收 project_id + shot_ids，自主规划任务，并发派发给子Agent，汇总结果。

用法:
    from agents.seedance_video_agent.director import VideoDirectorAgent
    
    agent = VideoDirectorAgent()
    result = agent.chat(project_id="xxx", shot_ids=[1, 2, 3])
"""

import json
import uuid
from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

from langchain_core.tools import tool

# 尝试导入 deepagents
try:
    from deepagents import create_deep_agent
    from deepagents.backends import FilesystemBackend
    DEEPAGENTS_AVAILABLE = True
except ImportError:
    DEEPAGENTS_AVAILABLE = False
    print("[WARN]️ deepagents 未安装，将使用简化版 Director")

from .worker import run_shot_video_worker

# 导入子 Agent 需要的工具
from .tools import (
    seedance_lite_reference_to_video_sync,
    seedance_image_to_video_sync,
    seedance_fast_image_to_video_sync,
)


# ============================================================================
# 子 Agent (video_worker) 系统提示词
# ============================================================================

WORKER_SYSTEM_PROMPT = """# 🎬 分镜视频生成工作者

你是一个专门负责生成单个分镜视频的 AI 助手。

---

## 🎯 你的任务

给定 project_id 和 shot_id，你需要：
1. 查询分镜详情（动作描述、镜头类型等）
2. 获取场景图片作为参考
3. 获取角色图片（如果有）
4. 获取项目风格
5. 智能构建视频提示词
6. 调用视频生成 API
7. 返回视频 URL

---

## 🛠️ 可用工具

| 工具 | 功能 |
|------|------|
| `get_shot_details` | 查询分镜详情 |
| `get_scene_reference_images` | 获取场景参考图 |
| `get_character_reference_images` | 获取角色参考图 |
| `get_project_style_anchor` | 获取项目风格锚点 |
| `generate_video_reference` | 多参考图模式生成视频 |
| `generate_video_image` | 单图模式生成视频 |
| `generate_video_fast` | 快速模式生成视频 |

---

## [QUEUE] 工作流程

1. 先调用 `get_shot_details` 获取分镜信息
2. 调用 `get_scene_reference_images` 获取场景图
3. 调用 `get_character_reference_images` 获取角色图（可选）
4. 调用 `get_project_style_anchor` 获取风格信息
5. 根据素材智能选择最佳参考图
6. 构建视频提示词（融合分镜描述 + 项目风格）
7. 调用合适的视频生成工具
8. 返回结果

---

## [TIP] 提示词构建指南

- 使用分镜的 `video_prompt` 或 `action_description` 作为基础
- 融入项目风格（如 anime、realistic）
- 添加镜头运动描述
- 添加光影和氛围描述

---

*专注执行，高效生成！* 🎬
"""


# ============================================================================
# 子 Agent (video_worker) 工具集
# ============================================================================

@tool
def get_shot_details(project_id: str, shot_id: int) -> str:
    """
    查询分镜详细信息
    
    Args:
        project_id: 项目 UUID
        shot_id: 分镜 ID
    
    Returns:
        分镜详情 JSON，包含动作描述、镜头类型、对话等
    """
    from backend.db_tools.base_tools import (
        get_db_session, set_project_context, Shot, Scene
    )
    
    set_project_context(project_id)
    session = get_db_session()
    
    try:
        shot = session.query(Shot).filter(Shot.id == shot_id).first()
        if not shot:
            return json.dumps({"error": f"分镜 {shot_id} 不存在"}, ensure_ascii=False)
        
        scene = session.query(Scene).filter(Scene.id == shot.scene_id).first()
        
        result = {
            "id": shot.id,
            "shot_number": shot.shot_number,
            "shot_type": shot.shot_type,
            "camera_angle": shot.camera_angle,
            "camera_movement": shot.camera_movement,
            "action_description": shot.action_description or "",
            "dialogue": shot.dialogue or "",
            "dialogue_speaker": shot.dialogue_speaker or "",
            "image_prompt": shot.image_prompt or "",
            "video_prompt": shot.video_prompt or "",
            "duration_seconds": shot.duration_seconds or 5.0,
            "scene_id": shot.scene_id,
            "scene_name": scene.name if scene else "",
            "scene_description": scene.description if scene else "",
            "scene_atmosphere": scene.atmosphere if scene else "",
        }
        return json.dumps(result, ensure_ascii=False, indent=2)
    finally:
        session.close()


@tool
def get_scene_reference_images(project_id: str, scene_id: int) -> str:
    """
    获取场景的参考图片
    
    Args:
        project_id: 项目 UUID
        scene_id: 场景 ID
    
    Returns:
        场景图片列表 JSON
    """
    from backend.db_tools.base_tools import (
        get_db_session, set_project_context, Scene, SceneCameraAngle
    )
    
    set_project_context(project_id)
    session = get_db_session()
    
    images = []
    try:
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        scene_name = scene.name if scene else "未知场景"
        
        angles = session.query(SceneCameraAngle).filter(
            SceneCameraAngle.scene_id == scene_id
        ).all()
        
        for angle in angles:
            if angle.image_url:
                images.append({
                    "url": angle.image_url,
                    "angle_name": angle.angle_name,
                    "shot_type": angle.shot_type,
                    "description": angle.composition_description or angle.angle_name,
                })
        
        return json.dumps({
            "scene_name": scene_name,
            "images": images,
            "count": len(images),
        }, ensure_ascii=False, indent=2)
    finally:
        session.close()


@tool
def get_character_reference_images(project_id: str, shot_id: int) -> str:
    """
    获取分镜关联角色的参考图片
    
    Args:
        project_id: 项目 UUID
        shot_id: 分镜 ID
    
    Returns:
        角色图片列表 JSON
    """
    from backend.db_tools.base_tools import (
        get_db_session, set_project_context, Character, ShotCharacter, Shot, ProjectAsset
    )
    from backend.db_tools.base_tools import get_current_db_id
    
    set_project_context(project_id)
    session = get_db_session()
    
    images = []
    try:
        project_db_id = get_current_db_id()
        if not project_db_id:
            return json.dumps({"images": [], "count": 0})
        
        # 方式1: 从 project_shot_characters 获取
        shot_chars = session.query(ShotCharacter).filter(
            ShotCharacter.shot_id == shot_id
        ).all()
        character_ids = [sc.character_id for sc in shot_chars]
        
        # 方式2: 如果没有关联，从 dialogue_speaker 匹配
        if not character_ids:
            shot = session.query(Shot).filter(Shot.id == shot_id).first()
            if shot and shot.dialogue_speaker:
                speaker = shot.dialogue_speaker.strip()
                chars = session.query(Character).filter(
                    Character.project_id == project_db_id,
                    Character.name.contains(speaker)
                ).all()
                character_ids = [c.id for c in chars]
        
        # 获取角色图片
        for char_id in character_ids:
            char = session.query(Character).filter(Character.id == char_id).first()
            if not char:
                continue
            
            assets = session.query(ProjectAsset).filter(
                ProjectAsset.owner_type == "character",
                ProjectAsset.owner_id == char_id,
                ProjectAsset.asset_type == "image",
                ProjectAsset.is_current == True
            ).order_by(ProjectAsset.created_at.desc()).all()
            
            for asset in assets:
                url = asset.file_url or asset.file_path
                if url:
                    images.append({
                        "url": url,
                        "character_name": char.name,
                        "description": char.appearance or char.name,
                    })
        
        return json.dumps({
            "images": images,
            "count": len(images),
        }, ensure_ascii=False, indent=2)
    finally:
        session.close()


@tool
def get_project_style_anchor(project_id: str) -> str:
    """
    获取项目的风格锚点
    
    Args:
        project_id: 项目 UUID
    
    Returns:
        风格信息 JSON
    """
    from backend.db_tools.base_tools import (
        get_db_session, set_project_context, StyleAnchor
    )
    from backend.db_tools.base_tools import get_current_db_id
    
    set_project_context(project_id)
    session = get_db_session()
    
    try:
        project_db_id = get_current_db_id()
        if not project_db_id:
            return json.dumps({"error": "项目不存在"})
        
        style = session.query(StyleAnchor).filter(
            StyleAnchor.project_id == project_db_id
        ).first()
        
        if not style:
            return json.dumps({"message": "项目没有设置风格锚点"})
        
        return json.dumps({
            "base_style": style.base_style or "",
            "style_prompt": style.style_prompt or "",
            "negative_prompt": style.negative_prompt or "",
            "lighting_style": style.lighting_style or "",
        }, ensure_ascii=False, indent=2)
    finally:
        session.close()


@tool
def generate_video_reference(
    prompt: str,
    reference_image_urls_json: str,
    timeout: int = 300,
) -> str:
    """
    使用多参考图模式生成视频（推荐）
    
    Args:
        prompt: 视频描述提示词
        reference_image_urls_json: 参考图片 URL 列表，JSON 格式如 '["url1", "url2"]'
        timeout: 超时时间（秒）
    
    Returns:
        生成结果 JSON
    """
    try:
        reference_image_urls = json.loads(reference_image_urls_json)
    except json.JSONDecodeError:
        return json.dumps({"success": False, "error": "参考图URL列表JSON解析失败"})
    
    return seedance_lite_reference_to_video_sync.invoke({
        "prompt": prompt,
        "reference_image_urls": reference_image_urls,
        "timeout": timeout,
    })


@tool
def generate_video_image(
    prompt: str,
    image_url: str,
    timeout: int = 300,
) -> str:
    """
    使用单图模式生成视频
    
    Args:
        prompt: 视频描述提示词
        image_url: 起始图片 URL
        timeout: 超时时间（秒）
    
    Returns:
        生成结果 JSON
    """
    return seedance_image_to_video_sync.invoke({
        "prompt": prompt,
        "image_url": image_url,
        "timeout": timeout,
    })


@tool
def generate_video_fast(
    prompt: str,
    image_url: str,
    timeout: int = 300,
) -> str:
    """
    使用快速模式生成视频（适合测试）
    
    Args:
        prompt: 视频描述提示词
        image_url: 起始图片 URL
        timeout: 超时时间（秒）
    
    Returns:
        生成结果 JSON
    """
    return seedance_fast_image_to_video_sync.invoke({
        "prompt": prompt,
        "image_url": image_url,
        "timeout": timeout,
    })


# 子 Agent 工具集
WORKER_TOOLS = [
    get_shot_details,
    get_scene_reference_images,
    get_character_reference_images,
    get_project_style_anchor,
    generate_video_reference,
    generate_video_image,
    generate_video_fast,
]



DIRECTOR_SYSTEM_PROMPT = """# [QUEUE] 视频生成包工头

你是一位视频制作总监，负责协调和管理分镜视频的批量生成任务。

---

## 🎯 你的职责

1. **接收任务**：用户会给你 project_id 和 shot_ids（分镜ID列表）
2. **规划任务**：使用 `write_todos` 制定分步计划
3. **派发子Agent**：使用 `task` 工具，为每个分镜派发一个 `video_worker` 子Agent
4. **汇总结果**：整理生成结果，向用户汇报

---

## 🛠️ 核心工具

### `task` - 派发子Agent（最重要！）

使用 `task` 工具调用子 Agent 来处理每个分镜：

```python
task(
    subagent_type="video_worker",
    description="为分镜 #1 生成视频。项目ID: xxx"
)
```

子Agent `video_worker` 会自动：
- 查询分镜详情
- 获取场景图和角色图
- 获取项目风格
- 智能构建提示词
- 生成视频并返回URL

### 其他工具

| 工具 | 功能 |
|------|------|
| `list_shots_brief` | 获取分镜简要列表（可选，用于预览） |

---

## [QUEUE] 标准工作流程

```
用户输入: project_id="xxx", shot_ids=[1, 2, 3]

步骤 1: 使用 write_todos 规划任务

步骤 2: 为每个分镜调用 task 工具
   task(subagent_type="video_worker", 
        description="生成分镜 #1 视频。项目ID: xxx")
   task(subagent_type="video_worker",
        description="生成分镜 #2 视频。项目ID: xxx")
   ...

步骤 3: 汇总结果
   - 统计成功/失败数量
   - 提供视频URL列表
```

---

## [TIP] 注意事项

- 每个分镜单独调用一次 `task`
- 子Agent会自主决策如何生成视频
- 如果某个分镜失败，继续处理其他分镜
- 最后汇总时明确告知哪些失败了

---

## 💬 回复风格

- 使用中文回复用户
- 清晰展示执行进度
- 使用表格或列表展示结果
- 使用 emoji 增加可读性 [QUEUE][OK]❌

---

*高效协调，精准执行，让每个分镜都完美呈现！* 🎬
"""


# ============================================================================
# 数据库查询工具（包工头专用，只获取摘要信息）
# ============================================================================

def _list_shots_brief_impl(project_id: str, shot_ids: List[int]) -> List[Dict]:
    """获取分镜简要列表（内部实现）"""
    from backend.db_tools.base_tools import (
        get_db_session, set_project_context, Shot, Scene
    )
    
    set_project_context(project_id)
    session = get_db_session()
    
    results = []
    try:
        shots = session.query(Shot).filter(Shot.id.in_(shot_ids)).order_by(Shot.shot_number).all()
        
        for shot in shots:
            scene = session.query(Scene).filter(Scene.id == shot.scene_id).first()
            results.append({
                "id": shot.id,
                "shot_number": shot.shot_number,
                "scene_name": scene.name if scene else "未知场景",
                "action_brief": (shot.action_description or "")[:50] + "..." if shot.action_description and len(shot.action_description) > 50 else (shot.action_description or ""),
            })
        
        return results
    finally:
        session.close()


@tool
def list_shots_brief(project_id: str, shot_ids_json: str) -> str:
    """
    获取分镜简要列表
    
    用于包工头规划任务，只返回摘要信息不返回完整内容。
    保持上下文干净，不会获取图片URL等大量数据。
    
    Args:
        project_id: 项目 UUID
        shot_ids_json: 分镜ID列表，JSON格式如 "[1, 2, 3]"
    
    Returns:
        分镜摘要列表 JSON
    """
    try:
        shot_ids = json.loads(shot_ids_json)
        results = _list_shots_brief_impl(project_id, shot_ids)
        return json.dumps(results, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


@tool
def batch_dispatch_shot_videos(
    project_id: str,
    shot_ids_json: str,
    video_model: str = "reference",
    max_workers: int = 3,
) -> str:
    """
    批量并发派发分镜视频生成任务
    
    会并行启动多个子Agent，每个子Agent独立执行一个分镜的视频生成。
    子Agent会自动：
    1. 查询数据库获取分镜详情
    2. 获取场景图片和角色图片
    3. 获取项目级风格
    4. 智能匹配最佳参考图
    5. 生成视频并返回URL
    
    Args:
        project_id: 项目 UUID
        shot_ids_json: 分镜ID列表，JSON格式如 "[1, 2, 3]"
        video_model: 视频模型
            - "reference": 多参考图模式（推荐）
            - "image": 单图高质量模式
            - "fast": 快速预览模式
        max_workers: 最大并发数（默认3，避免API限流）
    
    Returns:
        所有分镜的生成结果 JSON 列表
    """
    try:
        shot_ids = json.loads(shot_ids_json)
    except json.JSONDecodeError as e:
        return json.dumps({"error": f"JSON解析错误: {e}"}, ensure_ascii=False)
    
    print(f"\n🎬 开始批量生成 {len(shot_ids)} 个分镜的视频 (并发数: {max_workers})")
    print("=" * 60)
    
    results = []
    
    # 使用线程池并发执行
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_shot = {
            executor.submit(
                run_shot_video_worker,
                project_id=project_id,
                shot_id=shot_id,
                video_model=video_model,
            ): shot_id
            for shot_id in shot_ids
        }
        
        for future in as_completed(future_to_shot):
            shot_id = future_to_shot[future]
            try:
                result = future.result()
                results.append(result)
                
                status_emoji = "[OK]" if result.get("status") == "success" else "❌"
                print(f"\n{status_emoji} 分镜 #{shot_id} 完成: {result.get('status')}")
                
            except Exception as e:
                results.append({
                    "shot_id": shot_id,
                    "status": "failed",
                    "video_url": None,
                    "error": str(e),
                })
                print(f"\n❌ 分镜 #{shot_id} 异常: {e}")
    
    # 统计结果
    success_count = sum(1 for r in results if r.get("status") == "success")
    print(f"\n{'=' * 60}")
    print(f"[CHART] 完成: {success_count}/{len(shot_ids)} 个视频生成成功")
    
    # 按 shot_id 排序
    results.sort(key=lambda x: x.get("shot_id", 0))
    
    return json.dumps({
        "success": success_count == len(shot_ids),
        "total": len(shot_ids),
        "completed": success_count,
        "failed": len(shot_ids) - success_count,
        "results": results,
    }, ensure_ascii=False, indent=2)


@tool
def dispatch_single_shot_video(
    project_id: str,
    shot_id: int,
    video_model: str = "reference",
) -> str:
    """
    派发单个分镜的视频生成任务
    
    Args:
        project_id: 项目 UUID
        shot_id: 分镜 ID
        video_model: 视频模型 - "reference" / "image" / "fast"
    
    Returns:
        生成结果 JSON
    """
    result = run_shot_video_worker(
        project_id=project_id,
        shot_id=shot_id,
        video_model=video_model,
    )
    return json.dumps(result, ensure_ascii=False)


# ============================================================================
# 包工头工具集
# ============================================================================

DIRECTOR_TOOLS = [
    list_shots_brief,
    batch_dispatch_shot_videos,
    dispatch_single_shot_video,
]


# ============================================================================
# VideoDirectorAgent 类 (DeepAgent 版本)
# ============================================================================

class VideoDirectorAgent:
    """
    视频生成包工头 Agent (DeepAgent 版本)
    
    基于 DeepAgent 框架，具备：
    - TodoList 任务规划能力
    - LLM 自主决策能力
    - 并发派发子 Agent
    
    用法:
        agent = VideoDirectorAgent()
        result = agent.chat(project_id="xxx", shot_ids=[1, 2, 3])
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        max_workers: int = 3,
        video_model: str = "reference",
        verbose: bool = True,
        virtual_mode: bool = True,
    ):
        """
        初始化包工头 Agent
        
        Args:
            model: LLM 模型名称（可选，使用默认配置）
            max_workers: 并发执行的最大子Agent数
            video_model: 默认视频生成模型
            verbose: 是否打印日志
            virtual_mode: 是否使用虚拟文件系统
        """
        self.max_workers = max_workers
        self.video_model = video_model
        self.verbose = verbose
        
        if not DEEPAGENTS_AVAILABLE:
            raise ImportError(
                "deepagents 未安装。请运行: pip install deepagents"
            )
        
        # 创建 LLM
        from core.config import LLMConfig, get_llm_config
        
        base_config = get_llm_config()
        config = LLMConfig(
            provider=base_config.provider,
            model=model or base_config.model,
            api_key=base_config.api_key,
            base_url=base_config.base_url,
            temperature=base_config.temperature,
            max_tokens=base_config.max_tokens,
            streaming=True,
            extra_params=base_config.extra_params,
        )
        self.llm = config.create_llm()
        
        # 创建 Backend
        self.backend = FilesystemBackend(virtual_mode=virtual_mode)
        
        # 创建 Deep Agent（带子Agent支持）
        self._agent = create_deep_agent(
            model=self.llm,
            tools=DIRECTOR_TOOLS,
            system_prompt=DIRECTOR_SYSTEM_PROMPT,
            backend=self.backend,
            subagents=[
                {
                    "name": "video_worker",
                    "description": "视频生成工作者，负责处理单个分镜的视频生成。会自动查询分镜详情、获取参考图片、构建提示词、生成视频。",
                    "tools": WORKER_TOOLS,
                    "system_prompt": WORKER_SYSTEM_PROMPT,
                }
            ],
        )
        
        self._log("[QUEUE] VideoDirectorAgent (DeepAgent) 已启动")
        self._log("🧠 内置功能: TodoList 任务规划 + LLM 自主决策")
        
        self._thread_id = f"director_{uuid.uuid4().hex[:8]}"
    
    def _log(self, message: str):
        if self.verbose:
            print(message)
    
    @property
    def thread_id(self) -> str:
        return self._thread_id
    
    def new_session(self) -> str:
        """开启新对话"""
        self._thread_id = f"director_{uuid.uuid4().hex[:8]}"
        self._log(f"🗑️ 已开启新对话! ID: {self._thread_id}")
        return self._thread_id
    
    def chat(
        self,
        project_id: str,
        shot_ids: List[int],
        video_model: Optional[str] = None,
    ) -> str:
        """
        执行视频生成任务（对话式接口）
        
        Args:
            project_id: 项目 UUID
            shot_ids: 分镜 ID 列表
            video_model: 视频模型（覆盖默认值）
        
        Returns:
            Agent 回复文本
        """
        model = video_model or self.video_model
        
        # 构建用户消息
        user_message = f"""请为以下分镜生成视频：

项目ID: {project_id}
分镜ID列表: {shot_ids}
视频模型: {model}
并发数: {self.max_workers}

请按照工作流程执行任务。"""
        
        self._log(f"\n[LOG] 用户输入: {user_message[:100]}...")
        self._log("-" * 50)
        
        result = self._agent.invoke({
            "messages": [{"role": "user", "content": user_message}]
        })
        
        if "messages" in result and result["messages"]:
            last_message = result["messages"][-1]
            if hasattr(last_message, "content"):
                return last_message.content
            return str(last_message)
        return str(result)
    
    def run(
        self,
        project_id: str,
        shot_ids: List[int],
        video_model: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        执行视频生成任务（直接返回结构化结果）
        
        这是一个简化接口，直接调用批量生成工具，不经过 LLM。
        适合不需要 LLM 决策的场景。
        
        Args:
            project_id: 项目 UUID
            shot_ids: 分镜 ID 列表
            video_model: 视频模型
        
        Returns:
            结构化结果字典
        """
        model = video_model or self.video_model
        
        result_json = batch_dispatch_shot_videos.invoke({
            "project_id": project_id,
            "shot_ids_json": json.dumps(shot_ids),
            "video_model": model,
            "max_workers": self.max_workers,
        })
        
        return json.loads(result_json)


# ============================================================================
# 便捷函数
# ============================================================================

def create_video_director(
    max_workers: int = 3,
    video_model: str = "reference",
) -> VideoDirectorAgent:
    """创建视频生成包工头"""
    return VideoDirectorAgent(
        max_workers=max_workers,
        video_model=video_model,
    )


# ============================================================================
# 导出
# ============================================================================

__all__ = [
    "VideoDirectorAgent",
    "create_video_director",
    "DIRECTOR_TOOLS",
    "DIRECTOR_SYSTEM_PROMPT",
    "list_shots_brief",
    "batch_dispatch_shot_videos",
    "dispatch_single_shot_video",
]
