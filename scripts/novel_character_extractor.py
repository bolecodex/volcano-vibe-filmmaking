#!/usr/bin/env python3
"""
📖 小说角色提取器

从小说内容中提取角色列表，输出格式兼容 seko 平台的 char.json 格式。

使用方式:
    python scripts/novel_character_extractor.py test_novels/no1.md -o output/characters.json
    
或者作为模块导入:
    from scripts.novel_character_extractor import NovelCharacterExtractor
    
    extractor = NovelCharacterExtractor()
    result = extractor.extract_from_file("test_novels/no1.md")
    print(result)
"""

import json
import uuid
import argparse
import os
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 加载环境变量
from dotenv import load_dotenv
load_dotenv(project_root / ".env")

# 尝试导入项目配置
try:
    from core.config import create_llm, get_llm_config
except ImportError:
    create_llm = None
    get_llm_config = None

# 尝试导入 langchain
try:
    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_openai import ChatOpenAI
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False


# ============================================================================
# 数据模型
# ============================================================================

@dataclass
class ExtractedCharacter:
    """提取的角色信息"""
    name: str
    gender: str = "male"
    age_group: str = "young_adult"
    appearance: str = ""
    personality: List[str] = field(default_factory=list)
    background: str = ""
    tone: str = ""
    prompt: str = ""
    style: str = "写实风格（逼真纹理，自然光照，细节丰富，高清画质）"
    
    def to_element_dict(self) -> Dict[str, Any]:
        """转换为 seko 平台的 element 格式"""
        # 生成唯一 ID
        element_id = str(uuid.uuid4().int)[:19]
        trans_id = str(uuid.uuid4().int)[:19]
        drama_char_id = uuid.uuid4().int % (10**19)
        drama_char_image_id = uuid.uuid4().int % (10**19)
        plan_char_id = str(drama_char_id)
        
        return {
            "elementId": element_id,
            "elementType": "CHARACTER",
            "transStatus": "GENERATING_COMPLETED",
            "transId": trans_id,
            "elementUrl": "",  # 图片链接留空
            "elementCtx": {
                "name": self.name,
                "tone": self.tone,
                "style": self.style,
                "gender": self.gender,
                "images": {
                    "frontPath": ""  # 图片路径留空
                },
                "prompt": self.prompt,
                "ageGroup": self.age_group,
                "sourceId": 0,
                "sourceType": 0,
                "characterType": "human",
                "imageSourceType": 0,
                "dramaCharacterId": drama_char_id,
                "dramaCharacterImageId": drama_char_image_id,
                "toneAudioUrl": "",  # 音频链接留空
                "toneId": 0,
                "planCharacterId": plan_char_id,
                "consistencyFlag": False
            }
        }


# ============================================================================
# 提示词
# ============================================================================

EXTRACT_CHARACTERS_PROMPT = """你是一位专业的小说分析师。请从以下小说内容中提取所有重要角色。

## 小说内容
{novel_content}

## 提取要求
1. 识别所有有名字的角色（包括绰号、称呼）
2. 同一角色的不同称呼要合并（如"老李"和"李大明"是同一人）
3. 忽略"路人"、"众人"等泛指
4. 只提取重要角色（有对白或多次出场的）

## 需要提取的信息
对每个角色，请提取：
- name: 角色主要名称
- gender: 性别 (male/female)
- age_group: 年龄段 (child/teenager/young_adult/middle_aged/elderly)
- appearance: 外貌描述（原文中的描述，或根据身份合理推断）
- personality: 性格特点列表
- background: 身份/背景（一句话）
- tone: 语音风格描述（如"真诚青年"、"温暖少女"、"擎苍大叔"等）

## 输出格式
请输出 JSON 数组，每个角色一个对象：
```json
[
  {{
    "name": "角色名",
    "gender": "male或female",
    "age_group": "年龄段",
    "appearance": "外貌描述",
    "personality": ["性格1", "性格2"],
    "background": "身份背景",
    "tone": "语音风格"
  }}
]
```

请只输出 JSON，不要其他内容。"""


