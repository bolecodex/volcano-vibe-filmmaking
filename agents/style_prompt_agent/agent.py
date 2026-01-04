"""
StylePromptAgent - 小说风格提示词生成 Agent

根据输入的小说内容，分析并生成详细的美术风格提示词。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from core.config import LLMConfig, create_llm, get_llm_config
from .extractor import StylePromptExtractor, StylePromptResult


class StylePromptAgent:
    """
    风格提示词生成 Agent
    
    用于分析小说内容并生成详细的美术风格提示词，
    可用于指导 AI 绘画、视频制作等视觉化工作。
    
    使用示例:
        ```python
        from agents.style_prompt_agent import StylePromptAgent
        
        agent = StylePromptAgent()
        result = agent.process_file("novel.md")
        print(result["formatted_output"])
        ```
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        llm_config: Optional[LLMConfig] = None,
        verbose: bool = True,
        streaming: bool = False,
        on_token: Optional[callable] = None,
    ):
        """
        初始化 Agent
        
        Args:
            model: 指定使用的模型名称
            llm_config: LLM 配置对象
            verbose: 是否输出详细日志
            streaming: 是否启用流式输出
            on_token: 流式输出时的 token 回调函数
        """
        self.verbose = verbose
        self.streaming = streaming
        self.on_token = on_token
        
        # 配置 LLM（启用流式输出时设置 streaming=True）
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
        
        # 初始化提取器（支持流式输出）
        self.extractor = StylePromptExtractor(
            llm=self.llm,
            streaming=streaming,
            on_token=on_token
        )
        
        self.messages: list = []
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    def process(self, novel_content: str) -> Dict[str, Any]:
        """
        处理小说内容，从风格库中匹配最佳风格
        
        Args:
            novel_content: 小说文本内容
            
        Returns:
            包含匹配风格的结果字典
        """
        self._log("\n" + "=" * 60)
        self._log("🎨 风格提示词生成 Agent 启动（风格库匹配模式）")
        self._log("=" * 60)
        
        self.messages = []
        self.extractor.state.reset()
        
        try:
            # Step 1: 加载内容
            self._log("\n📖 Step 1: 加载小说内容...")
            load_result = self.extractor.load_novel_content(novel_content)
            self._log(f"   ✅ 已加载 {load_result['content_length']} 字符")
            
            # Step 2: 轻量分析
            self._log("\n🔍 Step 2: 轻量风格分析...")
            analysis_result = self.extractor.analyze_style_lite()
            if "error" in analysis_result:
                self._log(f"   ❌ {analysis_result['error']}")
                return {"success": False, "error": analysis_result["error"]}
            
            analysis = analysis_result["analysis"]
            self._log(f"   ✅ 题材类型: {analysis.get('genre', '未知')}")
            self._log(f"   ✅ 情绪基调: {analysis.get('mood', '未知')}")
            self._log(f"   ✅ 时代背景: {analysis.get('era', '未知')}")
            
            # Step 3: 风格库匹配
            self._log("\n🎯 Step 3: 从风格库匹配最佳风格...")
            match_result = self.extractor.match_style()
            if "error" in match_result:
                self._log(f"   ❌ {match_result['error']}")
                return {"success": False, "error": match_result["error"]}
            
            result = self.extractor.state.result
            self._log(f"   ✅ 匹配风格: {result.matched_style_name}")
            self._log(f"   ✅ 匹配理由: {result.match_reason}")
            self._log(f"   ✅ 置信度: {result.match_confidence:.0%}")
            
            # 输出结果
            self._log("\n" + "=" * 60)
            self._log("📋 匹配结果:")
            self._log("=" * 60)
            self._log(result.to_formatted_output())
            
            return {
                "success": True,
                "formatted_output": result.to_formatted_output(),
                "result": result.to_dict(),
                "analysis": analysis,
                "style_prompt": {
                    # base_style 使用完整的风格描述（description）而非名称
                    "base_style": result.matched_style_description,
                    "matched_style_id": result.matched_style_id,
                    "matched_style_name": result.matched_style_name,
                    "matched_style_description": result.matched_style_description,
                    "matched_style_image": result.matched_style_image,
                },
                "state": self.extractor.state.to_dict(),
            }
            
        except Exception as e:
            self._log(f"\n❌ 处理失败: {str(e)}")
            return {"success": False, "error": str(e)}
    
    def process_file(self, file_path: str) -> Dict[str, Any]:
        """
        处理小说文件，生成风格提示词
        
        Args:
            file_path: 小说文件路径
            
        Returns:
            包含风格提示词的结果字典
        """
        path = Path(file_path)
        if not path.exists():
            return {"success": False, "error": f"文件不存在: {file_path}"}
        
        try:
            content = path.read_text(encoding="utf-8")
            result = self.process(content)
            result["source_file"] = str(path)
            return result
        except Exception as e:
            return {"success": False, "error": f"读取文件失败: {str(e)}"}
    
    def get_formatted_output(self) -> Optional[str]:
        """
        获取格式化的输出文本
        
        Returns:
            格式化的风格提示词文本，如果未处理则返回 None
        """
        if self.extractor.state.result:
            return self.extractor.state.result.to_formatted_output()
        return None
    
    def get_result(self) -> Optional[StylePromptResult]:
        """
        获取结果对象
        
        Returns:
            StylePromptResult 对象，如果未处理则返回 None
        """
        return self.extractor.state.result
    
    def save_result(self, output_path: str) -> Dict[str, Any]:
        """
        保存结果到文件
        
        Args:
            output_path: 输出文件路径
            
        Returns:
            保存结果
        """
        if not self.extractor.state.result:
            return {"success": False, "error": "没有可保存的结果，请先调用 process()"}
        
        try:
            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            
            output_text = self.extractor.state.result.to_formatted_output()
            path.write_text(output_text, encoding="utf-8")
            
            self._log(f"\n💾 结果已保存到: {path}")
            
            return {
                "success": True,
                "output_path": str(path),
            }
        except Exception as e:
            return {"success": False, "error": f"保存失败: {str(e)}"}


def analyze_novel_style(
    novel_content: str,
    model: Optional[str] = None,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    便捷函数：分析小说内容并生成风格提示词
    
    Args:
        novel_content: 小说内容
        model: 指定使用的模型
        verbose: 是否输出日志
        
    Returns:
        风格分析结果
    """
    agent = StylePromptAgent(model=model, verbose=verbose)
    return agent.process(novel_content)


def analyze_novel_style_from_file(
    file_path: str,
    model: Optional[str] = None,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    便捷函数：从文件分析小说风格并生成提示词
    
    Args:
        file_path: 小说文件路径
        model: 指定使用的模型
        verbose: 是否输出日志
        
    Returns:
        风格分析结果
    """
    agent = StylePromptAgent(model=model, verbose=verbose)
    return agent.process_file(file_path)

