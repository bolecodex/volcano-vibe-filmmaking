# -*- coding: utf-8 -*-
"""
小说有声书合成脚本

将小说文本转换为有旁白和对话的有声书。
使用豆包语音合成 2.0 API。
"""

import os
import json
import uuid
import base64
import time
import subprocess
import tempfile
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass

import httpx

# 配置
from .config import DOUBAO_TTS_APP_ID, DOUBAO_TTS_ACCESS_TOKEN

# API 配置
API_URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"


@dataclass
class DialogueLine:
    """对话/旁白条目"""
    speaker: str           # 角色名称或 "旁白"
    voice: str             # 豆包音色ID
    text: str              # 要合成的文本
    instruction: str = ""  # 情感/语气指令
    scene: str = ""        # 当前场景描写
    psychology: str = ""   # 角色心理状态


# 音色配置 - 全部使用 2.0 支持的音色（uranus/saturn 系列）
# loudness_rate: 音量调节，取值 [-50, 100]，0=正常，100=2倍，-50=0.5倍
VOICE_CONFIG = {
    "旁白": {
        "voice": "zh_female_vv_uranus_bigtts",  # Vivi 2.0 - 温柔知性女声，适合旁白
        "resource_id": "seed-tts-2.0",
        "loudness_rate": 5,  # 旁白基准音量
        "default_instruction": "旁白，语调平稳，娓娓道来，有代入感",
    },
    "容辞": {
        "voice": "zh_female_vv_uranus_bigtts",  # Vivi 2.0 - 温柔知性女声
        "resource_id": "seed-tts-2.0",
        "loudness_rate": 5,  # 与旁白相同
        "default_instruction": "成熟女性，温柔但带着隐忍的伤感",
    },
    "封庭深": {
        "voice": "zh_male_m191_uranus_bigtts",  # 云舟 2.0 - 成熟男声
        "resource_id": "seed-tts-2.0",
        "loudness_rate": 10,  # 男声可能需要稍微提高
        "default_instruction": "成熟男性，语气冷淡疏离",
    },
    "封景心": {
        "voice": "zh_female_xiaohe_uranus_bigtts",  # 小何 2.0 - 可调整为小女孩语气
        "resource_id": "seed-tts-2.0",
        "loudness_rate": 8,  # 小女孩声音可能偏小
        "default_instruction": "小女孩，天真可爱，声音稚嫩活泼",
    },
    "刘婶": {
        "voice": "zh_female_xiaohe_uranus_bigtts",  # 小何 2.0 - 中年女性
        "resource_id": "seed-tts-2.0",
        "loudness_rate": 5,
        "default_instruction": "中年女性保姆，语气亲切朴实",
    },
    "林芜": {
        "voice": "zh_female_vv_uranus_bigtts",  # Vivi 2.0 - 魅力女声
        "resource_id": "seed-tts-2.0",
        "loudness_rate": 5,
        "default_instruction": "年轻女性，语气亲昵撒娇",
    },
}

# 默认音量
DEFAULT_LOUDNESS_RATE = 5

# 故事背景
STORY_BACKGROUND = """这是一段虐心言情小说。女主容辞在自己生日当天，满心期待地飞到A国与丈夫封庭深、女儿封景心团聚，却发现丈夫冷漠如常，女儿更亲近第三者林芜，没有人记得她的生日。心如刀绞之下，她决定结束这段七年的婚姻。"""