GENERATE_VISUAL_PROMPT = """根据角色信息生成绘画提示词。

## 角色信息
- 名称: {name}
- 性别: {gender}
- 年龄段: {age_group}
- 外貌: {appearance}
- 性格: {personality}
- 背景: {background}

## 要求
生成一段用于 AI 绘画的提示词，格式如下：
"[风格]。全景，正面拍摄，[性别]，[年龄]，亚洲人，[发型]，[发色]。服饰穿搭：[服装描述]。其他：[表情/气质描述]。姿态：站立。"

## 示例
"写实。全景，正面拍摄，男性，青年，亚洲人，短发，黑色发色。服饰穿搭：深色连帽卫衣，内搭灰色T恤，深色牛仔裤，运动鞋。其他：眼神坚定，面部轮廓分明。姿态：站立。"

请只输出提示词文本，不要其他内容。"""


# ============================================================================
# 语音风格映射
# ============================================================================

TONE_MAPPING = {
    # 男性
    "真诚青年": {"gender": "male", "age": "young_adult"},
    "不羁青年": {"gender": "male", "age": "young_adult"},
    "阳光少年": {"gender": "male", "age": "teenager"},
    "擎苍大叔": {"gender": "male", "age": "middle_aged"},
    "傲娇霸总": {"gender": "male", "age": "middle_aged"},
    "搞笑大爷": {"gender": "male", "age": "elderly"},
    "沉稳男声": {"gender": "male", "age": "middle_aged"},
    
    # 女性
    "温暖少女": {"gender": "female", "age": "teenager"},
    "温柔学姐": {"gender": "female", "age": "young_adult"},
    "傲娇御姐": {"gender": "female", "age": "young_adult"},
    "嚣张小姐": {"gender": "female", "age": "young_adult"},
    "和蔼奶奶": {"gender": "female", "age": "elderly"},
    "成熟女声": {"gender": "female", "age": "middle_aged"},
}


def get_default_tone(gender: str, age_group: str) -> str:
    """根据性别和年龄获取默认语音风格"""
    if gender == "female":
        if age_group == "teenager":
            return "温暖少女"
        elif age_group == "young_adult":
            return "温柔学姐"
        elif age_group == "middle_aged":
            return "成熟女声"
        elif age_group == "elderly":
            return "和蔼奶奶"
        else:
            return "温柔学姐"
    else:  # male
        if age_group == "teenager":
            return "阳光少年"
        elif age_group == "young_adult":
            return "真诚青年"
        elif age_group == "middle_aged":
            return "擎苍大叔"
        elif age_group == "elderly":
            return "搞笑大爷"
        else:
            return "真诚青年"


# ============================================================================
# 主提取器类
# ============================================================================

