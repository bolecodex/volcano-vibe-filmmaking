"""
🔍 人物提取器

核心提取逻辑：
- 从章节内容中识别角色
- 解析对白和说话者
- 提取角色属性
- 分析角色关系
"""

import re
import json
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict
from datetime import datetime

from schemas import OutputManager, ArtifactType

from .models import (
    Character,
    Relationship,
    CharacterType,
    RelationType,
    CharacterState
)


class CharacterExtractor:
    """人物信息提取器"""
    
    def __init__(self, output_manager: OutputManager):
        """
        初始化提取器
        
        Args:
            output_manager: 统一输出管理器（必需）
        """
        self.output_manager = output_manager
        self.state = CharacterState()
        
        # 编译正则表达式
        self._compile_patterns()
    
    def _compile_patterns(self):
        """编译提取用的正则表达式"""
        # 场景行模式: "人物：角色1、角色2、角色3"
        self.scene_characters_pattern = re.compile(
            r'^人物[：:]\s*(.+)$',
            re.MULTILINE
        )
        
        # 外貌描述关键词
        self.appearance_keywords = [
            # 通用
            '身材', '体型', '身高', '脸', '眼', '眉', '嘴', '鼻', '耳',
            '头发', '发型', '长发', '短发', '黑发', '白发', '金发',
            '穿着', '服饰', '衣服', '袍', '裙', '甲',
            # 动物特征
            '毛', '毛发', '毛色', '皮毛', '爪', '尾巴', '耳朵',
            '金黄', '黑色', '白色', '灰色', '棕色',
            # 气质
            '美丽', '俊', '帅', '漂亮', '英俊', '妖艳', '清秀',
            '威武', '雄壮', '健壮', '瘦弱', '高大', '矮小',
        ]
        
        # 对白模式（剧本格式）: "角色名\n(语气)\n对白内容" 或 "角色名\n对白内容"
        # 角色名要求：2-6个中文字符，不含标点
        self.dialogue_pattern = re.compile(
            r'^([\u4e00-\u9fff]{2,6})\n'  # 角色名（2-6个中文字符）
            r'(?:[\（(]([^）)]+)[\）)]\n)?'  # 可选的语气/情绪标注
            r'([^\n]+)',  # 对白内容
            re.MULTILINE
        )
        
        # 小说对白模式: 「对白」xxx说/道, 或 xxx说/道：「对白」
        self.novel_dialogue_pattern = re.compile(
            r'(?:'
            r'[「"](.*?)[」"].*?([\u4e00-\u9fff]{2,6})(?:说|道|喊|叫|问|答|笑道|冷道|怒道|大喊|低声)'
            r'|'
            r'([\u4e00-\u9fff]{2,6})(?:说|道|喊|叫|问|答|笑道|冷道|怒道|大喊|低声)[：:]*[「"]([^」"]+)[」"]'
            r')',
            re.MULTILINE
        )
        
        # OS/VO 对白模式
        self.os_vo_pattern = re.compile(
            r'^([^\n]{1,20})\n'
            r'(?:OS|VO|os|vo)\s*(?:[\（(]([^）)]+)[\）)])?\n?'
            r'([^\n]+)',
            re.MULTILINE
        )
        
        # 动作描述中的角色提及: "△角色名xxx"
        self.action_mention_pattern = re.compile(
            r'[△▲].*?([^\s，。、！？：；""''（）\d]{2,10}?)(?:的|在|把|被|对|向|跟|和|与)',
            re.MULTILINE
        )
        
        # 名字+动作模式: "大黄看着xxx", "温晴说道"
        self.name_action_pattern = re.compile(
            r'^([^\s，。、！？：；""''（）△▲\d\n]{2,10}?)'
            r'(?:说|道|喊|叫|笑|哭|看|走|跑|站|坐|躺|飞|打|踢|抓|咬|吼|叫)',
        )
        
        # 小说角色提及模式: 
        # "职业/称谓+名字+动作" 如 "医生胡芳揉着...", "保安老李转身..."
        # "名字+在..." 如 "张伟立刻赔着笑跑开"
        self.novel_character_mention_pattern = re.compile(
            r'(?:'
            # 职业/称谓 + 名字
            r'(?:医生|护士|律师|老师|教授|老板|经理|保安|司机|'
            r'中介|女生|男生|大爷|大妈|先生|女士|小姐|'
            r'投行女|外科医生|地产策划师|女大学生|女律师)'
            r'([\u4e00-\u9fff]{2,4})'
            r'|'
            # 老X/小X + 动作
            r'(?:老|小)([\u4e00-\u9fff]{1,2})(?:便|就|立刻|马上|转身|大步)'
            r'|'
            # 名字(2-3字) + 动作
            r'([\u4e00-\u9fff]{2,3})(?:立刻|马上|便|就|突然|正在|开始|继续)'
            r')',
            re.MULTILINE
        )
        
        # 特殊角色标记
        self.special_markers = {
            '（狗）': '狗',
            '（陈宇）': '人类（重生前）',
            '狗': '狗',
        }
    
    # ========================================================================
    # 章节加载
    # ========================================================================
    
    def load_chapters_from_project(self) -> Dict[str, Any]:
        """
        从当前项目加载章节目录
        
        自动从 OutputManager 管理的项目中获取章节文件。
            
        Returns:
            加载结果信息
        """
        # 获取章节目录路径
        chapters_dir = self.output_manager.root_dir / "phase1_analysis" / "chapters"
        
        if not chapters_dir.exists():
            raise ValueError(f"章节目录不存在: {chapters_dir}，请先使用 NovelChapterAgent 分割章节")
        
        return self.load_chapters_dir(str(chapters_dir))
    
    def load_chapters_dir(self, chapters_dir: str) -> Dict[str, Any]:
        """
        加载章节目录
        
        Args:
            chapters_dir: 章节目录路径
            
        Returns:
            加载结果信息
        """
        path = Path(chapters_dir)
        if not path.exists():
            raise ValueError(f"目录不存在: {chapters_dir}")
        
        # 查找所有章节文件
        chapter_files = sorted(path.glob("chapter_*.txt"))
        if not chapter_files:
            raise ValueError(f"未找到章节文件: {chapters_dir}")
        
        # 检查 metadata.json (或 index.json)
        metadata_file = path / "metadata.json"
        index_file = path / "index.json"
        metadata = None
        
        if metadata_file.exists():
            with open(metadata_file, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
        elif index_file.exists():
            with open(index_file, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
        
        self.state.chapters_dir = str(path)
        self.state.chapter_count = len(chapter_files)
        
        return {
            "chapters_dir": str(path),
            "chapter_count": len(chapter_files),
            "has_metadata": metadata is not None,
            "metadata_chapters": len(metadata.get("chapters", [])) if metadata else 0,
        }
    
    def read_chapter(self, chapter_index: int) -> Optional[str]:
        """
        读取单个章节内容
        
        Args:
            chapter_index: 章节索引
            
        Returns:
            章节内容
        """
        if not self.state.chapters_dir:
            return None
        
        chapter_file = Path(self.state.chapters_dir) / f"chapter_{chapter_index:03d}.txt"
        if not chapter_file.exists():
            return None
        
        with open(chapter_file, 'r', encoding='utf-8') as f:
            return f.read()
    
    def read_all_chapters(self) -> List[Tuple[int, str]]:
        """
        读取所有章节
        
        Returns:
            (章节索引, 章节内容) 列表
        """
        if not self.state.chapters_dir:
            return []
        
        chapters = []
        path = Path(self.state.chapters_dir)
        
        for chapter_file in sorted(path.glob("chapter_*.txt")):
            # 从文件名提取索引
            match = re.search(r'chapter_(\d+)\.txt', chapter_file.name)
            if match:
                index = int(match.group(1))
                with open(chapter_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                chapters.append((index, content))
        
        return chapters
    
    # ========================================================================
    # 人物识别
    # ========================================================================
    
    def extract_characters_from_scene_line(self, content: str) -> List[str]:
        """
        从场景"人物:"行提取角色名
        
        Args:
            content: 章节内容
            
        Returns:
            角色名列表
        """
        characters = []
        
        for match in self.scene_characters_pattern.finditer(content):
            chars_str = match.group(1)
            # 分割角色名（支持顿号、逗号、空格）
            names = re.split(r'[、，,\s]+', chars_str)
            for name in names:
                name = name.strip()
                # 过滤空名和通用词
                if name and len(name) >= 2 and name not in ['其他', '若干', '等']:
                    characters.append(name)
        
        return characters
    
    def extract_characters_from_novel_intro(self, content: str) -> List[Dict[str, str]]:
        """
        从小说叙述中提取角色介绍
        
        识别模式如：
        - "我叫刘天铎"
        - "房产中介张伟"  
        - "医生胡芳揉着..."
        - "投行女苏瑶"
        - "女大学生周晓晓"
        - "保安老李便大步流星地..."
        
        Args:
            content: 章节内容
            
        Returns:
            [{"name": 名字, "role": 职业/身份}, ...]
        """
        characters = []
        seen = set()
        
        # 模式1: "我叫XXX" 或 "我是XXX"
        pattern1 = re.compile(r'我叫([\u4e00-\u9fff]{2,4})|我是([\u4e00-\u9fff]{2,4})')
        for match in pattern1.finditer(content):
            name = match.group(1) or match.group(2)
            if name and name not in seen and self._is_valid_speaker(name):
                seen.add(name)
                characters.append({"name": name, "role": "主角/叙述者"})
        
        # 模式2: "职业/身份 + 名字" 如 "医生胡芳", "保安老李", "中介张伟"
        roles = [
            '医生', '护士', '律师', '老师', '教授', '老板', '经理', '总监',
            '保安', '司机', '中介', '厨师', '服务员', '警察', '军人',
            '投行女', '外科医生', '地产策划师', '房产中介',
            '女大学生', '女律师', '女记者', '女白领',
            '男大学生', '男律师', '男记者',
            '小混混', '流氓', '大爷', '大妈', '老人', '年轻人',
        ]
        
        for role in roles:
            pattern = re.compile(rf'{role}([\u4e00-\u9fff]{{2,4}})')
            for match in pattern.finditer(content):
                name = match.group(1)
                # 移除动词后缀
                name = re.sub(r'[揉看说道走跑站坐转便就立刻马上突然]+.*$', '', name)
                if name and len(name) >= 2 and name not in seen and self._is_valid_speaker(name):
                    seen.add(name)
                    characters.append({"name": name, "role": role})
        
        # 模式3: "老X便..." 或 "老X转身..."
        pattern3 = re.compile(r'老([\u4e00-\u9fff]{1,2})(?:便|就|立刻|马上|转身|大步)')
        for match in pattern3.finditer(content):
            name = "老" + match.group(1)
            if name not in seen and self._is_valid_speaker(name):
                seen.add(name)
                characters.append({"name": name, "role": "未知"})
        
        return characters
    
    def extract_dialogue_speakers(self, content: str) -> List[Dict[str, Any]]:
        """
        提取对白及说话者
        
        Args:
            content: 章节内容
            
        Returns:
            对白信息列表
        """
        dialogues = []
        seen_dialogues = set()  # 用于去重
        
        # 剧本格式对白
        for match in self.dialogue_pattern.finditer(content):
            speaker = match.group(1).strip()
            emotion = match.group(2).strip() if match.group(2) else None
            text = match.group(3).strip()
            
            # 过滤非人名（如场景描述、系统等）
            if self._is_valid_speaker(speaker):
                key = (speaker, text[:20])
                if key not in seen_dialogues:
                    seen_dialogues.add(key)
                    dialogues.append({
                        "speaker": speaker,
                        "emotion": emotion,
                        "text": text,
                        "type": "dialogue"
                    })
        
        # 小说格式对白: 「xxx」角色说 或 角色说「xxx」
        for match in self.novel_dialogue_pattern.finditer(content):
            # 匹配组: (对白1, 角色1, 角色2, 对白2)
            if match.group(2):  # 「对白」角色说 格式
                speaker = match.group(2).strip()
                text = match.group(1).strip()
            elif match.group(3):  # 角色说「对白」格式
                speaker = match.group(3).strip()
                text = match.group(4).strip()
            else:
                continue
            
            if self._is_valid_speaker(speaker) and text:
                key = (speaker, text[:20])
                if key not in seen_dialogues:
                    seen_dialogues.add(key)
                    dialogues.append({
                        "speaker": speaker,
                        "emotion": None,
                        "text": text,
                        "type": "novel_dialogue"
                    })
        
        # OS/VO 对白
        for match in self.os_vo_pattern.finditer(content):
            speaker = match.group(1).strip()
            emotion = match.group(2).strip() if match.group(2) else None
            text = match.group(3).strip()
            
            if self._is_valid_speaker(speaker):
                key = (speaker, text[:20])
                if key not in seen_dialogues:
                    seen_dialogues.add(key)
                    dialogues.append({
                        "speaker": speaker,
                        "emotion": emotion,
                        "text": text,
                        "type": "os_vo"
                    })
        
        return dialogues
    
    def _is_valid_speaker(self, name: str) -> bool:
        """检查是否是有效的说话者名称"""
        if not name:
            return False
        
        name = name.strip()
        
        # 长度限制：中文名一般2-6个字符
        if len(name) < 2 or len(name) > 10:
            return False
        
        # 排除包含标点符号的（说明是句子片段）
        punctuation_chars = '，。、！？：；""''「」【】（）()《》〈〉…—·'
        if any(char in name for char in punctuation_chars):
            return False
        
        # 排除以特定词开头的（句子片段特征）
        invalid_prefixes = [
            '是', '还有', '匆匆', '刚刚', '正在', '一个', '一位',
            '那个', '这个', '有个', '来了', '走了', '说着', '笑着',
            '哭着', '看着', '听着', '想着', '做着', '正', '在',
            '不', '没', '很', '太', '最', '就', '也', '都', '只',
            '但', '和', '与', '或', '如', '若', '当', '等', '把', '被',
        ]
        for prefix in invalid_prefixes:
            if name.startswith(prefix) and len(name) > len(prefix) + 2:
                return False
        
        # 排除以特定词结尾的（句子片段特征）
        invalid_suffixes = [
            '的', '了', '着', '过', '地', '得', '们', '吗', '呢', '吧',
            '啊', '呀', '哦', '哟', '嘛', '喽', '呗', '么',
        ]
        for suffix in invalid_suffixes:
            if name.endswith(suffix) and len(name) > 3:
                return False
        
        # 排除的词
        invalid_words = [
            '系统', '画面', '空镜', '闪回', '闪出', '字幕',
            '第', '集', '场', '内', '外', '日', '夜',
            '黎明', '黄昏', '清晨', '傍晚',
        ]
        
        # 排除的标记和集体名词
        invalid_names = [
            'OS', 'VO', 'os', 'vo',  # 旁白/画外音标记
            '狗群', '人群', '众人', '群众',  # 集体名词
            '妖众', '妖怪们', '狼群', '狗子们',
            '旁白', '画外音', '字幕',
            '大家', '所有人', '现场', '站台', '车厢',
        ]
        
        # 直接匹配无效名称
        if name in invalid_names:
            return False
        
        for word in invalid_words:
            if word in name:
                return False
        
        # 检查是否包含数字（场景编号）
        if re.search(r'\d', name):
            return False
        
        # 检查是否包含引号内容（「xxx」或 "xxx" 形式）
        if re.search(r'[「」""''《》]', name):
            return False
        
        # 检查是否全是动词/形容词（非名字特征）
        verb_patterns = [
            r'^[说道喊叫笑哭看走跑站坐躺飞打踢抓咬吼叫]+$',
        ]
        for pattern in verb_patterns:
            if re.match(pattern, name):
                return False
        
        return True
    
    def extract_mentioned_names(self, content: str) -> List[str]:
        """
        从动作描述中提取被提及的角色名
        
        Args:
            content: 章节内容
            
        Returns:
            角色名列表
        """
        names = []
        seen = set()
        
        # 从剧本动作描述提取
        for match in self.action_mention_pattern.finditer(content):
            name = match.group(1).strip()
            if self._is_valid_speaker(name) and name not in seen:
                seen.add(name)
                names.append(name)
        
        # 从小说叙述中提取
        for match in self.novel_character_mention_pattern.finditer(content):
            # 检查三个捕获组
            for i in range(1, 4):
                name = match.group(i)
                if name:
                    name = name.strip()
                    # 处理 老X 的情况
                    if i == 2 and len(name) <= 2:
                        name = "老" + name
                    if self._is_valid_speaker(name) and name not in seen:
                        seen.add(name)
                        names.append(name)
        
        return names
    
    def extract_appearance_snippets(self, content: str, character_name: str) -> List[str]:
        """
        从章节内容中提取角色的外貌描述片段
        
        Args:
            content: 章节内容
            character_name: 角色名
            
        Returns:
            外貌描述片段列表
        """
        snippets = []
        
        # 获取角色的所有名称（包括别名）
        char = self.state.get_character_by_name(character_name)
        names_to_search = [character_name]
        if char and char.aliases:
            names_to_search.extend(char.aliases)
        
        # 按行分析
        lines = content.split('\n')
        for i, line in enumerate(lines):
            # 检查是否包含角色名
            has_name = any(name in line for name in names_to_search)
            if not has_name:
                continue
            
            # 检查是否包含外貌关键词
            has_appearance_keyword = any(kw in line for kw in self.appearance_keywords)
            if not has_appearance_keyword:
                continue
            
            # 清理并保存片段
            snippet = line.strip()
            # 移除动作描述符号
            snippet = re.sub(r'^[△▲]\s*', '', snippet)
            
            if snippet and len(snippet) > 5:
                snippets.append(snippet)
        
        return snippets
    
    def collect_all_appearance_snippets(self, character_name: str) -> Dict[str, Any]:
        """
        从所有章节收集角色的外貌描述片段
        
        Args:
            character_name: 角色名
            
        Returns:
            {
                "character": 角色名,
                "snippets": [(章节索引, 片段内容), ...],
                "total_count": 片段总数
            }
        """
        all_snippets = []
        chapters = self.read_all_chapters()
        
        for index, content in chapters:
            snippets = self.extract_appearance_snippets(content, character_name)
            for snippet in snippets:
                all_snippets.append({
                    "chapter": index,
                    "text": snippet
                })
        
        return {
            "character": character_name,
            "snippets": all_snippets,
            "total_count": len(all_snippets)
        }
    
    # ========================================================================
    # 角色处理
    # ========================================================================
    
    def process_character_name(self, raw_name: str) -> Tuple[str, str, Optional[str]]:
        """
        处理角色名，提取别名和种族信息
        
        如: "大黄（狗）" -> ("大黄", "da_huang", "狗")
            "陈宇（大黄）" -> ("陈宇", "chen_yu", None) + alias "大黄"
        
        Args:
            raw_name: 原始角色名
            
        Returns:
            (名称, ID, 种族)
        """
        species = None
        
        # 提取括号中的信息
        bracket_match = re.search(r'[\（(]([^）)]+)[\）)]', raw_name)
        if bracket_match:
            bracket_content = bracket_match.group(1)
            # 检查是否是种族标记
            if bracket_content in ['狗', '人', '妖', '妖怪']:
                species = bracket_content
            raw_name = re.sub(r'[\（(][^）)]+[\）)]', '', raw_name).strip()
        
        # 生成 ID
        char_id = self._generate_id(raw_name)
        
        return raw_name, char_id, species
    
    def _generate_id(self, name: str) -> str:
        """生成角色ID"""
        # 简单的拼音化处理（实际项目可用 pypinyin）
        # 这里用简单的映射
        id_str = name.lower().replace(' ', '_')
        # 移除特殊字符
        id_str = re.sub(r'[^\w\u4e00-\u9fff]', '', id_str)
        return id_str if id_str else f"char_{hash(name) % 10000}"
    
    def merge_character_names(self, name1: str, name2: str) -> bool:
        """
        合并两个角色名（如果它们是同一角色的不同称呼）
        
        Args:
            name1: 主名称
            name2: 别名
            
        Returns:
            是否成功合并
        """
        char1 = self.state.get_character_by_name(name1)
        char2 = self.state.get_character_by_name(name2)
        
        if char1 and char2 and char1.id != char2.id:
            # 合并到出场次数更多的角色
            if char1.appearance_count >= char2.appearance_count:
                main_char, other_char = char1, char2
            else:
                main_char, other_char = char2, char1
            
            # 合并别名
            main_char.add_alias(other_char.name)
            for alias in other_char.aliases:
                main_char.add_alias(alias)
            
            # 合并出场
            for ch in other_char.appearance_chapters:
                main_char.add_appearance(ch)
            
            # 合并对白
            main_char.dialogue_count += other_char.dialogue_count
            main_char.key_dialogues.extend(other_char.key_dialogues)
            
            # 删除旧角色
            del self.state.characters[other_char.id]
            
            return True
        elif char1:
            char1.add_alias(name2)
            return True
        
        return False
    
    # ========================================================================
    # 完整提取流程
    # ========================================================================
    
    def extract_from_chapter(self, chapter_index: int, content: str) -> Dict[str, Any]:
        """
        从单个章节提取角色信息
        
        Args:
            chapter_index: 章节索引
            content: 章节内容
            
        Returns:
            提取结果
        """
        result = {
            "chapter_index": chapter_index,
            "characters_found": [],
            "dialogues_count": 0,
        }
        
        # 1. 从场景行提取（剧本格式）
        scene_chars = self.extract_characters_from_scene_line(content)
        for raw_name in scene_chars:
            name, char_id, species = self.process_character_name(raw_name)
            
            char = self.state.get_character_by_name(name)
            if not char:
                char = Character(id=char_id, name=name)
                if species:
                    char.species = species
                self.state.add_character(char)
                result["characters_found"].append(name)
            
            char.add_appearance(chapter_index)
            self.state.name_mentions[name] = self.state.name_mentions.get(name, 0) + 1
        
        # 2. 从小说角色介绍提取（小说格式）
        novel_chars = self.extract_characters_from_novel_intro(content)
        for char_info in novel_chars:
            name = char_info["name"]
            role = char_info["role"]
            
            name, char_id, species = self.process_character_name(name)
            
            char = self.state.get_character_by_name(name)
            if not char:
                char = Character(id=char_id, name=name)
                if species:
                    char.species = species
                if role and role != "未知":
                    char.title = role
                self.state.add_character(char)
                result["characters_found"].append(name)
            
            char.add_appearance(chapter_index)
            self.state.name_mentions[name] = self.state.name_mentions.get(name, 0) + 1
        
        # 3. 从对白提取
        dialogues = self.extract_dialogue_speakers(content)
        for dlg in dialogues:
            speaker = dlg["speaker"]
            name, char_id, species = self.process_character_name(speaker)
            
            char = self.state.get_character_by_name(name)
            if not char:
                char = Character(id=char_id, name=name)
                if species:
                    char.species = species
                self.state.add_character(char)
                result["characters_found"].append(name)
            
            char.add_appearance(chapter_index)
            char.add_dialogue(dlg["text"], chapter_index, dlg.get("emotion", ""))
            
            self.state.name_mentions[name] = self.state.name_mentions.get(name, 0) + 1
            self.state.total_dialogues += 1
            result["dialogues_count"] += 1
        
        # 4. 从动作描述提取
        mentioned = self.extract_mentioned_names(content)
        for name in mentioned:
            char = self.state.get_character_by_name(name)
            if not char:
                # 如果是新角色，也添加（但优先级较低）
                name, char_id, species = self.process_character_name(name)
                char = Character(id=char_id, name=name)
                if species:
                    char.species = species
                self.state.add_character(char)
                result["characters_found"].append(name)
            
            char.add_appearance(chapter_index)
            self.state.name_mentions[name] = self.state.name_mentions.get(name, 0) + 1
        
        self.state.processed_chapters += 1
        
        return result
    
    def extract_all(self) -> Dict[str, Any]:
        """
        从所有章节提取角色信息
        
        Returns:
            提取结果摘要
        """
        chapters = self.read_all_chapters()
        if not chapters:
            return {"error": "没有章节可处理"}
        
        results = []
        for index, content in chapters:
            result = self.extract_from_chapter(index, content)
            results.append(result)
        
        # 分类角色
        self._classify_characters()
        
        return {
            "processed_chapters": len(chapters),
            "total_characters": len(self.state.characters),
            "total_dialogues": self.state.total_dialogues,
            "chapter_results": results,
        }
    
    def _classify_characters(self):
        """根据出场次数和对白数量分类角色"""
        if not self.state.characters:
            return
        
        # 按出场次数排序
        chars_by_appearance = sorted(
            self.state.characters.values(),
            key=lambda c: (c.appearance_count, c.dialogue_count),
            reverse=True
        )
        
        total = len(chars_by_appearance)
        
        for i, char in enumerate(chars_by_appearance):
            if i < 2:  # 前2个是主角
                char.character_type = CharacterType.PROTAGONIST
            elif i < 5:  # 3-5 是重要配角
                char.character_type = CharacterType.SUPPORTING
            elif char.appearance_count >= 5:  # 出场5次以上是配角
                char.character_type = CharacterType.SUPPORTING
            elif char.dialogue_count > 0:  # 有对白是次要角色
                char.character_type = CharacterType.MINOR
            else:  # 仅被提及
                char.character_type = CharacterType.MENTIONED
    
    # ========================================================================
    # 关系分析
    # ========================================================================
    
    def analyze_relationships_from_content(self, content: str, chapter_index: int):
        """
        从内容分析角色关系
        
        Args:
            content: 章节内容
            chapter_index: 章节索引
        """
        # 关系关键词
        relation_patterns = {
            RelationType.LOVER: [r'喜欢', r'爱', r'心上人', r'白月光', r'暗恋'],
            RelationType.ENEMY: [r'仇', r'杀', r'恨', r'敌', r'打'],
            RelationType.MASTER: [r'师尊', r'师父', r'师傅'],
            RelationType.DISCIPLE: [r'弟子', r'徒弟', r'徒儿'],
            RelationType.FAMILY: [r'父', r'母', r'兄', r'弟', r'姐', r'妹', r'儿', r'女'],
            RelationType.ALLY: [r'盟', r'友', r'帮'],
        }
        
        # 获取所有角色名
        all_names = []
        for char in self.state.characters.values():
            all_names.append(char.name)
            all_names.extend(char.aliases)
        
        # 简单的共现分析
        # 在同一场景出现的角色可能有关系
        scene_chars = self.extract_characters_from_scene_line(content)
        
        # 分析对白中的关系提及
        for line in content.split('\n'):
            for rel_type, patterns in relation_patterns.items():
                for pattern in patterns:
                    if re.search(pattern, line):
                        # 查找这行涉及的角色
                        involved = []
                        for name in all_names:
                            if name in line:
                                char = self.state.get_character_by_name(name)
                                if char:
                                    involved.append(char)
                        
                        # 如果涉及两个角色，创建关系
                        if len(involved) >= 2:
                            self.state.add_relationship(Relationship(
                                from_character=involved[0].id,
                                to_character=involved[1].id,
                                relation_type=rel_type,
                                start_chapter=chapter_index,
                            ))
    
    def analyze_all_relationships(self):
        """分析所有章节中的关系"""
        chapters = self.read_all_chapters()
        for index, content in chapters:
            self.analyze_relationships_from_content(content, index)
    
    # ========================================================================
    # 输出保存
    # ========================================================================
    
    def save_results(self) -> Dict[str, Any]:
        """
        保存提取结果到 OutputManager
            
        Returns:
            保存结果信息
        """
        # 构建输出数据
        output_data = {
            "created_at": datetime.now().isoformat(),
            "source": self.state.chapters_dir,
            "summary": self.state.get_summary(),
            "main_characters": [
                char.to_dict() for char in self.state.characters.values()
                if char.character_type in [CharacterType.PROTAGONIST, CharacterType.DEUTERAGONIST]
            ],
            "supporting_characters": [
                char.to_dict() for char in self.state.characters.values()
                if char.character_type == CharacterType.SUPPORTING
            ],
            "minor_characters": [
                char.to_dict() for char in self.state.characters.values()
                if char.character_type in [CharacterType.MINOR, CharacterType.MENTIONED]
            ],
            "relationships": [rel.to_dict() for rel in self.state.relationships],
            "name_mentions": self.state.name_mentions,
        }
        
        # 使用 OutputManager 保存
        artifact = self.output_manager.save_artifact(
            artifact_type=ArtifactType.CHARACTERS,
            data=output_data,
            agent_name="character_agent",
            metadata={
                "source": self.state.chapters_dir,
                "character_count": len(self.state.characters),
                "relationship_count": len(self.state.relationships),
            }
        )
        
        # 获取实际保存路径
        save_path = self.output_manager.root_dir / artifact.filepath
        self.state.output_file = str(save_path)
        
        return {
            "output_file": str(save_path),
            "character_count": len(self.state.characters),
            "relationship_count": len(self.state.relationships),
            "artifact_id": artifact.id,
            "artifact_version": artifact.version,
        }
    
    # ========================================================================
    # LLM 辅助分析接口
    # ========================================================================
    
    def get_analysis_context(self) -> str:
        """获取用于 LLM 分析的上下文"""
        chars_info = []
        for char in sorted(
            self.state.characters.values(),
            key=lambda c: c.appearance_count,
            reverse=True
        )[:20]:
            info = f"- {char.name}"
            if char.aliases:
                info += f" (别名: {', '.join(char.aliases)})"
            info += f": 出场{char.appearance_count}次, 对白{char.dialogue_count}条"
            if char.species:
                info += f", 种族:{char.species}"
            chars_info.append(info)
        
        return "\n".join(chars_info)
    
    def update_character_from_llm(self, char_id: str, updates: Dict[str, Any]):
        """
        使用 LLM 分析结果更新角色信息
        
        Args:
            char_id: 角色ID
            updates: 更新内容
        """
        char = self.state.characters.get(char_id)
        if not char:
            return
        
        # 更新各字段
        if "gender" in updates:
            char.gender = updates["gender"]
        if "species" in updates:
            char.species = updates["species"]
        if "affiliation" in updates:
            char.affiliation = updates["affiliation"]
        if "title" in updates:
            char.title = updates["title"]
        if "appearance" in updates:
            char.appearance = updates["appearance"]
        if "personality" in updates:
            if isinstance(updates["personality"], list):
                char.personality = updates["personality"]
            else:
                char.personality = [updates["personality"]]
        if "abilities" in updates:
            if isinstance(updates["abilities"], list):
                char.abilities = updates["abilities"]
            else:
                char.abilities = [updates["abilities"]]
        if "background" in updates:
            char.background = updates["background"]
        if "character_arc" in updates:
            char.character_arc = updates["character_arc"]
        if "character_type" in updates:
            try:
                char.character_type = CharacterType(updates["character_type"])
            except ValueError:
                pass
    
    def add_relationship_from_llm(
        self,
        from_name: str,
        to_name: str,
        relation_type: str,
        description: str = "",
        is_mutual: bool = False
    ):
        """
        从 LLM 分析添加关系
        
        Args:
            from_name: 关系发起者
            to_name: 关系对象
            relation_type: 关系类型
            description: 关系描述
            is_mutual: 是否双向
        """
        from_char = self.state.get_character_by_name(from_name)
        to_char = self.state.get_character_by_name(to_name)
        
        if not from_char or not to_char:
            return
        
        try:
            rel_type = RelationType(relation_type)
        except ValueError:
            rel_type = RelationType.ACQUAINTANCE
        
        self.state.add_relationship(Relationship(
            from_character=from_char.id,
            to_character=to_char.id,
            relation_type=rel_type,
            description=description,
            is_mutual=is_mutual,
        ))
