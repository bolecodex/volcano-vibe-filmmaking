"""
🎨 CharacterVisualAgent 主类

人物视觉设计 Agent 的核心实现:
- 加载角色和风格数据
- 融合风格信息
- 生成 AI 绘图提示词
- 并发生成角色图像
"""

import json
import asyncio
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.state import OutputManager, ArtifactType
from .generator import (
    CharacterVisualGenerator,
    CharacterVisualResult,
    ConcurrencyConfig,
)
from .tools import create_agent_tools
from .prompts import AGENT_SYSTEM_PROMPT

# 获取 logger
logger = logging.getLogger("character_visual_agent")


class CharacterVisualAgent:
    """
    人物视觉设计 Agent
    
    核心功能:
    1. 接收 CharacterAgent 提取的人物信息和 StyleAnchorAgent 的风格锚点
    2. 融合风格信息，生成符合风格的 AI 绘图提示词
    3. 调用 Seedream 4.5 绘图工具生成角色视觉图像
    
    工作流程:
    1. load_inputs: 加载角色、风格锚点、世界观数据
    2. merge_style: 融合风格信息，生成统一风格上下文
    3. generate_prompts: 为每个角色生成提示词
    4. generate_images: 并发生成图像 (头像 → 全身照)
    5. save_results: 保存结果
    
    使用示例:
        agent = CharacterVisualAgent(work_dir="/path/to/project")
        result = agent.process()
    """
    
    def __init__(
        self,
        output_manager: Optional[OutputManager] = None,
        work_dir: Optional[str] = None,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        max_concurrency: int = 10,
        verbose: bool = True,
        progress_callback: Optional[callable] = None
    ):
        """
        初始化人物视觉设计 Agent
        
        Args:
            output_manager: 统一输出管理器（可选，优先使用）
            work_dir: 工作目录路径（可选，默认使用当前工作目录）
            model: 模型名称（可选，优先使用 llm_config）
            llm_config: LLM 配置（可选，默认使用全局配置）
            max_concurrency: 最大并发数（默认 10）
            verbose: 是否输出详细日志
            progress_callback: 进度回调函数
        """
        self.verbose = verbose
        self.progress_callback = progress_callback
        self.max_concurrency = max_concurrency
        
        # 处理输出管理器
        if output_manager:
            self.output_manager = output_manager
        else:
            self.output_manager = OutputManager(work_dir)
        
        # 创建 LLM
        if llm_config:
            if model:
                llm_config.model = model
            self.llm = llm_config.create_llm()
        elif model:
            config = get_llm_config()
            config.model = model
            self.llm = config.create_llm()
        else:
            self.llm = create_llm()
        
        # 创建生成器
        self.generator = CharacterVisualGenerator(
            llm=self.llm,
            output_dir=str(self.output_manager.root_dir / "phase3_visual" / "character_visuals"),
            concurrency_config=ConcurrencyConfig(max_concurrency=max_concurrency),
            verbose=verbose,
            progress_callback=progress_callback,
        )
        
        # 数据缓存
        self.characters_data: List[Dict[str, Any]] = []
        self.style_anchor_data: Dict[str, Any] = {}
        self.worldbuilding_data: Optional[Dict[str, Any]] = None
        self.target_characters: List[Dict[str, Any]] = []
        
        # 消息日志
        self.messages: list = []
        
        # 创建 DeepAgent（可选）
        self.agent = None
        self._create_agent()
    
    def _log(self, message: str, level: int = logging.INFO):
        """输出日志"""
        if self.verbose:
            print(message)
        # 同时写入 logging
        logger.log(level, message)
        self.messages.append(message)
    
    def _debug(self, message: str):
        """输出调试日志"""
        logger.debug(message)
        if self.verbose:
            self.messages.append(f"[DEBUG] {message}")
    
    def _create_agent(self):
        """创建 DeepAgent"""
        try:
            from deepagents import create_deep_agent
            from deepagents.backends import FilesystemBackend
            
            tools = create_agent_tools(self)
            backend = FilesystemBackend(root_dir=str(self.output_manager.root_dir))
            
            self.agent = create_deep_agent(
                model=self.llm,
                tools=tools,
                system_prompt=AGENT_SYSTEM_PROMPT,
                backend=backend
            )
            self._log("   [DEBUG] DeepAgent 创建成功")
        except ImportError:
            self._log("   ⚠️ deepagents 未安装，将使用直接执行模式")
            self.agent = None
    
    # ========================================================================
    # 数据加载
    # ========================================================================
    
    @traceable(name="CharacterVisualAgent.load_inputs")
    def load_inputs(self) -> Dict[str, Any]:
        """
        加载角色和风格数据
        
        从项目目录加载:
        - phase1_analysis/characters.json (标准路径)
        - phase1_analysis/style_anchor.json
        - phase1_analysis/worldbuilding.json (可选)
        
        Returns:
            加载结果
        """
        self._log("=" * 50)
        self._log("📂 [load_inputs] 开始加载输入数据...")
        self._log(f"   📁 工作目录: {self.output_manager.root_dir}")
        
        result = {
            "character_count": 0,
            "style_anchor_loaded": False,
            "worldbuilding_loaded": False,
        }
        
        # 加载角色数据 - 尝试多个可能的路径
        possible_paths = [
            self.output_manager.root_dir / "phase1_analysis" / "characters.json",  # 标准路径
            self.output_manager.root_dir / "phase1_analysis" / "characters" / "characters.json",  # 备用路径
        ]
        
        characters_file = None
        for path in possible_paths:
            if path.exists():
                characters_file = path
                break
        
        if characters_file:
            self._log(f"   📄 加载角色文件: {characters_file}")
            with open(characters_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                # 处理不同格式
                if isinstance(data, dict):
                    # 标准格式: {"main_characters": [...], "supporting_characters": [...], "minor_characters": [...]}
                    if "main_characters" in data or "supporting_characters" in data or "minor_characters" in data:
                        self.characters_data = (
                            data.get("main_characters", []) +
                            data.get("supporting_characters", []) +
                            data.get("minor_characters", [])
                        )
                    # 兼容旧格式: {"characters": [...]}
                    elif "characters" in data:
                        self.characters_data = list(data["characters"].values()) if isinstance(data["characters"], dict) else data["characters"]
                    else:
                        self.characters_data = []
                elif isinstance(data, list):
                    self.characters_data = data
                else:
                    self.characters_data = []
                result["character_count"] = len(self.characters_data)
            self._log(f"   ✅ 角色数据加载成功: {result['character_count']} 个角色")
            # 列出前几个角色名
            char_names = [c.get("name", "未知") for c in self.characters_data[:5]]
            if len(self.characters_data) > 5:
                self._log(f"   👥 角色列表: {', '.join(char_names)} ... (共 {result['character_count']} 个)")
            else:
                self._log(f"   👥 角色列表: {', '.join(char_names)}")
        else:
            self._log(f"⚠️ 角色文件不存在，已尝试路径: {possible_paths}", logging.WARNING)
        
        # 加载风格锚点
        style_file = self.output_manager.root_dir / "phase1_analysis" / "style_anchor.json"
        if style_file.exists():
            with open(style_file, "r", encoding="utf-8") as f:
                self.style_anchor_data = json.load(f)
                result["style_anchor_loaded"] = True
            self._log("   ✅ 风格锚点加载成功")
            if "dimensions" in self.style_anchor_data:
                dims = self.style_anchor_data["dimensions"]
                self._log(f"   🎨 风格维度: {', '.join(list(dims.keys())[:4])}...")
        else:
            self._log(f"⚠️ 风格锚点文件不存在: {style_file}", logging.WARNING)
        
        # 加载世界观设定（可选）
        worldbuilding_file = self.output_manager.root_dir / "phase1_analysis" / "worldbuilding.json"
        if worldbuilding_file.exists():
            with open(worldbuilding_file, "r", encoding="utf-8") as f:
                self.worldbuilding_data = json.load(f)
                result["worldbuilding_loaded"] = True
            self._log("   ✅ 世界观设定加载成功")
        else:
            self._log("   ⚠️ 世界观设定文件不存在 (可选)", logging.DEBUG)
        
        self._log(f"📂 [load_inputs] 加载完成")
        self._log(f"   📊 角色: {result['character_count']}, 风格: {'✓' if result['style_anchor_loaded'] else '✗'}, 世界观: {'✓' if result['worldbuilding_loaded'] else '✗'}")
        return result
    
    def get_target_characters(
        self,
        types: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        获取目标角色列表
        
        Args:
            types: 角色类型列表
            
        Returns:
            目标角色列表
        """
        if types is None:
            # 包含所有角色类型，与角色提取接口保持一致
            types = ["protagonist", "deuteragonist", "antagonist", "supporting", "minor"]
        
        self._log(f"🎯 [get_target_characters] 筛选角色类型: {', '.join(types)}")
        
        self.target_characters = [
            char for char in self.characters_data
            if char.get("type") in types
        ]
        
        self._log(f"   📊 筛选结果: {len(self.target_characters)} 个目标角色")
        
        # 按类型分组显示
        type_counts = {}
        for char in self.target_characters:
            char_type = char.get("type", "未知")
            type_counts[char_type] = type_counts.get(char_type, 0) + 1
        
        type_summary = ", ".join([f"{t}: {c}" for t, c in type_counts.items()])
        self._log(f"   👥 类型分布: {type_summary}")
        
        # 列出角色名
        char_names = [char.get("name", "未知") for char in self.target_characters]
        self._log(f"   📝 角色: {', '.join(char_names)}")
        
        return self.target_characters
    
    # ========================================================================
    # 风格融合
    # ========================================================================
    
    @traceable(name="CharacterVisualAgent.merge_style")
    def merge_style(self) -> Dict[str, Any]:
        """
        融合风格信息
        
        Returns:
            风格上下文
        """
        self._log("=" * 50)
        self._log("🎨 [merge_style] 开始融合风格信息...")
        self._log(f"   📊 输入数据: 风格锚点={'✓' if self.style_anchor_data else '✗'}, 世界观={'✓' if self.worldbuilding_data else '✗'}")
        
        result = self.generator.merge_style(
            style_anchor=self.style_anchor_data,
            worldbuilding=self.worldbuilding_data
        )
        
        self._log("✅ 风格融合完成")
        self._log(f"   🏛️ 时代: {result.get('era', 'N/A')[:50]}...")
        self._log(f"   🎨 画风: {result.get('art_style', 'N/A')[:50]}...")
        self._log(f"   🎭 色调: {result.get('color_tone', 'N/A')[:50]}...")
        
        # 显示风格标签
        tags = result.get('style_tags_en', [])
        if tags:
            self._log(f"   🏷️ 标签: {', '.join(tags[:5])}...")
        
        return result
    
    # ========================================================================
    # 提示词生成
    # ========================================================================
    
    @traceable(name="CharacterVisualAgent.generate_prompts_for_character")
    def generate_prompts_for_character(self, character_name: str) -> Dict[str, Any]:
        """
        为单个角色生成提示词
        
        Args:
            character_name: 角色名称
            
        Returns:
            提示词字典
        """
        self._log(f"✨ [generate_prompts_for_character] 为角色生成提示词: {character_name}")
        
        # 查找角色
        character = None
        for char in self.characters_data:
            if char.get("name") == character_name:
                character = char
                break
        
        if not character:
            self._log(f"   ❌ 未找到角色: {character_name}", logging.WARNING)
            return {"error": f"未找到角色: {character_name}"}
        
        self._log(f"   👤 角色信息: 类型={character.get('type')}, 性别={character.get('gender')}")
        
        result = self.generator.generate_prompts_for_character(character)
        
        if "error" not in result:
            self._log(f"   ✅ 提示词生成成功")
            portrait_preview = result.get('portrait_en', '')[:60]
            self._log(f"   📷 Portrait: {portrait_preview}...")
        else:
            self._log(f"   ❌ 提示词生成失败: {result.get('error')}", logging.ERROR)
        
        return result
    
    @traceable(name="CharacterVisualAgent.generate_prompts_batch")
    def generate_prompts_batch(self, max_concurrency: int = 5) -> Dict[str, Any]:
        """
        批量并发生成提示词
        
        Args:
            max_concurrency: 最大并发数（默认 5）
        
        Returns:
            生成结果摘要
        """
        import time
        import concurrent.futures
        
        self._log("=" * 50)
        self._log("✨ [generate_prompts_batch] 批量并发生成提示词...")
        
        if not self.target_characters:
            self._log("   📋 加载目标角色列表...")
            self.get_target_characters()
        
        total = len(self.target_characters)
        self._log(f"   📋 待处理角色数: {total}")
        self._log(f"   ⚙️ 并发数: {max_concurrency}")
        
        if total == 0:
            self._log("   ⚠️ 没有需要处理的角色")
            return {"success": 0, "failed": 0, "total": 0, "results": []}
        
        # 列出所有待处理角色
        char_names = [c.get("name", "未知") for c in self.target_characters]
        self._log(f"   📝 角色列表: {', '.join(char_names)}")
        
        start_time = time.time()
        
        def generate_single_prompt(char_with_idx):
            """生成单个角色的提示词"""
            idx, char = char_with_idx
            char_name = char.get("name", "未知")
            char_type = char.get("type", "未知")
            char_start = time.time()
            
            try:
                prompts = self.generator.generate_prompts_for_character(char)
                char_elapsed = time.time() - char_start
                
                if "error" not in prompts:
                    # 缓存提示词
                    char["_prompts"] = prompts
                    portrait_preview = prompts.get('portrait_en', '')[:60]
                    self._log(f"   ✅ [{idx}/{total}] {char_name} ({char_type}) - {char_elapsed:.1f}s")
                    self._debug(f"      📷 Portrait: {portrait_preview}...")
                    return {
                        "character_name": char.get("name"),
                        "status": "success",
                        "prompts": prompts,
                    }
                else:
                    self._log(f"   ❌ [{idx}/{total}] {char_name}: {prompts.get('error')}", logging.WARNING)
                    return {
                        "character_name": char.get("name"),
                        "status": "failed",
                        "error": prompts.get("error"),
                    }
            except Exception as e:
                self._log(f"   ❌ [{idx}/{total}] {char_name}: {e}", logging.ERROR)
                return {
                    "character_name": char.get("name"),
                    "status": "failed",
                    "error": str(e),
                }
        
        # 并发执行
        self._log(f"   🚀 启动并发任务...")
        results = []
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_concurrency) as executor:
            # 提交所有任务
            char_with_indices = list(enumerate(self.target_characters, 1))
            future_results = list(executor.map(generate_single_prompt, char_with_indices))
            results = future_results
        
        # 统计结果
        success = sum(1 for r in results if r.get("status") == "success")
        failed = len(results) - success
        
        elapsed = time.time() - start_time
        self._log(f"✨ [generate_prompts_batch] 完成")
        self._log(f"   📊 结果: 成功 {success}/{total}, 失败 {failed}/{total}")
        self._log(f"   ⏱️ 总耗时: {elapsed:.1f}s (并发加速)")
        
        return {
            "success": success,
            "failed": failed,
            "total": len(self.target_characters),
            "results": results,
        }
    
    # ========================================================================
    # 图像生成
    # ========================================================================
    
    @traceable(name="CharacterVisualAgent.generate_portrait")
    def generate_portrait(self, character_name: str) -> Dict[str, Any]:
        """
        生成单个角色的头像
        
        Args:
            character_name: 角色名称
            
        Returns:
            生成结果
        """
        logger.info(f"🖼️ [generate_portrait] 生成头像: {character_name}")
        
        # 查找角色和提示词
        character = None
        for char in self.characters_data:
            if char.get("name") == character_name:
                character = char
                break
        
        if not character:
            logger.warning(f"   ❌ 未找到角色: {character_name}")
            return {"success": False, "error": f"未找到角色: {character_name}"}
        
        # 获取提示词
        prompts = character.get("_prompts")
        if not prompts:
            logger.debug("   提示词未缓存，正在生成...")
            prompts = self.generator.generate_prompts_for_character(character)
            character["_prompts"] = prompts
        
        if "error" in prompts:
            logger.error(f"   ❌ 提示词生成失败: {prompts['error']}")
            return {"success": False, "error": prompts["error"]}
        
        logger.debug(f"   使用提示词: {prompts['portrait_en'][:60]}...")
        
        # 生成头像
        logger.info(f"   📷 调用 Seedream 文生图 API...")
        result = self.generator.generate_portrait(
            character_name=character_name,
            prompt=prompts["portrait_en"],
        )
        
        result_dict = result.to_dict() if hasattr(result, 'to_dict') else result
        if result_dict.get("success"):
            logger.info(f"   ✅ 头像生成成功")
            if result_dict.get("files"):
                logger.info(f"   保存路径: {result_dict['files'][0]}")
        else:
            logger.error(f"   ❌ 头像生成失败: {result_dict.get('error')}")
        
        return result_dict
    
    @traceable(name="CharacterVisualAgent.generate_full_body")
    def generate_full_body(self, character_name: str) -> Dict[str, Any]:
        """
        生成单个角色的全身照
        
        Args:
            character_name: 角色名称
            
        Returns:
            生成结果
        """
        logger.info(f"🖼️ [generate_full_body] 生成全身照: {character_name}")
        
        # 查找角色
        character = None
        for char in self.characters_data:
            if char.get("name") == character_name:
                character = char
                break
        
        if not character:
            logger.warning(f"   ❌ 未找到角色: {character_name}")
            return {"success": False, "error": f"未找到角色: {character_name}"}
        
        # 获取提示词
        prompts = character.get("_prompts")
        if not prompts:
            logger.debug("   提示词未缓存，正在生成...")
            prompts = self.generator.generate_prompts_for_character(character)
            character["_prompts"] = prompts
        
        if "error" in prompts:
            logger.error(f"   ❌ 提示词生成失败: {prompts['error']}")
            return {"success": False, "error": prompts["error"]}
        
        # 检查头像是否已生成
        result = self.generator.results.get(character.get("id", character_name))
        if not result or not result.images.get("portrait"):
            logger.warning("   ❌ 头像未生成，请先生成头像")
            return {"success": False, "error": "请先生成头像"}
        
        portrait_files = result.images["portrait"].files
        if not portrait_files:
            logger.warning("   ❌ 头像文件不存在")
            return {"success": False, "error": "头像文件不存在"}
        
        logger.debug(f"   使用头像作为参考: {portrait_files[0]}")
        logger.debug(f"   使用提示词: {prompts['full_body_en'][:60]}...")
        
        # 生成全身照
        logger.info(f"   📷 调用 Seedream 图生图 API...")
        full_body_result = self.generator.generate_full_body(
            character_name=character_name,
            prompt=prompts["full_body_en"],
            portrait_path=portrait_files[0],
        )
        
        result_dict = full_body_result.to_dict() if hasattr(full_body_result, 'to_dict') else full_body_result
        if result_dict.get("success"):
            logger.info(f"   ✅ 全身照生成成功")
            if result_dict.get("files"):
                logger.info(f"   保存路径: {result_dict['files'][0]}")
        else:
            logger.error(f"   ❌ 全身照生成失败: {result_dict.get('error')}")
        
        return result_dict
    
    @traceable(name="CharacterVisualAgent.generate_images_concurrent")
    def generate_images_concurrent(
        self,
        max_concurrency: int = 10,
        output_types: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        并发生成所有角色的图像
        
        Args:
            max_concurrency: 最大并发数
            output_types: 输出类型列表
            
        Returns:
            生成结果摘要
        """
        import time
        
        self._log("=" * 50)
        self._log(f"🚀 [generate_images_concurrent] 开始并发生成图像")
        self._log(f"   ⚙️ 并发数: {max_concurrency}")
        
        if not self.target_characters:
            self._log("   📋 加载目标角色列表...")
            self.get_target_characters()
        
        if output_types is None:
            output_types = ["portrait", "full_body"]
        
        total = len(self.target_characters)
        self._log(f"   📋 输出类型: {', '.join(output_types)}")
        self._log(f"   👥 角色数量: {total}")
        
        if total == 0:
            self._log("   ⚠️ 没有需要处理的角色")
            return {"success": 0, "failed": 0, "total": 0, "results": []}
        
        # 列出所有待处理角色
        char_names = [c.get("name", "未知") for c in self.target_characters]
        self._log(f"   📝 角色列表: {', '.join(char_names)}")
        
        # 为每个角色添加输出类型
        for char in self.target_characters:
            char["output_types"] = output_types
        
        start_time = time.time()
        self._log(f"   ⏰ 开始时间: {datetime.now().strftime('%H:%M:%S')}")
        
        # 并发处理
        self._log("   🔄 启动并发任务...")
        self._log(f"   💡 预计生成 {total * len(output_types)} 张图像")
        
        results = self.generator.process_characters_sync(
            characters=self.target_characters,
            max_concurrency=max_concurrency,
            generate_images=True
        )
        
        elapsed = time.time() - start_time
        
        success = sum(1 for r in results if r.status == "success")
        failed = len(results) - success
        
        self._log("=" * 50)
        self._log(f"🚀 [generate_images_concurrent] 生成完成")
        self._log(f"   ⏱️ 总耗时: {elapsed:.2f}s")
        self._log(f"   📊 结果: 成功 {success}/{total}, 失败 {failed}/{total}")
        
        # 打印每个角色的结果摘要
        self._log("   📋 详细结果:")
        for r in results:
            status_icon = "✅" if r.status == "success" else "❌"
            portrait_ok = "portrait" in r.images and r.images["portrait"].success
            full_body_ok = "full_body" in r.images and r.images["full_body"].success
            portrait_str = "✓" if portrait_ok else "✗"
            full_body_str = "✓" if full_body_ok else "✗"
            self._log(f"      {status_icon} {r.character_name}: 头像={portrait_str}, 全身={full_body_str}")
        
        return {
            "success": success,
            "failed": failed,
            "total": len(results),
            "elapsed_time": f"{elapsed:.2f}s",
            "results": [r.to_dict() for r in results],
        }
    
    # ========================================================================
    # 结果管理
    # ========================================================================
    
    @traceable(name="CharacterVisualAgent.save_results")
    def save_results(self) -> Dict[str, Any]:
        """
        保存生成结果
        
        Returns:
            保存信息
        """
        self._log("=" * 50)
        self._log("💾 [save_results] 保存生成结果...")
        
        result = self.generator.save_results()
        
        self._log(f"   📄 输出文件: {result.get('output_file', 'N/A')}")
        self._log(f"   📖 README: {result.get('readme_file', 'N/A')}")
        self._log(f"   👥 总角色数: {result.get('total_characters', 0)}")
        self._log(f"   📊 成功: {result.get('success_count', 0)}, 失败: {result.get('failed_count', 0)}")
        
        return result
    
    def get_results(self) -> List[Dict[str, Any]]:
        """获取所有结果"""
        return [r.to_dict() for r in self.generator.results.values()]
    
    def get_character_result(self, character_name: str) -> Optional[Dict[str, Any]]:
        """获取单个角色的结果"""
        for result in self.generator.results.values():
            if result.character_name == character_name:
                return result.to_dict()
        return None
    
    def get_prompts(self, character_name: str) -> Optional[Dict[str, str]]:
        """获取角色的提示词"""
        for char in self.characters_data:
            if char.get("name") == character_name:
                return char.get("_prompts")
        return None
    
    # ========================================================================
    # 产物管理
    # ========================================================================
    
    def load_saved_results(self) -> Dict[str, Any]:
        """
        从文件加载已保存的结果
        
        Returns:
            加载结果信息
        """
        results_file = self.output_manager.root_dir / "phase3_visual" / "character_visuals" / "character_visuals.json"
        
        if not results_file.exists():
            return {
                "success": False,
                "error": "结果文件不存在",
                "results": []
            }
        
        try:
            with open(results_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            # 兼容两种格式: "characters" (新格式) 和 "results" (旧格式)
            results = data.get("characters", data.get("results", []))
            
            return {
                "success": True,
                "total": len(results),
                "generated_at": data.get("generated_at"),
                "results": results
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "results": []
            }
    
    def get_all_visuals(self, include_pending: bool = True) -> List[Dict[str, Any]]:
        """
        获取所有角色视觉数据
        
        Args:
            include_pending: 是否包含未生成的目标角色（默认 True）
        
        Returns:
            角色视觉数据列表（包含已生成和待生成的角色）
        """
        # 加载已保存的视觉结果
        loaded = self.load_saved_results()
        saved_visuals = loaded.get("results", []) if loaded.get("success") else []
        
        if not include_pending:
            return saved_visuals
        
        # 加载角色数据以获取所有目标角色
        if not self.characters_data:
            self.load_inputs()
        
        # 获取目标角色类型（包含所有角色类型，与角色提取接口保持一致）
        target_types = ["protagonist", "deuteragonist", "antagonist", "supporting", "minor"]
        target_characters = [
            char for char in self.characters_data
            if char.get("type") in target_types
        ]
        
        # 创建已保存角色的名称集合
        saved_names = {v.get("character_name") for v in saved_visuals}
        
        # 合并结果：已保存的 + 未生成的目标角色
        result = list(saved_visuals)
        
        for char in target_characters:
            char_name = char.get("name", "")
            if char_name and char_name not in saved_names:
                # 添加未生成的角色，状态为 pending
                result.append({
                    "character_id": char.get("id", char_name),
                    "character_name": char_name,
                    "status": "pending",
                    "prompts": None,
                    "images": {},
                    "error": None,
                    "started_at": None,
                    "completed_at": None,
                })
        
        return result
    
    def get_visual_by_character(self, character_name: str) -> Optional[Dict[str, Any]]:
        """
        获取指定角色的视觉数据
        
        Args:
            character_name: 角色名称
            
        Returns:
            角色视觉数据
        """
        visuals = self.get_all_visuals()
        for visual in visuals:
            if visual.get("character_name") == character_name:
                return visual
        return None
    
    def update_prompts(self, character_name: str, prompts: Dict[str, str]) -> Dict[str, Any]:
        """
        更新角色的提示词
        
        Args:
            character_name: 角色名称
            prompts: 新的提示词 (portrait_cn, portrait_en, full_body_cn, full_body_en)
            
        Returns:
            更新结果
        """
        loaded = self.load_saved_results()
        if not loaded.get("success"):
            return {"success": False, "error": loaded.get("error", "无法加载结果文件")}
        
        results = loaded.get("results", [])
        found = False
        
        for result in results:
            if result.get("character_name") == character_name:
                # 更新提示词
                if "prompts" not in result:
                    result["prompts"] = {}
                result["prompts"].update(prompts)
                found = True
                break
        
        if not found:
            return {"success": False, "error": f"未找到角色: {character_name}"}
        
        # 保存更新后的结果
        results_file = self.output_manager.root_dir / "phase3_visual" / "character_visuals" / "character_visuals.json"
        try:
            data = {
                "generated_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "total_characters": len(results),
                "results": results
            }
            with open(results_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            return {
                "success": True,
                "message": f"角色 {character_name} 的提示词已更新",
                "character_name": character_name,
                "prompts": prompts
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def delete_visual(self, character_name: str) -> Dict[str, Any]:
        """
        删除角色的视觉数据（包括图像文件）
        
        Args:
            character_name: 角色名称
            
        Returns:
            删除结果
        """
        loaded = self.load_saved_results()
        if not loaded.get("success"):
            return {"success": False, "error": loaded.get("error", "无法加载结果文件")}
        
        results = loaded.get("results", [])
        found_index = None
        deleted_files = []
        
        for i, result in enumerate(results):
            if result.get("character_name") == character_name:
                found_index = i
                # 删除图像文件
                images = result.get("images", {})
                for img_type, img_data in images.items():
                    files = img_data.get("files", [])
                    for file_path in files:
                        try:
                            path = Path(file_path)
                            if path.exists():
                                path.unlink()
                                deleted_files.append(str(path))
                        except Exception as e:
                            self._log(f"⚠️ 删除文件失败: {file_path}, {e}")
                break
        
        if found_index is None:
            return {"success": False, "error": f"未找到角色: {character_name}"}
        
        # 从结果中移除
        results.pop(found_index)
        
        # 保存更新后的结果
        results_file = self.output_manager.root_dir / "phase3_visual" / "character_visuals" / "character_visuals.json"
        try:
            data = {
                "generated_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "total_characters": len(results),
                "results": results
            }
            with open(results_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            return {
                "success": True,
                "message": f"角色 {character_name} 的视觉数据已删除",
                "character_name": character_name,
                "deleted_files": deleted_files
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def regenerate_character(
        self,
        character_name: str,
        output_types: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        重新生成单个角色的图像
        
        Args:
            character_name: 角色名称
            output_types: 输出类型列表
            
        Returns:
            生成结果
        """
        if output_types is None:
            output_types = ["portrait", "full_body"]
        
        # 加载角色数据
        if not self.characters_data:
            self.load_inputs()
        
        # 查找角色
        character = None
        for char in self.characters_data:
            if char.get("name") == character_name:
                character = char
                break
        
        if not character:
            return {"success": False, "error": f"未找到角色: {character_name}"}
        
        # 融合风格
        if not self.generator.style_context:
            self.merge_style()
        
        # 生成提示词
        prompts = self.generator.generate_prompts_for_character(character)
        if "error" in prompts:
            return {"success": False, "error": prompts["error"]}
        
        character["_prompts"] = prompts
        character["output_types"] = output_types
        
        # 生成图像
        try:
            results = self.generator.process_characters_sync(
                characters=[character],
                max_concurrency=1,
                generate_images=True
            )
            
            if results and len(results) > 0:
                result = results[0]
                # 保存结果
                self.save_results()
                
                return {
                    "success": result.status == "success",
                    "character_name": character_name,
                    "status": result.status,
                    "prompts": result.prompts,
                    "images": {k: v.to_dict() for k, v in result.images.items()},
                    "error": result.error
                }
            else:
                return {"success": False, "error": "生成失败"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def get_image_file(self, character_name: str, image_type: str = "portrait") -> Optional[str]:
        """
        获取角色的图像文件路径
        
        Args:
            character_name: 角色名称
            image_type: 图像类型 (portrait / full_body)
            
        Returns:
            图像文件路径
        """
        visual = self.get_visual_by_character(character_name)
        if not visual:
            return None
        
        images = visual.get("images", {})
        img_data = images.get(image_type, {})
        files = img_data.get("files", [])
        
        if files:
            return files[0]
        return None
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取视觉生成统计信息
        
        Returns:
            统计信息
        """
        loaded = self.load_saved_results()
        if not loaded.get("success"):
            return {
                "exists": False,
                "total_characters": 0,
                "success_count": 0,
                "failed_count": 0,
                "portrait_count": 0,
                "full_body_count": 0
            }
        
        results = loaded.get("results", [])
        success_count = sum(1 for r in results if r.get("status") == "success")
        failed_count = sum(1 for r in results if r.get("status") == "failed")
        portrait_count = sum(1 for r in results if r.get("images", {}).get("portrait", {}).get("files"))
        full_body_count = sum(1 for r in results if r.get("images", {}).get("full_body", {}).get("files"))
        
        return {
            "exists": True,
            "total_characters": len(results),
            "success_count": success_count,
            "failed_count": failed_count,
            "portrait_count": portrait_count,
            "full_body_count": full_body_count,
            "generated_at": loaded.get("generated_at")
        }
    
    def export_visuals(self, export_dir: Optional[str] = None) -> Dict[str, Any]:
        """
        导出所有视觉数据到指定目录
        
        Args:
            export_dir: 导出目录路径
            
        Returns:
            导出结果
        """
        import shutil
        
        if export_dir is None:
            export_dir = str(self.output_manager.root_dir / "exports" / "character_visuals")
        
        export_path = Path(export_dir)
        export_path.mkdir(parents=True, exist_ok=True)
        
        loaded = self.load_saved_results()
        if not loaded.get("success"):
            return {"success": False, "error": loaded.get("error", "无法加载结果")}
        
        results = loaded.get("results", [])
        exported_files = []
        
        for result in results:
            char_name = result.get("character_name", "unknown")
            images = result.get("images", {})
            
            for img_type, img_data in images.items():
                files = img_data.get("files", [])
                for file_path in files:
                    src = Path(file_path)
                    if src.exists():
                        dest = export_path / f"{char_name}_{img_type}{src.suffix}"
                        shutil.copy2(src, dest)
                        exported_files.append(str(dest))
        
        # 导出 JSON
        json_dest = export_path / "character_visuals.json"
        with open(json_dest, "w", encoding="utf-8") as f:
            json.dump(loaded, f, ensure_ascii=False, indent=2)
        exported_files.append(str(json_dest))
        
        return {
            "success": True,
            "export_dir": str(export_path),
            "exported_files": exported_files,
            "total_files": len(exported_files)
        }
    
    # ========================================================================
    # 完整流程
    # ========================================================================
    
    @traceable(name="CharacterVisualAgent.run_full_process")
    def run_full_process(self, generate_images: bool = True) -> Dict[str, Any]:
        """
        执行完整的视觉生成流程
        
        Args:
            generate_images: 是否生成图像
            
        Returns:
            完整结果
        """
        self._log("\n" + "=" * 60)
        self._log("🎨 人物视觉设计 Agent 启动")
        self._log("=" * 60)
        
        # Step 1: 加载数据
        self._log("\n📂 Step 1: 加载数据...")
        load_result = self.load_inputs()
        self._log(f"   角色数: {load_result['character_count']}")
        
        # Step 2: 获取目标角色
        self._log("\n🎯 Step 2: 筛选目标角色...")
        targets = self.get_target_characters()
        self._log(f"   目标角色: {len(targets)} 个")
        
        # Step 3: 融合风格
        self._log("\n🎨 Step 3: 融合风格信息...")
        style_context = self.merge_style()
        self._log(f"   画风: {style_context.get('art_style', 'N/A')}")
        
        # Step 4: 生成提示词
        self._log("\n✨ Step 4: 生成提示词...")
        prompts_result = self.generate_prompts_batch()
        self._log(f"   成功: {prompts_result['success']}, 失败: {prompts_result['failed']}")
        
        result = {
            "load_inputs": load_result,
            "target_characters": len(targets),
            "style_context": style_context,
            "prompts_result": prompts_result,
        }
        
        # Step 5: 生成图像（可选）
        if generate_images:
            self._log("\n🖼️ Step 5: 并发生成图像...")
            images_result = self.generate_images_concurrent(
                max_concurrency=self.max_concurrency
            )
            self._log(f"   成功: {images_result['success']}, 失败: {images_result['failed']}")
            self._log(f"   耗时: {images_result['elapsed_time']}")
            result["images_result"] = images_result
        
        # Step 6: 保存结果
        self._log("\n💾 Step 6: 保存结果...")
        save_result = self.save_results()
        self._log(f"   保存到: {save_result.get('output_file', 'N/A')}")
        result["save_result"] = save_result
        
        self._log("\n" + "=" * 60)
        self._log("✅ 处理完成")
        self._log("=" * 60)
        
        return result
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    @traceable(name="CharacterVisualAgent.process")
    def process(self, generate_images: bool = True) -> Dict[str, Any]:
        """
        处理入口
        
        Args:
            generate_images: 是否生成图像
            
        Returns:
            处理结果
        """
        logger.info("=" * 60)
        logger.info("🎨 [process] CharacterVisualAgent 开始处理")
        logger.info("=" * 60)
        logger.info(f"   生成图像: {generate_images}")
        logger.info(f"   工作目录: {self.output_manager.root_dir}")
        
        # 检查项目是否已初始化
        if not self.output_manager.is_initialized:
            logger.error("   ❌ 项目未初始化")
            return {
                "success": False,
                "error": "项目未初始化，请先使用 ChapterSplitterAgent 分割章节"
            }
        
        # 检查前置 Agent 是否已执行 - 检查多个可能的路径
        possible_paths = [
            self.output_manager.root_dir / "phase1_analysis" / "characters.json",  # 标准路径
            self.output_manager.root_dir / "phase1_analysis" / "characters" / "characters.json",  # 备用路径
        ]
        characters_file_exists = any(p.exists() for p in possible_paths)
        if not characters_file_exists:
            logger.error(f"   ❌ 角色数据不存在，已检查路径: {possible_paths}")
            return {
                "success": False,
                "error": "角色数据不存在，请先运行 CharacterAgent"
            }
        
        logger.info("   ✅ 前置检查通过")
        
        # 重置消息
        self.messages = []
        
        # 如果 deepagents 未安装，使用直接执行模式
        if self.agent is None:
            logger.info("   执行模式: 直接执行 (direct)")
            result = self.run_full_process(generate_images=generate_images)
            logger.info("=" * 60)
            logger.info("🎨 [process] 处理完成")
            logger.info("=" * 60)
            return {
                "success": True,
                "result": result,
                "mode": "direct"
            }
        
        # 使用 DeepAgent 模式
        logger.info("   执行模式: Agent 模式")
        from langchain_core.messages import HumanMessage
        
        task = f"""执行角色视觉生成流程:
1. load_inputs 加载数据
2. merge_style 融合风格
3. generate_prompts_batch 批量生成提示词
{'4. generate_images_concurrent 并发生成图像' if generate_images else ''}
{'5' if generate_images else '4'}. save_results 保存结果

开始处理。"""
        
        messages = [HumanMessage(content=task)]
        result = self.agent.invoke({"messages": messages})
        
        logger.info("=" * 60)
        logger.info("🎨 [process] 处理完成")
        logger.info("=" * 60)
        
        return {
            "success": True,
            "agent_response": result,
            "mode": "agent"
        }
    
    def stream_process(self, generate_images: bool = True):
        """
        流式处理模式
        
        Yields:
            处理过程中的更新
        """
        if self.agent is None:
            yield {"error": "DeepAgent 未初始化"}
            return
        
        from langchain_core.messages import HumanMessage
        
        task = f"""执行角色视觉生成流程:
1. load_inputs
2. merge_style
3. generate_prompts_batch
{'4. generate_images_concurrent' if generate_images else ''}
{'5' if generate_images else '4'}. save_results"""
        
        messages = [HumanMessage(content=task)]
        
        for chunk in self.agent.stream({"messages": messages}, stream_mode="updates"):
            yield chunk