class NovelCharacterExtractor:
    """小说角色提取器"""
    
    def __init__(self, llm=None, verbose: bool = True):
        """
        初始化提取器
        
        Args:
            llm: LangChain LLM 实例（可选，默认自动创建）
            verbose: 是否输出详细日志
        """
        self.verbose = verbose
        self.llm = llm
        
        if self.llm is None:
            self._init_llm()
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
    
    def _init_llm(self):
        """初始化 LLM"""
        # 优先使用项目配置
        if create_llm is not None:
            try:
                self.llm = create_llm()
                # 获取配置信息用于日志
                if get_llm_config is not None:
                    config = get_llm_config()
                    self._log(f"✅ 使用项目配置创建 LLM: {config.provider}/{config.get_model_name()}")
                else:
                    self._log("✅ 使用项目配置创建 LLM")
                return
            except Exception as e:
                self._log(f"⚠️ 项目配置失败: {e}")
        
        # 回退到直接创建
        if LANGCHAIN_AVAILABLE:
            # 检查各种 API key
            anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
            openai_key = os.environ.get("OPENAI_API_KEY")
            doubao_key = os.environ.get("ARK_API_KEY") or os.environ.get("DOUBAO_API_KEY")
            
            if anthropic_key:
                from langchain_anthropic import ChatAnthropic
                model = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5-20250929")
                self.llm = ChatAnthropic(
                    model=model,
                    api_key=anthropic_key,
                    temperature=0.7,
                    max_tokens=60000
                )
                self._log(f"✅ 使用 Anthropic 模型: {model}")
            elif openai_key:
                base_url = os.environ.get("OPENAI_BASE_URL")
                model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
                
                params = {
                    "model": model,
                    "api_key": openai_key,
                    "temperature": 0.7
                }
                if base_url:
                    params["base_url"] = base_url
                    
                self.llm = ChatOpenAI(**params)
                self._log(f"✅ 使用 OpenAI 模型: {model}")
            elif doubao_key:
                base_url = os.environ.get("DOUBAO_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")
                model = os.environ.get("DOUBAO_MODEL", "doubao-seed-1-8-251228")
                
                self.llm = ChatOpenAI(
                    model=model,
                    api_key=doubao_key,
                    base_url=base_url,
                    temperature=0.7
                )
                self._log(f"✅ 使用豆包模型: {model}")
            else:
                raise ValueError(
                    "未设置 API 密钥环境变量。请设置以下任一:\n"
                    "  - ANTHROPIC_API_KEY\n"
                    "  - OPENAI_API_KEY\n"
                    "  - ARK_API_KEY 或 DOUBAO_API_KEY"
                )
        else:
            raise ImportError("需要安装 langchain: pip install langchain-openai langchain-anthropic")
    
    def _call_llm(self, prompt: str, system_prompt: str = None) -> str:
        """调用 LLM"""
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        
        response = self.llm.invoke(messages)
        return response.content
    
    def _parse_json_response(self, response: str) -> Any:
        """解析 JSON 响应"""
        content = response.strip()
        
        # 提取 JSON 块
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.split("```")[1].split("```")[0].strip()
        
        # 找到 JSON 数组或对象
        start_bracket = content.find('[')
        start_brace = content.find('{')
        
        if start_bracket >= 0 and (start_brace < 0 or start_bracket < start_brace):
            end = content.rfind(']') + 1
            if end > start_bracket:
                content = content[start_bracket:end]
        elif start_brace >= 0:
            end = content.rfind('}') + 1
            if end > start_brace:
                content = content[start_brace:end]
        
        return json.loads(content)
    
    def extract_from_text(self, novel_content: str) -> Dict[str, Any]:
        """
        从小说文本中提取角色
        
        Args:
            novel_content: 小说内容文本
            
        Returns:
            符合 char.json 格式的结果字典
        """
        self._log("\n" + "=" * 60)
        self._log("📖 小说角色提取器启动")
        self._log("=" * 60)
        
        # Step 1: 使用 LLM 提取角色信息
        self._log("\n🔍 Step 1: 分析小说内容，提取角色...")
        
        # 如果内容太长，截断
        max_chars = 30000
        if len(novel_content) > max_chars:
            self._log(f"   ⚠️ 内容过长 ({len(novel_content)} 字符)，截取前 {max_chars} 字符")
            novel_content = novel_content[:max_chars]
        
        prompt = EXTRACT_CHARACTERS_PROMPT.format(novel_content=novel_content)
        
        try:
            response = self._call_llm(prompt)
            characters_data = self._parse_json_response(response)
            self._log(f"   ✅ 提取到 {len(characters_data)} 个角色")
        except Exception as e:
            self._log(f"   ❌ 提取失败: {e}")
            return {"code": 500, "msg": f"提取失败: {e}", "data": []}
        
        # Step 2: 为每个角色生成视觉提示词
        self._log("\n🎨 Step 2: 生成角色视觉提示词...")
        
        extracted_characters: List[ExtractedCharacter] = []
        
        for i, char_data in enumerate(characters_data):
            name = char_data.get("name", f"角色{i+1}")
            self._log(f"   处理角色 [{i+1}/{len(characters_data)}]: {name}")
            
            gender = char_data.get("gender", "male")
            age_group = char_data.get("age_group", "young_adult")
            appearance = char_data.get("appearance", "")
            personality = char_data.get("personality", [])
            background = char_data.get("background", "")
            tone = char_data.get("tone", "")
            
            # 如果没有指定 tone，根据性别和年龄自动分配
            if not tone:
                tone = get_default_tone(gender, age_group)
            
            # 生成视觉提示词
            try:
                visual_prompt = self._generate_visual_prompt(
                    name=name,
                    gender=gender,
                    age_group=age_group,
                    appearance=appearance,
                    personality=personality,
                    background=background
                )
            except Exception as e:
                self._log(f"      ⚠️ 生成提示词失败: {e}")
                # 使用默认提示词
                gender_cn = "女性" if gender == "female" else "男性"
                visual_prompt = f"写实。全景，正面拍摄，{gender_cn}，亚洲人。姿态：站立。"
            
            character = ExtractedCharacter(
                name=name,
                gender=gender,
                age_group=age_group,
                appearance=appearance,
                personality=personality,
                background=background,
                tone=tone,
                prompt=visual_prompt,
                style="写实风格（逼真纹理，自然光照，细节丰富，高清画质）"
            )
            extracted_characters.append(character)
        
        # Step 3: 转换为输出格式
        self._log("\n📦 Step 3: 生成输出...")
        
        result = {
            "code": 200,
            "msg": "操作成功",
            "data": [char.to_element_dict() for char in extracted_characters]
        }
        
        self._log(f"\n✅ 完成！共提取 {len(extracted_characters)} 个角色")
        self._log("=" * 60)
        
        return result
    
    def _generate_visual_prompt(
        self,
        name: str,
        gender: str,
        age_group: str,
        appearance: str,
        personality: List[str],
        background: str
    ) -> str:
        """生成角色视觉提示词"""
        prompt = GENERATE_VISUAL_PROMPT.format(
            name=name,
            gender="女性" if gender == "female" else "男性",
            age_group=self._translate_age_group(age_group),
            appearance=appearance or "无详细描述",
            personality=", ".join(personality) if personality else "无",
            background=background or "无"
        )
        
        response = self._call_llm(prompt)
        return response.strip().strip('"').strip("'")
    
    def _translate_age_group(self, age_group: str) -> str:
        """翻译年龄段"""
        mapping = {
            "child": "儿童",
            "teenager": "青少年",
            "young_adult": "青年",
            "middle_aged": "中年",
            "elderly": "老年"
        }
        return mapping.get(age_group, "青年")
    
    def extract_from_file(self, file_path: str) -> Dict[str, Any]:
        """
        从文件中提取角色
        
        Args:
            file_path: 小说文件路径
            
        Returns:
            符合 char.json 格式的结果字典
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")
        
        self._log(f"📂 读取文件: {file_path}")
        
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        self._log(f"   文件大小: {len(content)} 字符")
        
        return self.extract_from_text(content)
    
    def save_result(self, result: Dict[str, Any], output_path: str):
        """
        保存结果到文件
        
        Args:
            result: 提取结果
            output_path: 输出文件路径
        """
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=4)
        
        self._log(f"💾 结果已保存到: {output_path}")


# ============================================================================
# CLI 入口
# ============================================================================

def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(
        description="从小说中提取角色列表",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python scripts/novel_character_extractor.py test_novels/no1.md
    python scripts/novel_character_extractor.py test_novels/no1.md -o output/characters.json
    python scripts/novel_character_extractor.py test_novels/no1.md --quiet
        """
    )
    
    parser.add_argument(
        "input_file",
        help="小说文件路径 (支持 .txt, .md 格式)"
    )
    
    parser.add_argument(
        "-o", "--output",
        help="输出文件路径 (默认输出到控制台)",
        default=None
    )
    
    parser.add_argument(
        "-q", "--quiet",
        help="静默模式，不输出日志",
        action="store_true"
    )
    
    args = parser.parse_args()
    
    # 创建提取器
    extractor = NovelCharacterExtractor(verbose=not args.quiet)
    
    # 执行提取
    try:
        result = extractor.extract_from_file(args.input_file)
        
        if args.output:
            extractor.save_result(result, args.output)
        else:
            # 输出到控制台
            print("\n" + "=" * 60)
            print("📋 提取结果:")
            print("=" * 60)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            
    except Exception as e:
        print(f"❌ 错误: {e}")
        raise


if __name__ == "__main__":
    main()

