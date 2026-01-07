# -*- coding: utf-8 -*-
"""
🔢 枚举类型定义
"""

from enum import Enum


class TimeOfDay(Enum):
    """时间段"""
    DAWN = "dawn"           # 黎明
    MORNING = "morning"     # 上午
    NOON = "noon"           # 中午
    AFTERNOON = "afternoon" # 下午
    DUSK = "dusk"           # 黄昏
    NIGHT = "night"         # 夜晚


class ShotType(Enum):
    """镜头类型"""
    EXTREME_WIDE = "extreme_wide"     # 大远景
    WIDE = "wide"                     # 远景
    FULL = "full"                     # 全景
    MEDIUM = "medium"                 # 中景
    MEDIUM_CLOSE = "medium_close"     # 中近景
    CLOSE_UP = "close_up"             # 特写
    EXTREME_CLOSE = "extreme_close"   # 大特写
    INSERT = "insert"                 # 插入镜头
    POV = "pov"                       # 主观视角


class CameraAngle(Enum):
    """相机角度"""
    EYE_LEVEL = "eye_level"       # 平视
    HIGH_ANGLE = "high_angle"     # 俯视
    LOW_ANGLE = "low_angle"       # 仰视
    DUTCH_ANGLE = "dutch_angle"   # 倾斜
    BIRD_EYE = "bird_eye"         # 鸟瞰
    WORM_EYE = "worm_eye"         # 虫视


class CameraMovement(Enum):
    """相机运动"""
    STATIC = "static"         # 静止
    PAN = "pan"               # 摇镜
    TILT = "tilt"             # 俯仰
    ZOOM_IN = "zoom_in"       # 推镜
    ZOOM_OUT = "zoom_out"     # 拉镜
    DOLLY = "dolly"           # 推轨
    TRACKING = "tracking"     # 跟踪
    CRANE = "crane"           # 升降
    HANDHELD = "handheld"     # 手持


class DialogueType(Enum):
    """对话类型"""
    NARRATION = "narration"   # 旁白
    INNER = "inner"           # 内心独白
    DIALOGUE = "dialogue"     # 对话


class TransitionType(Enum):
    """场景转换类型"""
    SCENE_START = "scene_start"       # 场景开始
    TIME_JUMP = "time_jump"           # 时间跳跃
    LOCATION_CHANGE = "location_change"   # 地点变化
    POV_SWITCH = "pov_switch"         # 视角切换
    ATMOSPHERE_CHANGE = "atmosphere_change"  # 氛围突变

