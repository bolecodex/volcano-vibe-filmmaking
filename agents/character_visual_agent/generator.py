"""
🎨 CharacterVisualGenerator - 角色视觉生成器

核心图像生成逻辑:
- 提示词生成
- 并发图像生成
- 图生图一致性保持
"""

import asyncio
import json
import base64
import logging
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime

from langsmith import traceable

# 获取 logger
logger = logging.getLogger("character_visual_agent")


# ============================================================================
# 数据模型
# ============================================================================

@dataclass
class SeedreamConfig:
    """Seedream 4.5 生成配置"""
    size: str = "2K"                        # "2K" / "4K" / "custom"
    aspect_ratio: str = "1:1"               # "1:1", "3:4", "9:16" 等
    width: Optional[int] = None             # 自定义宽度 (size="custom"时)
    height: Optional[int] = None            # 自定义高度 (size="custom"时)
    save_path: Optional[str] = None         # 本地保存路径
    image_format: str = "png"               # "png" / "jpg"


@dataclass
class ConcurrencyConfig:
    """并发处理配置"""
    max_concurrency: int = 10               # 最大并发数，默认10
    retry_count: int = 3                    # 失败重试次数
    retry_delay: float = 1.0                # 重试延迟(秒)
    timeout: float = 300.0                  # 单个角色处理超时时间(秒)


@dataclass
class ImageResult:
    """单个图像的生成结果"""
    urls: List[str] = field(default_factory=list)       # Replicate 返回的图像 URL
    files: List[str] = field(default_factory=list)      # 本地保存的文件路径
    generation_type: str = "txt2img"                    # "txt2img" / "img2img" / "sequence"
    success: bool = True
    error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "urls": self.urls,
            "files": self.files,
            "generation_type": self.generation_type,
            "success": self.success,
            "error": self.error,
        }


@dataclass
class CharacterVisualRequest:
    """角色视觉生成请求"""
    # 角色信息
    character_id: str
    character_name: str
    visual_profile: Dict[str, Any] = field(default_factory=dict)
    appearance: str = ""
    gender: str = ""
    personality: List[str] = field(default_factory=list)
    character_type: str = "supporting"
    
    # 风格信息
    style_anchor: Dict[str, Any] = field(default_factory=dict)
    visual_guidelines: Dict[str, Any] = field(default_factory=dict)
    
    # 生成配置
    output_types: List[str] = field(default_factory=lambda: ["portrait", "full_body"])
    size: str = "2K"
    portrait_aspect_ratio: str = "3:4"
    full_body_aspect_ratio: str = "9:16"
    image_style: Optional[str] = None  # 风格覆写


@dataclass
class CharacterVisualResult:
    """角色视觉生成结果"""
    character_id: str
    character_name: str
    
    # 生成的提示词
    prompts: Dict[str, str] = field(default_factory=dict)
    
    # 生成的图像
    images: Dict[str, ImageResult] = field(default_factory=dict)
    
    # 状态
    status: str = "pending"  # "pending" / "processing" / "success" / "failed"
    error: Optional[str] = None
    
    # 时间戳
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "character_id": self.character_id,
            "character_name": self.character_name,
            "prompts": self.prompts,
            "images": {k: v.to_dict() for k, v in self.images.items()},
            "status": self.status,
            "error": self.error,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }


# ============================================================================
# CharacterVisualGenerator
# ============================================================================