# 完整剧本
NOVEL_SCRIPT: List[DialogueLine] = [
    # 第一部分：抵达机场
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞抵达A国机场时，已经晚上九点多了。今天是她生日。",
        instruction="旁白，语调平稳，开场介绍",
        scene="机场，夜晚",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="她打开手机时，收到了一堆生日祝福。都是同事和朋友发过来的。封庭深这边却一点消息都没有。容辞笑容淡了下来。",
        instruction="旁白，语调微微沉重，暗示失落",
        scene="机场，容辞看手机",
        psychology="期待落空的失落",
    ),
    
    # 第二部分：回到别墅
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="到别墅时，已经晚上十点多了。",
        instruction="旁白，简短过渡",
        scene="别墅门口，深夜",
    ),
    DialogueLine(
        speaker="刘婶",
        voice=VOICE_CONFIG["刘婶"]["voice"],
        text="太太，您……您怎么来了？",
        instruction="语气惊讶，没想到太太会突然出现",
        scene="刘婶看到容辞进门",
        psychology="没想到太太会突然回来",
    ),
    DialogueLine(
        speaker="容辞",
        voice=VOICE_CONFIG["容辞"]["voice"],
        text="庭深和心心呢？",
        instruction="语气平静，带着期待",
        scene="容辞拖着行李箱刚进门",
        psychology="今天是她生日，特意赶来想和家人团聚",
    ),
    DialogueLine(
        speaker="刘婶",
        voice=VOICE_CONFIG["刘婶"]["voice"],
        text="先生还没回来，小姐在房间里玩呢。",
        instruction="语气如实回答，略带小心",
        scene="刘婶接过行李",
    ),
    
    # 第三部分：见到女儿
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞把行李递给她，上楼时发现女儿穿着小睡衣，正专心的坐在小桌子前，不知在捣鼓什么，非常认真，连有人进房间都没注意到。",
        instruction="旁白，描述场景，语调温柔",
        scene="女儿的房间",
    ),
    DialogueLine(
        speaker="容辞",
        voice=VOICE_CONFIG["容辞"]["voice"],
        text="心心？",
        instruction="语气温柔，带着想念",
        scene="容辞轻声呼唤女儿",
        psychology="两个月没见女儿，非常想念",
    ),
    DialogueLine(
        speaker="封景心",
        voice=VOICE_CONFIG["封景心"]["voice"],
        text="妈妈！",
        instruction="开心惊喜，声音稚嫩活泼",
        scene="封景心扭头看到妈妈",
        psychology="看到妈妈很开心",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="接着，又转回去捣鼓手上的事情了。",
        instruction="旁白，平淡叙述",
        scene="女儿继续做手工",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞过去把人抱进了怀里，刚亲了下，就被推开了。",
        instruction="旁白，语调微微失落",
        scene="容辞抱女儿",
    ),
    DialogueLine(
        speaker="封景心",
        voice=VOICE_CONFIG["封景心"]["voice"],
        text="妈妈，我还在忙呢。",
        instruction="小女孩撒娇抱怨的语气，专心做事",
        scene="封景心推开妈妈",
        psychology="专心做手工，不想被打扰",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞已经两个月没见女儿了，很是想念，怎么亲都不够，也很想跟女儿说说话。见她这么专心，也不想扫她的兴。",
        instruction="旁白，语调温柔理解",
        scene="容辞看着女儿",
        psychology="想念女儿，但尊重她",
    ),
    DialogueLine(
        speaker="容辞",
        voice=VOICE_CONFIG["容辞"]["voice"],
        text="心心在做贝壳项链吗？",
        instruction="语气温柔好奇，配合女儿",
        scene="容辞凑过去看",
    ),
    DialogueLine(
        speaker="封景心",
        voice=VOICE_CONFIG["封景心"]["voice"],
        text="嗯！还有一个星期就是芜芜阿姨的生日了，这是我和爸爸给芜芜阿姨准备的生日礼物！这些贝壳都是我和爸爸精心用工具打磨过的，是不是很漂亮？",
        instruction="兴奋自豪，滔滔不绝介绍，声音欢快",
        scene="封景心展示贝壳项链",
        psychology="为给芜芜阿姨准备礼物而自豪",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞喉咙一哽，还没来得及说话，又听到女儿背对着她开心的说。",
        instruction="旁白，语调沉重，心痛",
        scene="容辞听到芜芜阿姨",
        psychology="今天是自己的生日，女儿却在为别的女人准备礼物",
    ),
    DialogueLine(
        speaker="封景心",
        voice=VOICE_CONFIG["封景心"]["voice"],
        text="爸爸还给芜芜阿姨定制了其他礼物呢，明天——",
        instruction="继续兴奋地说，天真不知",
        scene="封景心继续介绍",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞心口一窒，再也没忍住。",
        instruction="旁白，语调哽咽",
        scene="容辞内心崩塌",
        psychology="心如刀绞",
    ),
    DialogueLine(
        speaker="容辞",
        voice=VOICE_CONFIG["容辞"]["voice"],
        text="心心……记得妈妈的生日吗？",
        instruction="语气哽咽，小心翼翼地问，声音颤抖",
        scene="容辞打断女儿的话",
        psychology="今天是她自己的生日，却没人记得",
    ),
    DialogueLine(
        speaker="封景心",
        voice=VOICE_CONFIG["封景心"]["voice"],
        text="啊？什么？",
        instruction="疑惑的语气，没听清",
        scene="封景心抬头",
    ),
    DialogueLine(
        speaker="封景心",
        voice=VOICE_CONFIG["封景心"]["voice"],
        text="妈妈你别跟我说话，珠子顺序都乱了——",
        instruction="抱怨的小女孩语气，专心手工被打扰",
        scene="封景心低头继续做手工",
        psychology="专注于手工，不耐烦被打扰",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞放开了抱着她的手，没再说话。她站了很久，见女儿没抬头看她一眼，容辞抿着唇，最后不发一言的离开了房间。",
        instruction="旁白，语调悲伤压抑",
        scene="容辞默默离开",
        psychology="心碎",
    ),
    
    # 第四部分：与刘婶对话
    DialogueLine(
        speaker="刘婶",
        voice=VOICE_CONFIG["刘婶"]["voice"],
        text="太太，刚才我给先生打了电话，先生说他今天晚上有事，让您先休息。",
        instruction="语气小心，如实转达",
        scene="刘婶看到容辞下楼",
    ),
    DialogueLine(
        speaker="容辞",
        voice=VOICE_CONFIG["容辞"]["voice"],
        text="我知道了。",
        instruction="语气平淡，压抑情绪",
        scene="容辞点头",
        psychology="习惯了丈夫的冷漠",
    ),
    
    # 第五部分：给封庭深打电话
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞应了一声，想起女儿刚才的话，顿了下，给封庭深拨了个电话过去。那边过了好一会才接起电话，声音却很淡。",
        instruction="旁白，语调平缓叙述",
        scene="容辞拿起手机",
    ),
    DialogueLine(
        speaker="封庭深",
        voice=VOICE_CONFIG["封庭深"]["voice"],
        text="我还有事，明天再——",
        instruction="语气冷淡不耐烦，急于挂电话",
        scene="封庭深在外面接电话",
        psychology="不想和妻子多说话",
    ),
    DialogueLine(
        speaker="林芜",
        voice=VOICE_CONFIG["林芜"]["voice"],
        text="庭深，这么晚了，谁啊？",
        instruction="语气亲昵撒娇，带着询问",
        scene="林芜在封庭深身边",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞攥紧了手机。",
        instruction="旁白，语调紧绷",
        scene="容辞听到林芜的声音",
        psychology="心如刀绞",
    ),
    DialogueLine(
        speaker="封庭深",
        voice=VOICE_CONFIG["封庭深"]["voice"],
        text="没什么。",
        instruction="语气敷衍，对林芜说的",
        scene="封庭深对林芜说",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="不等容辞说话，封庭深那边就已经挂了电话。",
        instruction="旁白，语调沉重",
        scene="电话被挂断",
    ),
    
    # 第六部分：容辞的内心
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="他们夫妻已经两三个月没见过面了，她好不容易过来了A国一趟，他不赶回家里见她一面就算了，就是一通电话，他都没耐心听她说完……",
        instruction="旁白，语调悲凉，内心独白",
        scene="容辞内心",
        psychology="失望心寒",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="结婚这么多年了，他对她一直都是这样，冷淡，疏离，不耐烦。她其实已经习惯了。",
        instruction="旁白，语调麻木",
        scene="容辞回忆",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="如果是过去，她肯定会再给他打个电话过去，耐心的问他在哪，能不能回来一趟。今天可能是太累了，她忽然提不起兴致这么做了。",
        instruction="旁白，语调疲惫",
        scene="容辞放下手机",
        psychology="心灰意冷",
    ),
    
    # 第七部分：第二天
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="第二天醒来，想了想，还是给封庭深打了个电话过去。A国这边和国内有十七八个小时的时差，在A国，今天才是她的生日。",
        instruction="旁白，语调平缓",
        scene="第二天早上",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="她这次过来A国，除了特别想见女儿和封庭深之外，就是希望他们一家三口，能在这个特殊的日子，好好在一起吃个饭。这是她今年的生日愿望。",
        instruction="旁白，语调带着期待和心酸",
        scene="容辞的心愿",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="封庭深那边没有接电话。很久之后，才发了一条消息过来。",
        instruction="旁白，语调失落",
        scene="等待回复",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="封庭深发消息说：有事？",
        instruction="旁白，转述消息，语气冷淡",
        scene="手机消息",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞回复说：中午有时间吗？带上心心，我们仨一起吃个饭？",
        instruction="旁白，转述消息，语气带着小心翼翼的期待",
        scene="容辞回复",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="封庭深回复：知道了，地址定好了告诉我。",
        instruction="旁白，转述消息，语气平淡",
        scene="封庭深回复",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="之后，封庭深就一点消息都没有了。他没有想起今天是她的生日。容辞虽然有了心理准备，但心底还是忍不住失落。",
        instruction="旁白，语调悲伤",
        scene="容辞放下手机",
        psychology="失落",
    ),
    
    # 第八部分：听到女儿的话
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="洗漱完，准备下楼时，听到楼下传来了女儿和刘婶的声音。",
        instruction="旁白，平缓过渡",
        scene="楼梯上",
    ),
    DialogueLine(
        speaker="刘婶",
        voice=VOICE_CONFIG["刘婶"]["voice"],
        text="太太过来，小姐不开心吗？",
        instruction="语气小心询问",
        scene="刘婶和封景心在楼下说话",
    ),
    DialogueLine(
        speaker="封景心",
        voice=VOICE_CONFIG["封景心"]["voice"],
        text="我跟爸爸已经答应了明天陪芜芜阿姨去海边玩了，妈妈忽然过来，要是跟着我们一起去的话，我们会很尴尬的啊。",
        instruction="小女孩抱怨的语气，天真直白",
        scene="封景心和刘婶说话",
        psychology="担心妈妈会打扰她们的计划",
    ),
    DialogueLine(
        speaker="封景心",
        voice=VOICE_CONFIG["封景心"]["voice"],
        text="而且妈妈太坏了，总是凶芜芜阿姨——",
        instruction="小女孩委屈的语气",
        scene="封景心继续说",
    ),
    DialogueLine(
        speaker="刘婶",
        voice=VOICE_CONFIG["刘婶"]["voice"],
        text="小姐，太太才是你妈妈，这话你可不能说，会伤太太的心的知道吗？",
        instruction="语气劝解，有些着急",
        scene="刘婶试图制止",
    ),
    DialogueLine(
        speaker="封景心",
        voice=VOICE_CONFIG["封景心"]["voice"],
        text="我知道，可我和爸爸都更喜欢芜芜阿姨啊，我不能让芜芜阿姨做我妈妈吗？",
        instruction="小女孩天真无邪的语气，不知道自己说了什么",
        scene="封景心说出这句话",
        psychology="单纯地表达喜好，不懂这话的杀伤力",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="刘婶说了什么，容辞已经听不清了。",
        instruction="旁白，语调哽咽",
        scene="容辞站在楼梯上",
        psychology="心如刀绞",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="女儿是她一手带大的，这两年他们父女相处多了，女儿反而更粘封庭深，去年封庭深过来A国开拓市场，女儿怎么也要跟着过来。",
        instruction="旁白，语调悲伤",
        scene="容辞回忆",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="她舍不得，自然是希望女儿能留在自己身边的。但她更舍不得女儿伤心，就同意了。没想到……",
        instruction="旁白，语调哽咽，欲言又止",
        scene="容辞回忆当初的决定",
        psychology="后悔",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞像是被定住了一般，站在了原地，脸色刷白，半晌没动。",
        instruction="旁白，语调沉重",
        scene="容辞站在楼梯上",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="她这次推掉工作过来A国，也是想多花些时间陪陪女儿。现在看来，恐怕是没有这个必要了。",
        instruction="旁白，语调心寒",
        scene="容辞的决定",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞回了房间，把从国内带过来的礼物，重新放回了行李箱里。",
        instruction="旁白，语调平静但悲伤",
        scene="容辞收拾行李",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="一会后，刘婶打电话回来，说她带孩子出去玩了，让她有事就联系她。",
        instruction="旁白，简短叙述",
        scene="刘婶的电话",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞坐在床上，内心空虚惘然。她抛下工作特意赶过来，结果却没人真的需要她。她的到来，简直就像一场笑话。",
        instruction="旁白，语调悲凉",
        scene="容辞独自坐在房间里",
        psychology="空虚绝望",
    ),
    
    # 第九部分：出门
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="许久之后，她出了门。漫无目的的在这个陌生又熟悉的国度游荡。",
        instruction="旁白，语调迷茫",
        scene="容辞独自出门",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="接近中午，才想起，她约了封庭深中午一起吃饭。",
        instruction="旁白，平缓叙述",
        scene="容辞想起约定",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="想起早上听到的话，正当她犹豫着要不要回家接上女儿一起时，忽然收到了封庭深发过来的信息：中午有事，午餐取消。",
        instruction="旁白，语调失落",
        scene="容辞看手机",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞看着，没有一丝惊讶。因为她已经习惯了。",
        instruction="旁白，语调麻木",
        scene="容辞看着消息",
        psychology="麻木",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="在封庭深心里不管是公事还是朋友聚会……反正什么都比她这个妻子重要。跟她约好的安排，他总是随心所欲说取消就取消。从来没考虑过她的感受。",
        instruction="旁白，语调悲凉，内心独白",
        scene="容辞内心",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="失落吗？以前或许会。现在她已经麻木，感觉不到了。容辞更迷惘了。",
        instruction="旁白，语调疲惫",
        scene="容辞迷茫",
    ),
    
    # 第十部分：餐厅
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="她兴冲冲的过来，不管是在丈夫这，还是女儿那，她得到的都是冷遇。不知不觉的，忽然就把车开到了她之前和封庭深来过很多次餐厅。",
        instruction="旁白，语调迷茫",
        scene="容辞开车到餐厅",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="她刚要进去，就看到封庭深，林芜，还有封景心三人都在餐厅里。",
        instruction="旁白，语调紧绷",
        scene="容辞看到餐厅里的场景",
        psychology="心如刀绞",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="林芜亲昵的和女儿坐在同一侧。她一边跟封庭深说话，一边逗着女儿。女儿开心的晃着双腿，跟林芜闹成一团，凑过去吃林芜咬过的糕点。",
        instruction="旁白，语调描述，暗含心痛",
        scene="餐厅内的场景",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="封庭深则笑着给她们俩夹菜，目光却始终落在对面的林芜身上，似乎眼里只容得下她一人。",
        instruction="旁白，语调沉重",
        scene="封庭深看着林芜",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="这就是封庭深说的有事。这也是她十月怀胎，耗掉半条命生下的女儿。",
        instruction="旁白，语调悲愤",
        scene="容辞内心",
        psychology="心碎",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="容辞笑了。她站在原地看着。半晌后，她收回视线，转身离开。",
        instruction="旁白，语调平静但悲伤",
        scene="容辞转身离开",
        psychology="心死",
    ),
    
    # 第十一部分：离婚协议
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="回到别墅，容辞准备了一份离婚协议。",
        instruction="旁白，语调坚定",
        scene="别墅，书房",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="他是她少女时期的梦想，他却从来都看不到她。若非那夜的意外和老爷子的压力，他根本不会娶她。",
        instruction="旁白，语调回忆，悲伤",
        scene="容辞回忆过去",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="过去她天真的以为，只要她努力，就一定能有被他看到的一天。事实却狠狠的甩了她一记耳光。",
        instruction="旁白，语调苦涩",
        scene="容辞内心",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="快七年了。她该清醒了。",
        instruction="旁白，语调坚定",
        scene="容辞下定决心",
    ),
    DialogueLine(
        speaker="旁白",
        voice=VOICE_CONFIG["旁白"]["voice"],
        text="把离婚协议放信封里，交代刘婶交给封庭深后，容辞拖着行李箱上了车，吩咐司机：",
        instruction="旁白，语调平静",
        scene="容辞准备离开",
    ),
    DialogueLine(
        speaker="容辞",
        voice=VOICE_CONFIG["容辞"]["voice"],
        text="去机场。",
        instruction="语气平静坚定，不带感情",
        scene="容辞对司机说",
        psychology="心死如灰，决定离开",
    ),
]


