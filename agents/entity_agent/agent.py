"""
🤖 EntityAgent 主类

小说实体提取 Agent:
- 从小说内容中提取角色和场景
- 生成绘画提示词
- 输出标准格式的 JSON
"""

from pathlib import Path
from typing import Optional, Dict, Any

from langsmith import traceable

from core.config import LLMConfig, get_llm_config, create_llm
from core.domain.entity import EntityState, EntityExtractionResult
from .extractor import EntityExtractor


class EntityAgent:
    """
    小说实体提取 Agent
    
    从小说内容中提取角色（Character）和场景（Scene），
    并生成用于 AI 绘画的提示词。
    
    使用示例:
        # 方式1: 使用文件路径
        agent = EntityAgent()
        result = agent.extract_from_file("novel.md")
        
        # 方式2: 使用文本内容
        agent = EntityAgent()
        result = agent.extract_from_content(novel_text)
        
        # 获取结果
        characters = agent.get_characters_json()
        scenes = agent.get_scenes_json()
        
        # 保存结果
        agent.save_results("./output")
    """
    
    # 默认风格描述（使用风格库的 description 格式）
    DEFAULT_STYLE = "写实风格（逼真纹理，自然光照，细节丰富，高清画质）"
    
    def __init__(
        self,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        style: str = None,
        verbose: bool = True,
        streaming: bool = False,
        on_token: Optional[callable] = None,
    ):
        """
        初始化实体提取 Agent
        
        Args:
            model: 模型名称（可选，优先使用 llm_config）
            llm_config: LLM 配置（可选，默认使用全局配置）
            style: 画风设定（默认使用完整的风格描述）
            verbose: 是否输出详细日志
            streaming: 是否启用流式输出
            on_token: 流式输出时的 token 回调函数
        """
        self.verbose = verbose
        self.style = style or self.DEFAULT_STYLE
        self.streaming = streaming
        self.on_token = on_token
        
        # 创建 LLM（启用流式输出时设置 streaming=True）
        if llm_config:
            if model:
                llm_config.model = model
            if streaming:
                llm_config.streaming = True
            self.llm = llm_config.create_llm()
        elif model:
            config = get_llm_config()
            config.model = model
            if streaming:
                config.streaming = True
            self.llm = config.create_llm()
        else:
            config = get_llm_config()
            if streaming:
                config.streaming = True
            self.llm = config.create_llm()
        
        # 创建提取器（支持流式输出）
        self.extractor = EntityExtractor(
            llm=self.llm,
            streaming=streaming,
            on_token=on_token
        )
        
        # 消息日志
        self.messages: list = []
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    @traceable(name="EntityAgent.extract_from_content", run_type="chain")
    def extract_from_content(
        self, 
        content: str, 
        style: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        从文本内容中提取实体
        
        Args:
            content: 小说文本内容
            style: 画风设定（可选，默认使用初始化时的设定）
            
        Returns:
            提取结果
        """
        self._log("\n" + "=" * 60)
        self._log("📚 实体提取 Agent 启动")
        self._log("=" * 60)
        
        # 使用指定的画风或默认画风
        use_style = style or self.style
        
        # 加载内容
        self._log(f"\n📖 加载内容... ({len(content)} 字)")
        load_result = self.extractor.load_content(content, style=use_style)
        if not load_result.get("success"):
            return load_result
        
        # 提取所有实体
        self._log(f"\n🔍 提取实体中... (画风: {use_style})")
        extract_result = self.extractor.extract_all()
        
        if extract_result.get("success"):
            self._log(f"\n✅ 提取完成:")
            self._log(f"   - 角色数量: {extract_result.get('character_count', 0)}")
            self._log(f"   - 场景数量: {extract_result.get('scene_count', 0)}")
        else:
            self._log(f"\n❌ 提取失败: {extract_result.get('error')}")
        
        self._log("\n" + "=" * 60)
        
        return extract_result
    
    @traceable(name="EntityAgent.extract_from_file", run_type="chain")
    def extract_from_file(
        self, 
        file_path: str, 
        style: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        从文件中提取实体
        
        Args:
            file_path: 文件路径
            style: 画风设定（可选）
            
        Returns:
            提取结果
        """
        path = Path(file_path)
        if not path.exists():
            return {"success": False, "error": f"文件不存在: {file_path}"}
        
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            self._log(f"\n📄 读取文件: {file_path}")
            return self.extract_from_content(content, style)
            
        except Exception as e:
            return {"success": False, "error": f"读取文件失败: {str(e)}"}
    
    # ========================================================================
    # 结果获取
    # ========================================================================
    
    def get_result(self) -> EntityExtractionResult:
        """获取完整的提取结果"""
        return self.extractor.get_result()
    
    def get_characters_json(self) -> Dict[str, Any]:
        """
        获取角色 JSON（与 char.json 格式一致）
        
        Returns:
            角色数据，格式：
            {
                "code": 200,
                "msg": "操作成功",
                "data": [...]
            }
        """
        return self.extractor.get_characters_json()
    
    def get_scenes_json(self) -> Dict[str, Any]:
        """
        获取场景 JSON（与 scece.json 格式一致）
        
        Returns:
            场景数据，格式：
            {
                "code": 200,
                "msg": "操作成功",
                "data": [...]
            }
        """
        return self.extractor.get_scenes_json()
    
    def get_characters(self) -> list:
        """获取角色列表"""
        return self.extractor.state.characters
    
    def get_scenes(self) -> list:
        """获取场景列表"""
        return self.extractor.state.scenes
    
    # ========================================================================
    # 保存结果
    # ========================================================================
    
    def save_results(
        self,
        output_dir: str = "./output",
        characters_filename: str = "characters.json",
        scenes_filename: str = "scenes.json"
    ) -> Dict[str, Any]:
        """
        保存结果到文件
        
        Args:
            output_dir: 输出目录
            characters_filename: 角色文件名
            scenes_filename: 场景文件名
            
        Returns:
            保存结果
        """
        self._log(f"\n💾 保存结果到: {output_dir}")
        result = self.extractor.save_results(
            output_dir=output_dir,
            characters_filename=characters_filename,
            scenes_filename=scenes_filename
        )
        
        if result.get("success"):
            self._log(f"   - 角色文件: {result.get('characters_file')}")
            self._log(f"   - 场景文件: {result.get('scenes_file')}")
        else:
            self._log(f"   ❌ 保存失败: {result.get('error')}")
        
        return result


# 便捷函数
def extract_entities(
    content: str = None,
    file_path: str = None,
    style: str = None,
    model: str = None,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    从小说中提取实体的便捷函数
    
    Args:
        content: 小说文本内容（与 file_path 二选一）
        file_path: 小说文件路径（与 content 二选一）
        style: 画风设定
        model: 模型名称
        verbose: 是否输出日志
        
    Returns:
        提取结果
        
    使用示例:
        # 从文件提取
        result = extract_entities(file_path="novel.md")
        
        # 从文本提取
        result = extract_entities(content=novel_text, style="暗黑、压抑的写实风格")
    """
    agent = EntityAgent(model=model, style=style, verbose=verbose)
    
    if file_path:
        result = agent.extract_from_file(file_path)
    elif content:
        result = agent.extract_from_content(content)
    else:
        return {"success": False, "error": "请提供 content 或 file_path"}
    
    if result.get("success"):
        result["characters_json"] = agent.get_characters_json()
        result["scenes_json"] = agent.get_scenes_json()
    
    return result