class CharacterVisualGenerator:
    """
    角色视觉生成器
    
    核心功能:
    1. 生成角色绘图提示词 (调用 LLM)
    2. 并发生成角色图像 (调用 Seedream)
    3. 图生图保持一致性
    """
    
    def __init__(
        self,
        llm=None,
        output_dir: str = "output/character_visuals",
        concurrency_config: Optional[ConcurrencyConfig] = None,
        verbose: bool = True,
        progress_callback: Optional[Callable] = None
    ):
        """
        初始化生成器
        
        Args:
            llm: LangChain LLM 实例 (用于生成提示词)
            output_dir: 输出目录
            concurrency_config: 并发配置
            verbose: 是否输出详细日志
            progress_callback: 进度回调函数
        """
        self.llm = llm
        self.output_dir = Path(output_dir)
        self.concurrency_config = concurrency_config or ConcurrencyConfig()
        self.verbose = verbose
        self.progress_callback = progress_callback
        
        # 确保输出目录存在
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 风格上下文 (融合后)
        self.style_context: Dict[str, Any] = {}
        
        # 结果缓存
        self.results: Dict[str, CharacterVisualResult] = {}
    
    def _log(self, message: str, level: int = logging.INFO):
        """输出日志"""
        if self.verbose:
            print(message)
        logger.log(level, message)
    
    def _debug(self, message: str):
        """输出调试日志"""
        logger.debug(message)
    
    def set_llm(self, llm):
        """设置 LLM"""
        self.llm = llm
    
    # ========================================================================
    # 工具函数
    # ========================================================================
    
    @staticmethod
    def image_to_base64_data_url(image_path: str) -> str:
        """将本地图片转换为 Base64 Data URL"""
        path = Path(image_path)
        suffix = path.suffix.lower()
        mime_type = "image/png" if suffix == ".png" else "image/jpeg"
        
        with open(path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode()
        
        return f"data:{mime_type};base64,{encoded}"
    
    # ========================================================================
    # 风格融合
    # ========================================================================
    
    @traceable(name="CharacterVisualGenerator.merge_style")
    def merge_style(
        self,
        style_anchor: Dict[str, Any],
        worldbuilding: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        融合风格信息，生成统一的风格上下文
        
        Args:
            style_anchor: 风格锚点数据
            worldbuilding: 世界观设定数据 (可选)
            
        Returns:
            风格上下文字典
        """
        from .prompts import STYLE_MERGE_PROMPT, STYLE_TEMPLATES, QUALITY_PREFIX_TEMPLATE
        
        logger.debug("[Generator.merge_style] 开始风格融合...")
        logger.debug(f"   风格锚点: {bool(style_anchor)}")
        logger.debug(f"   世界观: {bool(worldbuilding)}")
        
        # 提取风格维度
        dimensions = style_anchor.get("dimensions", {})
        logger.debug(f"   风格维度: {list(dimensions.keys())}")
        
        # 如果有 LLM，使用 LLM 融合风格
        if self.llm:
            try:
                logger.debug("   使用 LLM 进行风格融合...")
                prompt = STYLE_MERGE_PROMPT.format(
                    style_anchor=json.dumps(style_anchor, ensure_ascii=False, indent=2),
                    worldbuilding=json.dumps(worldbuilding, ensure_ascii=False, indent=2) if worldbuilding else "无"
                )
                
                logger.debug(f"   LLM 提示词长度: {len(prompt)} 字符")
                response = self.llm.invoke(prompt)
                content = response.content if hasattr(response, 'content') else str(response)
                logger.debug(f"   LLM 响应长度: {len(content)} 字符")
                
                # 解析 JSON
                import re
                json_match = re.search(r'```json\s*([\s\S]*?)\s*```', content)
                if json_match:
                    self.style_context = json.loads(json_match.group(1))
                else:
                    # 尝试直接解析
                    self.style_context = json.loads(content)
                    
                self._log("✅ 风格融合完成 (LLM)")
                logger.debug(f"   融合结果: 时代={self.style_context.get('era')}, 画风={self.style_context.get('art_style')}")
                return self.style_context
                
            except Exception as e:
                self._log(f"⚠️ LLM 风格融合失败: {e}，使用默认规则", logging.WARNING)
        
        # 默认规则融合
        logger.debug("   使用规则进行风格融合...")
        era = dimensions.get("时代", dimensions.get("era", "现代"))
        art_style = dimensions.get("画风", dimensions.get("art_style", "anime"))
        color_tone = dimensions.get("色调", dimensions.get("color_tone", "cool"))
        
        logger.debug(f"   提取参数: era={era}, art_style={art_style}, color_tone={color_tone}")
        
        # 获取风格模板
        style_key = "anime"  # 默认动漫风格
        if "写实" in art_style or "realistic" in art_style.lower():
            style_key = "realistic"
        elif "插画" in art_style or "illustration" in art_style.lower():
            style_key = "illustration"
        elif "吉卜力" in art_style or "ghibli" in art_style.lower():
            style_key = "ghibli"
        elif "新海诚" in art_style or "shinkai" in art_style.lower():
            style_key = "makoto_shinkai"
        
        logger.debug(f"   选择风格模板: {style_key}")
        template = STYLE_TEMPLATES.get(style_key, STYLE_TEMPLATES["anime"])
        
        self.style_context = {
            "era": era,
            "era_en": self._translate_era(era),
            "art_style": art_style,
            "art_style_en": ", ".join(template["tags_en"]),
            "color_tone": color_tone,
            "color_tone_en": f"{color_tone} color palette" if color_tone else "balanced colors",
            "style_tags_cn": template["tags_cn"],
            "style_tags_en": template["tags_en"],
            "quality_prefix": QUALITY_PREFIX_TEMPLATE,
        }
        
        self._log("✅ 风格融合完成 (规则)")
        logger.debug(f"   风格标签 (EN): {self.style_context['style_tags_en']}")
        return self.style_context
    
    def _translate_era(self, era: str) -> str:
        """翻译时代背景"""
        era_map = {
            "现代": "modern",
            "古代": "ancient",
            "未来": "futuristic",
            "民国": "republican era China",
            "唐朝": "Tang dynasty",
            "宋朝": "Song dynasty",
            "明朝": "Ming dynasty",
            "清朝": "Qing dynasty",
            "中世纪": "medieval",
            "维多利亚": "Victorian era",
        }
        return era_map.get(era, era)
    
    # ========================================================================
    # 提示词生成
    # ========================================================================
    
    @traceable(name="CharacterVisualGenerator.generate_prompts")
    def generate_prompts_for_character(
        self,
        character: Dict[str, Any],
        style_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, str]:
        """
        为单个角色生成提示词
        
        Args:
            character: 角色数据
            style_context: 风格上下文 (可选，默认使用已融合的)
            
        Returns:
            提示词字典 {portrait_en, portrait_cn, full_body_en, full_body_cn}
        """
        from .prompts import VISUAL_PROMPT_GENERATION, QUALITY_PREFIX_TEMPLATE
        
        character_name = character.get("name", "Unknown")
        logger.debug(f"[Generator.generate_prompts] 角色: {character_name}")
        
        style_ctx = style_context or self.style_context
        if not style_ctx:
            style_ctx = {"quality_prefix": QUALITY_PREFIX_TEMPLATE, "style_tags_en": ["anime style"]}
            logger.debug("   使用默认风格上下文")
        
        gender = character.get("gender", "")
        character_type = character.get("type", "supporting")
        appearance = character.get("appearance", "")
        personality = character.get("personality", [])
        visual_profile = character.get("visual_profile", {})
        
        logger.debug(f"   性别: {gender}, 类型: {character_type}")
        logger.debug(f"   visual_profile: {bool(visual_profile)}")
        
        # 如果有 LLM，使用 LLM 生成
        if self.llm:
            try:
                logger.debug("   使用 LLM 生成提示词...")
                prompt = VISUAL_PROMPT_GENERATION.format(
                    character_name=character_name,
                    gender=gender,
                    character_type=character_type,
                    visual_profile=json.dumps(visual_profile, ensure_ascii=False, indent=2),
                    appearance=appearance,
                    personality=", ".join(personality) if personality else "未知",
                    style_context=json.dumps(style_ctx, ensure_ascii=False, indent=2)
                )
                
                logger.debug(f"   LLM 提示词长度: {len(prompt)} 字符")
                response = self.llm.invoke(prompt)
                content = response.content if hasattr(response, 'content') else str(response)
                logger.debug(f"   LLM 响应长度: {len(content)} 字符")
                
                # 解析 JSON
                import re
                json_match = re.search(r'```json\s*([\s\S]*?)\s*```', content)
                if json_match:
                    result = json.loads(json_match.group(1))
                else:
                    result = json.loads(content)
                
                prompts = {
                    "portrait_en": result.get("portrait_prompt_en", ""),
                    "portrait_cn": result.get("portrait_prompt_cn", ""),
                    "full_body_en": result.get("full_body_prompt_en", ""),
                    "full_body_cn": result.get("full_body_prompt_cn", ""),
                }
                logger.debug(f"   ✅ LLM 提示词生成成功")
                logger.debug(f"   portrait_en 长度: {len(prompts['portrait_en'])} 字符")
                return prompts
                
            except Exception as e:
                self._log(f"⚠️ LLM 提示词生成失败: {e}，使用规则生成", logging.WARNING)
        
        # 规则生成
        logger.debug("   使用规则生成提示词...")
        return self._generate_prompts_by_rules(character, style_ctx)
    
    def _generate_prompts_by_rules(
        self,
        character: Dict[str, Any],
        style_context: Dict[str, Any]
    ) -> Dict[str, str]:
        """规则生成提示词"""
        from .prompts import COMPOSITION_TEMPLATES
        
        quality = style_context.get("quality_prefix", "masterpiece, best quality")
        style_tags = ", ".join(style_context.get("style_tags_en", ["anime style"]))
        
        # 角色信息
        name = character.get("name", "character")
        gender = character.get("gender", "")
        visual_profile = character.get("visual_profile", {})
        
        # 构建角色描述
        char_parts = []
        
        # 性别
        if gender in ["女", "female"]:
            char_parts.append("1 girl")
        elif gender in ["男", "male"]:
            char_parts.append("1 boy")
        else:
            char_parts.append("1 person")
        
        char_parts.append("solo")
        
        # 年龄
        age = visual_profile.get("age_range")
        if age:
            char_parts.append(f"{age} years old")
        
        # 发型
        hair_color = visual_profile.get("hair_color", "black")
        hair_length = visual_profile.get("hair_length", "")
        hair_style = visual_profile.get("hair_style", "")
        if hair_color or hair_length or hair_style:
            hair_desc = " ".join(filter(None, [hair_color, hair_length, hair_style]))
            char_parts.append(f"{hair_desc} hair")
        
        # 眼睛
        eye_color = visual_profile.get("eye_color")
        eyes = visual_profile.get("eyes")
        if eye_color:
            char_parts.append(f"{eye_color} eyes")
        if eyes:
            char_parts.append(eyes)
        
        # 体型
        build = visual_profile.get("build")
        if build:
            char_parts.append(f"{build} build")
        
        # 服装
        outfit = visual_profile.get("default_outfit")
        if outfit:
            char_parts.append(f"wearing {outfit}")
        
        # 气质
        aura = visual_profile.get("aura")
        if aura:
            char_parts.append(f"{aura} aura")
        
        # 表情
        expression = visual_profile.get("typical_expression")
        if expression:
            char_parts.append(f"{expression} expression")
        
        # 配饰
        accessories = visual_profile.get("accessories", [])
        if accessories:
            char_parts.append(f"with {', '.join(accessories)}")
        
        character_desc = ", ".join(char_parts)
        
        # 肖像提示词
        portrait_composition = COMPOSITION_TEMPLATES["portrait"]["en"]
        portrait_en = f"{quality}, {style_tags}, {character_desc}, {portrait_composition}"
        
        # 全身提示词
        full_body_composition = COMPOSITION_TEMPLATES["full_body"]["en"]
        full_body_en = f"{quality}, {style_tags}, {character_desc}, {full_body_composition}"
        
        # 中文版本 (简化)
        portrait_cn = f"高质量, {name}肖像, 上半身, 简洁背景"
        full_body_cn = f"高质量, {name}全身照, 站立姿势, 精致背景"
        
        return {
            "portrait_en": portrait_en,
            "portrait_cn": portrait_cn,
            "full_body_en": full_body_en,
            "full_body_cn": full_body_cn,
        }
    
    # ========================================================================
    # 图像生成
    # ========================================================================
    
    @traceable(name="CharacterVisualGenerator.generate_portrait")
    def generate_portrait(
        self,
        character_name: str,
        prompt: str,
        save_path: Optional[str] = None,
        size: str = "2K",
        aspect_ratio: str = "3:4"
    ) -> ImageResult:
        """
        生成角色头像 (文生图)
        
        Args:
            character_name: 角色名
            prompt: 提示词
            save_path: 保存路径
            size: 分辨率
            aspect_ratio: 宽高比
            
        Returns:
            ImageResult
        """
        from ..image_tools import seedream_text_to_image
        
        logger.info(f"[Generator.generate_portrait] 角色: {character_name}")
        logger.debug(f"   分辨率: {size}, 宽高比: {aspect_ratio}")
        logger.debug(f"   提示词: {prompt[:100]}...")
        
        # 使用扁平目录结构，文件命名为: {角色名}_head_{序号}.png
        if save_path is None:
            save_path = str(self.output_dir)
        filename_prefix = f"{character_name}_head"
        logger.debug(f"   保存路径: {save_path}, 文件名前缀: {filename_prefix}")
        
        try:
            logger.debug("   调用 seedream_text_to_image API...")
            result_json = seedream_text_to_image.invoke({
                "prompt": prompt,
                "size": size,
                "aspect_ratio": aspect_ratio,
                "save_path": save_path,
                "filename_prefix": filename_prefix,
            })
            
            result = json.loads(result_json)
            logger.debug(f"   API 返回: success={result.get('success')}")
            
            if result.get("success"):
                img_result = ImageResult(
                    urls=result.get("urls", []),
                    files=result.get("files", []),
                    generation_type="txt2img",
                    success=True,
                )
                logger.info(f"   ✅ 头像生成成功: {img_result.files[0] if img_result.files else 'N/A'}")
                return img_result
            else:
                logger.error(f"   ❌ 头像生成失败: {result.get('error')}")
                return ImageResult(
                    success=False,
                    error=result.get("error", "Unknown error"),
                    generation_type="txt2img",
                )
                
        except Exception as e:
            logger.error(f"   ❌ 头像生成异常: {e}")
            return ImageResult(
                success=False,
                error=str(e),
                generation_type="txt2img",
            )
    
    @traceable(name="CharacterVisualGenerator.generate_full_body")
    def generate_full_body(
        self,
        character_name: str,
        prompt: str,
        portrait_path: str,
        save_path: Optional[str] = None,
        size: str = "2K",
        aspect_ratio: str = "9:16"
    ) -> ImageResult:
        """
        生成角色全身照 (图生图)
        
        Args:
            character_name: 角色名
            prompt: 提示词
            portrait_path: 头像路径 (用于保持一致性)
            save_path: 保存路径
            size: 分辨率
            aspect_ratio: 宽高比
            
        Returns:
            ImageResult
        """
        from ..image_tools import seedream_image_to_image
        
        logger.info(f"[Generator.generate_full_body] 角色: {character_name}")
        logger.debug(f"   分辨率: {size}, 宽高比: {aspect_ratio}")
        logger.debug(f"   参考头像: {portrait_path}")
        logger.debug(f"   提示词: {prompt[:100]}...")
        
        # 使用扁平目录结构，文件命名为: {角色名}_body_{序号}.png
        if save_path is None:
            save_path = str(self.output_dir)
        filename_prefix = f"{character_name}_body"
        logger.debug(f"   保存路径: {save_path}, 文件名前缀: {filename_prefix}")
        
        try:
            # 将头像转为 Base64
            logger.debug("   转换头像为 Base64...")
            portrait_base64 = self.image_to_base64_data_url(portrait_path)
            logger.debug(f"   Base64 长度: {len(portrait_base64)} 字符")
            
            logger.debug("   调用 seedream_image_to_image API...")
            result_json = seedream_image_to_image.invoke({
                "prompt": prompt,
                "reference_images": portrait_base64,
                "size": size,
                "aspect_ratio": aspect_ratio,
                "save_path": save_path,
                "filename_prefix": filename_prefix,
            })
            
            result = json.loads(result_json)
            logger.debug(f"   API 返回: success={result.get('success')}")
            
            if result.get("success"):
                img_result = ImageResult(
                    urls=result.get("urls", []),
                    files=result.get("files", []),
                    generation_type="img2img",
                    success=True,
                )
                logger.info(f"   ✅ 全身照生成成功: {img_result.files[0] if img_result.files else 'N/A'}")
                return img_result
            else:
                logger.error(f"   ❌ 全身照生成失败: {result.get('error')}")
                return ImageResult(
                    success=False,
                    error=result.get("error", "Unknown error"),
                    generation_type="img2img",
                )
                
        except Exception as e:
            logger.error(f"   ❌ 全身照生成异常: {e}")
            return ImageResult(
                success=False,
                error=str(e),
                generation_type="img2img",
            )
    
    # ========================================================================
    # 并发处理
    # ========================================================================
    
    async def _process_single_character(
        self,
        character: Dict[str, Any],
        style_context: Dict[str, Any],
        semaphore: asyncio.Semaphore,
        generate_images: bool = True
    ) -> CharacterVisualResult:
        """
        处理单个角色的完整流程（头像→全身照）
        
        注意：使用 asyncio.to_thread() 将同步阻塞操作放到线程池中，
        以实现真正的并发执行。
        """
        async with semaphore:
            character_id = character.get("id", character.get("name", "unknown"))
            character_name = character.get("name", "Unknown")
            
            logger.info(f"[_process_single_character] 🚀 开始处理: {character_name}")
            logger.debug(f"   角色 ID: {character_id}")
            logger.debug(f"   输出类型: {character.get('output_types', ['portrait', 'full_body'])}")
            
            result = CharacterVisualResult(
                character_id=character_id,
                character_name=character_name,
                status="processing",
                started_at=datetime.now().isoformat(),
            )
            
            self._log(f"      🚀 [{character_name}] 开始处理...")
            
            try:
                # 1. 生成提示词 (使用线程池执行同步方法)
                self._log(f"      📝 [{character_name}] Step 1: 生成提示词...")
                prompts = await asyncio.to_thread(
                    self.generate_prompts_for_character, character, style_context
                )
                result.prompts = prompts
                prompt_preview = prompts.get("portrait_en", "")[:40]
                self._log(f"      ✓  [{character_name}] 提示词完成: {prompt_preview}...")
                
                if not generate_images:
                    result.status = "success"
                    result.completed_at = datetime.now().isoformat()
                    self._log(f"      ✅ [{character_name}] 仅提示词模式完成")
                    return result
                
                # 2. 生成头像 (文生图，使用线程池执行)
                self._log(f"      🎨 [{character_name}] Step 2: 生成头像 (txt2img)...")
                portrait_result = await asyncio.to_thread(
                    self.generate_portrait,
                    character_name=character_name,
                    prompt=prompts["portrait_en"],
                    size="2K",
                    aspect_ratio="3:4",
                )
                result.images["portrait"] = portrait_result
                
                if not portrait_result.success:
                    result.status = "failed"
                    result.error = f"头像生成失败: {portrait_result.error}"
                    result.completed_at = datetime.now().isoformat()
                    self._log(f"      ❌ [{character_name}] 头像生成失败: {portrait_result.error}", logging.WARNING)
                    return result
                
                portrait_file = portrait_result.files[0] if portrait_result.files else None
                self._log(f"      ✓  [{character_name}] 头像生成成功")
                
                # 3. 生成全身照 (图生图，依赖头像，使用线程池执行)
                if portrait_file and "full_body" in character.get("output_types", ["portrait", "full_body"]):
                    self._log(f"      🎨 [{character_name}] Step 3: 生成全身照 (img2img)...")
                    full_body_result = await asyncio.to_thread(
                        self.generate_full_body,
                        character_name=character_name,
                        prompt=prompts["full_body_en"],
                        portrait_path=portrait_file,
                        size="2K",
                        aspect_ratio="9:16",
                    )
                    result.images["full_body"] = full_body_result
                    if full_body_result.success:
                        self._log(f"      ✓  [{character_name}] 全身照生成成功")
                    else:
                        self._log(f"      ⚠️  [{character_name}] 全身照失败: {full_body_result.error}", logging.WARNING)
                else:
                    self._log(f"      ⏭️  [{character_name}] 跳过全身照")
                
                result.status = "success"
                result.completed_at = datetime.now().isoformat()
                elapsed = (datetime.fromisoformat(result.completed_at) - datetime.fromisoformat(result.started_at)).total_seconds()
                self._log(f"      ✅ [{character_name}] 处理完成 ({elapsed:.1f}s)")
                
            except Exception as e:
                result.status = "failed"
                result.error = str(e)
                result.completed_at = datetime.now().isoformat()
                self._log(f"❌ 角色处理失败: {character_name}, 错误: {e}")
                logger.error(f"   ❌ 处理异常: {character_name}, 错误: {e}")
            
            return result
    
    @traceable(name="CharacterVisualGenerator.process_characters_concurrent")
    async def process_characters_concurrent(
        self,
        characters: List[Dict[str, Any]],
        style_context: Optional[Dict[str, Any]] = None,
        max_concurrency: Optional[int] = None,
        generate_images: bool = True
    ) -> List[CharacterVisualResult]:
        """
        并发处理多个角色
        
        Args:
            characters: 角色列表
            style_context: 风格上下文
            max_concurrency: 最大并发数
            generate_images: 是否生成图像 (False 则只生成提示词)
            
        Returns:
            处理结果列表
        """
        style_ctx = style_context or self.style_context
        max_concurrent = max_concurrency or self.concurrency_config.max_concurrency
        
        total = len(characters)
        self._log(f"[Generator] 🔄 开始并发处理 {total} 个角色...")
        self._log(f"   ⚙️ 最大并发: {max_concurrent}, 生成图像: {'是' if generate_images else '否'}")
        
        semaphore = asyncio.Semaphore(max_concurrent)
        
        # 创建包装任务以输出进度
        async def task_with_progress(idx: int, char: Dict[str, Any]):
            char_name = char.get("name", "未知")
            self._log(f"   [{idx}/{total}] 🚀 开始处理: {char_name}")
            task_start = datetime.now()
            result = await self._process_single_character(char, style_ctx, semaphore, generate_images)
            task_elapsed = (datetime.now() - task_start).total_seconds()
            
            if result.status == "success":
                self._log(f"   [{idx}/{total}] ✅ 完成: {char_name} ({task_elapsed:.1f}s)")
            else:
                self._log(f"   [{idx}/{total}] ❌ 失败: {char_name} - {result.error}")
            return result
        
        tasks = [
            task_with_progress(i+1, char)
            for i, char in enumerate(characters)
        ]
        
        self._log(f"   🔄 启动 {len(tasks)} 个并发任务...")
        start_time = datetime.now()
        results = await asyncio.gather(*tasks, return_exceptions=True)
        elapsed = (datetime.now() - start_time).total_seconds()
        
        self._log(f"   ⏱️ 并发执行完成，总耗时: {elapsed:.1f}s")
        
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                self._log(f"   ❌ 任务 {i+1} 异常: {result}", logging.ERROR)
                processed_results.append(CharacterVisualResult(
                    character_id=characters[i].get("id", "unknown"),
                    character_name=characters[i].get("name", "Unknown"),
                    status="failed",
                    error=str(result),
                    completed_at=datetime.now().isoformat(),
                ))
            else:
                processed_results.append(result)
        
        # 统计结果
        success_count = sum(1 for r in processed_results if r.status == "success")
        failed_count = len(processed_results) - success_count
        self._log(f"   📊 处理统计: 成功 {success_count}/{total}, 失败 {failed_count}/{total}")
        
        # 缓存结果
        for result in processed_results:
            self.results[result.character_id] = result
        
        logger.debug(f"   已缓存 {len(processed_results)} 个结果")
        
        return processed_results
    
    def process_characters_sync(
        self,
        characters: List[Dict[str, Any]],
        style_context: Optional[Dict[str, Any]] = None,
        max_concurrency: Optional[int] = None,
        generate_images: bool = True
    ) -> List[CharacterVisualResult]:
        """
        同步版本的并发处理
        
        注意：此方法会检测是否在运行中的事件循环内调用。
        - 如果在事件循环外调用（如直接命令行），使用 asyncio.run()
        - 如果在事件循环内调用（如 FastAPI），使用 nest_asyncio 或线程池
        """
        logger.debug("[Generator.process_characters_sync] 调用同步包装器...")
        
        try:
            # 检查是否有运行中的事件循环
            loop = asyncio.get_running_loop()
        except RuntimeError:
            # 没有运行中的事件循环，可以使用 asyncio.run()
            loop = None
        
        if loop is None:
            # 没有运行中的事件循环，直接使用 asyncio.run()
            logger.debug("   没有运行中的事件循环，使用 asyncio.run()")
            return asyncio.run(self.process_characters_concurrent(
                characters, style_context, max_concurrency, generate_images
            ))
        else:
            # 在运行中的事件循环内，使用线程池执行
            logger.debug("   检测到运行中的事件循环，使用线程池执行")
            import concurrent.futures
            
            def run_in_new_loop():
                new_loop = asyncio.new_event_loop()
                asyncio.set_event_loop(new_loop)
                try:
                    return new_loop.run_until_complete(
                        self.process_characters_concurrent(
                            characters, style_context, max_concurrency, generate_images
                        )
                    )
                finally:
                    new_loop.close()
            
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(run_in_new_loop)
                return future.result()
    
    # ========================================================================
    # 结果保存
    # ========================================================================
    
    def save_results(
        self,
        results: Optional[List[CharacterVisualResult]] = None,
        output_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        保存处理结果
        
        Args:
            results: 结果列表 (可选，默认使用缓存)
            output_path: 输出路径
            
        Returns:
            保存信息
        """
        logger.info("[Generator.save_results] 保存处理结果...")
        
        if results is None:
            results = list(self.results.values())
            logger.debug(f"   使用缓存结果: {len(results)} 个")
        
        if output_path is None:
            output_path = str(self.output_dir / "character_visuals.json")
        
        logger.debug(f"   输出路径: {output_path}")
        
        # 统计
        success_count = sum(1 for r in results if r.status == "success")
        failed_count = len(results) - success_count
        
        logger.info(f"   统计: 成功 {success_count}, 失败 {failed_count}")
        
        # 构建输出数据
        output_data = {
            "generated_at": datetime.now().isoformat(),
            "total_characters": len(results),
            "success_count": success_count,
            "failed_count": failed_count,
            "style_context": self.style_context,
            "characters": [r.to_dict() for r in results],
        }
        
        # 保存 JSON
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(output_data, f, ensure_ascii=False, indent=2)
        
        self._log(f"💾 结果已保存到: {output_path}")
        logger.debug(f"   JSON 文件大小: {output_file.stat().st_size} 字节")
        
        # 生成 README
        readme_path = output_file.parent / "README.md"
        self._generate_readme(results, readme_path)
        logger.debug(f"   README 已生成: {readme_path}")
        
        return {
            "output_file": str(output_file),
            "readme_file": str(readme_path),
            "total_characters": len(results),
            "success_count": success_count,
            "failed_count": failed_count,
        }
    
    def _generate_readme(
        self,
        results: List[CharacterVisualResult],
        output_path: Path
    ):
        """生成 README 文件"""
        lines = [
            "# 角色视觉生成结果",
            "",
            f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "## 统计",
            "",
            f"- 总角色数: {len(results)}",
            f"- 成功: {sum(1 for r in results if r.status == 'success')}",
            f"- 失败: {sum(1 for r in results if r.status == 'failed')}",
            "",
            "## 角色列表",
            "",
        ]
        
        for result in results:
            status_icon = "✅" if result.status == "success" else "❌"
            lines.append(f"### {status_icon} {result.character_name}")
            lines.append("")
            
            if result.prompts:
                lines.append("**提示词:**")
                lines.append("")
                if result.prompts.get("portrait_en"):
                    lines.append(f"- Portrait: `{result.prompts['portrait_en'][:100]}...`")
                lines.append("")
            
            if result.images:
                lines.append("**生成图像:**")
                lines.append("")
                for img_type, img_result in result.images.items():
                    if img_result.files:
                        for f in img_result.files:
                            lines.append(f"- {img_type}: `{f}`")
                lines.append("")
            
            if result.error:
                lines.append(f"**错误:** {result.error}")
                lines.append("")
        
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