def build_context(line: DialogueLine, history: List[Dict], story_background: str) -> str:
    """构建上下文信息"""
    parts = [story_background]
    
    if line.scene:
        parts.append(f"当前场景：{line.scene}")
    
    if line.psychology:
        parts.append(f"角色心理：{line.psychology}")
    
    instruction = line.instruction or VOICE_CONFIG.get(line.speaker, {}).get("default_instruction", "")
    parts.append(f"说话的是{line.speaker}，要求：{instruction}")
    
    # 添加对话历史（最近3-4句）
    if history:
        recent = history[-4:]
        hist_lines = []
        for h in recent:
            text_preview = h['text'][:20] + '...' if len(h['text']) > 20 else h['text']
            hist_lines.append(f"{h['speaker']}说：{text_preview}")
        parts.append(f"前文对话：{'；'.join(hist_lines)}")
    
    return '。'.join(parts)


def synthesize_line(
    line: DialogueLine,
    context: str,
    app_id: str,
    access_token: str,
    sample_rate: int = 24000,
) -> Optional[bytes]:
    """合成单句语音"""
    # 获取角色配置
    speaker_config = VOICE_CONFIG.get(line.speaker, {})
    resource_id = speaker_config.get("resource_id", "seed-tts-2.0")
    loudness_rate = speaker_config.get("loudness_rate", DEFAULT_LOUDNESS_RATE)
    
    headers = {
        'Content-Type': 'application/json',
        'X-Api-App-Id': app_id,
        'X-Api-Access-Key': access_token,
        'X-Api-Resource-Id': resource_id,  # 根据音色使用对应的资源
        'X-Api-Request-Id': str(uuid.uuid4()),
    }
    
    payload = {
        'user': {'uid': 'novel_audiobook'},
        'req_params': {
            'text': line.text,
            'speaker': line.voice,
            'audio_params': {
                'format': 'pcm',
                'sample_rate': sample_rate,
                'speech_rate': 0,
                'loudness_rate': loudness_rate,  # 使用角色配置的音量
            },
            'additions': json.dumps({
                'mute_cut_threshold': '400',
                'mute_cut_remain_ms': '50',
            }),
            'context_texts': [context],
        },
    }
    
    try:
        with httpx.Client(timeout=120) as client:
            with client.stream('POST', API_URL, headers=headers, json=payload) as response:
                if response.status_code != 200:
                    error_text = response.read().decode('utf-8', errors='ignore')
                    print(f"  ✗ HTTP错误 {response.status_code}: {error_text[:100]}")
                    return None
                
                chunks = []
                for resp_line in response.iter_lines():
                    if not resp_line:
                        continue
                    try:
                        data = json.loads(resp_line)
                        if data.get('code') == 20000000:
                            break
                        if data.get('code', 0) != 0:
                            print(f"  ✗ API错误: {data.get('message')}")
                            return None
                        if data.get('data'):
                            chunks.append(base64.b64decode(data['data']))
                    except json.JSONDecodeError:
                        continue
                
                if chunks:
                    return b''.join(chunks)
                return None
                
    except Exception as e:
        print(f"  ✗ 请求异常: {e}")
        return None


def pcm_to_wav(pcm_data: bytes, sample_rate: int = 24000) -> Optional[str]:
    """将 PCM 数据转换为 WAV 文件"""
    temp_pcm = tempfile.NamedTemporaryFile(suffix='.pcm', delete=False)
    temp_pcm.write(pcm_data)
    temp_pcm.close()
    
    temp_wav = tempfile.NamedTemporaryFile(suffix='.wav', delete=False)
    temp_wav.close()
    
    try:
        result = subprocess.run([
            'ffmpeg', '-y',
            '-f', 's16le',
            '-ar', str(sample_rate),
            '-ac', '1',
            '-i', temp_pcm.name,
            temp_wav.name
        ], capture_output=True, timeout=30)
        
        Path(temp_pcm.name).unlink(missing_ok=True)
        
        if result.returncode == 0:
            return temp_wav.name
        else:
            print(f"  ✗ FFmpeg转换失败: {result.stderr.decode()[:100]}")
            return None
    except Exception as e:
        print(f"  ✗ 转换异常: {e}")
        return None


def merge_wav_files(wav_files: List[str], output_path: str) -> bool:
    """合并多个 WAV 文件"""
    list_file = tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False)
    for path in wav_files:
        list_file.write(f"file '{path}'\n")
    list_file.close()
    
    try:
        result = subprocess.run([
            'ffmpeg', '-y',
            '-f', 'concat',
            '-safe', '0',
            '-i', list_file.name,
            '-c', 'copy',
            str(output_path)
        ], capture_output=True, timeout=120)
        
        Path(list_file.name).unlink(missing_ok=True)
        for path in wav_files:
            Path(path).unlink(missing_ok=True)
        
        return result.returncode == 0
    except Exception as e:
        print(f"  ✗ 合并异常: {e}")
        return False


def normalize_audio_loudness(input_path: str, output_path: str = None, target_lufs: float = -16.0) -> bool:
    """
    使用 FFmpeg 进行响度标准化 (EBU R128)
    
    Args:
        input_path: 输入音频文件路径
        output_path: 输出文件路径，默认覆盖原文件
        target_lufs: 目标响度 (LUFS)，默认 -16 LUFS（适合播客/有声书）
    
    Returns:
        是否成功
    """
    if output_path is None:
        # 先输出到临时文件，然后替换原文件
        temp_output = tempfile.NamedTemporaryFile(suffix='.wav', delete=False)
        temp_output.close()
        output_path = temp_output.name
        replace_original = True
    else:
        replace_original = False
    
    try:
        # 使用 loudnorm 滤镜进行响度标准化
        # I: integrated loudness (目标 LUFS)
        # TP: true peak (防止削波)
        # LRA: loudness range (动态范围)
        result = subprocess.run([
            'ffmpeg', '-y',
            '-i', input_path,
            '-af', f'loudnorm=I={target_lufs}:TP=-1.5:LRA=11',
            '-ar', '24000',
            '-ac', '1',
            output_path
        ], capture_output=True, timeout=300)
        
        if result.returncode != 0:
            print(f"  ✗ 响度标准化失败: {result.stderr.decode()[:200]}")
            return False
        
        if replace_original:
            # 替换原文件
            import shutil
            shutil.move(output_path, input_path)
        
        return True
        
    except Exception as e:
        print(f"  ✗ 响度标准化异常: {e}")
        return False


def synthesize_novel(
    script: List[DialogueLine] = None,
    output_path: str = None,
    app_id: str = None,
    access_token: str = None,
) -> Optional[str]:
    """
    合成完整有声小说
    
    Args:
        script: 剧本列表，默认使用内置剧本
        output_path: 输出文件路径
        app_id: 豆包 APP ID
        access_token: 豆包访问令牌
    
    Returns:
        生成的音频文件路径
    """
    if script is None:
        script = NOVEL_SCRIPT
    
    if output_path is None:
        output_dir = Path(__file__).parent / "output"
        output_dir.mkdir(exist_ok=True)
        output_path = str(output_dir / "novel_audiobook.wav")
    
    app_id = app_id or DOUBAO_TTS_APP_ID or os.getenv("DOUBAO_TTS_APP_ID", "")
    access_token = access_token or DOUBAO_TTS_ACCESS_TOKEN or os.getenv("DOUBAO_TTS_ACCESS_TOKEN", "")
    
    if not app_id or not access_token:
        print("✗ 错误：未设置 APP_ID 或 ACCESS_TOKEN")
        return None
    
    print("=" * 60)
    print("[TTS] 开始合成有声小说")
    print(f"   共 {len(script)} 段")
    print("=" * 60)
    
    history = []
    wav_files = []
    success_count = 0
    
    for i, line in enumerate(script):
        print(f"\n[{i+1}/{len(script)}] {line.speaker}: {line.text[:30]}...")
        
        # 构建上下文
        context = build_context(line, history, STORY_BACKGROUND)
        
        # 合成语音
        pcm_data = synthesize_line(line, context, app_id, access_token)
        
        if pcm_data:
            # 转换为 WAV
            wav_path = pcm_to_wav(pcm_data)
            if wav_path:
                wav_files.append(wav_path)
                success_count += 1
                print(f"  [v] 成功")
            else:
                print(f"  ✗ WAV转换失败")
        else:
            print(f"  ✗ 合成失败")
        
        # 更新历史
        history.append({
            'speaker': line.speaker,
            'text': line.text,
        })
        
        # 避免请求过快
        time.sleep(0.3)
    
    print("\n" + "=" * 60)
    print(f"[v] 合成完成: {success_count}/{len(script)} 段成功")
    
    if not wav_files:
        print("✗ 没有成功合成的音频片段")
        return None
    
    # 合并音频
    print(f"\n[TTS] 正在合并 {len(wav_files)} 个音频片段...")
    
    if not merge_wav_files(wav_files, output_path):
        print("✗ 音频合并失败")
        return None
    
    # 响度标准化
    print("[TTS] 正在进行响度标准化 (EBU R128)...")
    if normalize_audio_loudness(output_path, target_lufs=-16.0):
        print("[v] 响度标准化完成")
    else:
        print("[WARN] 响度标准化失败，使用原始音频")
    
    print(f"\n[v] 有声小说已保存: {output_path}")
    return output_path


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="小说有声书合成")
    parser.add_argument("-o", "--output", help="输出文件路径")
    parser.add_argument("--app-id", help="豆包 APP ID")
    parser.add_argument("--access-token", help="豆包访问令牌")
    args = parser.parse_args()
    
    result = synthesize_novel(
        output_path=args.output,
        app_id=args.app_id,
        access_token=args.access_token,
    )
    
    if result:
        print(f"\n[OK] 完成！音频文件: {result}")
    else:
        print("\n✗ 合成失败")
        exit(1)


if __name__ == "__main__":
    main()
