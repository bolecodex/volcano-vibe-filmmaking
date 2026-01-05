# -*- coding: utf-8 -*-
"""
🔧 工具函数

提供草稿操作所需的加密解密、OSS 上传等功能
"""

import os
import uuid
import base64
import hashlib
from typing import Optional
from datetime import datetime
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

import httpx
import oss2


# ============================================================================
# 加密配置
# ============================================================================

AES_KEY = b'12345678901234567890123456789012'  # 32 字节密钥
AES_IV = b'1234567890123456'  # 16 字节初始化向量


# ============================================================================
# OSS 配置
# ============================================================================

OSS_CONFIG = {
    "region": "oss-cn-shanghai",
    "access_key_id": "REDACTED_ALIBABA_ACCESS_KEY_ID",
    "access_key_secret": "REDACTED_ALIBABA_ACCESS_KEY_SECRET",
    "bucket": "video-snot-12220",
    "endpoint": "https://oss-cn-shanghai.aliyuncs.com",
}


# ============================================================================
# 加密解密函数
# ============================================================================

def pad_pkcs7(data: bytes, block_size: int = 16) -> bytes:
    """PKCS7 填充"""
    padding_len = block_size - (len(data) % block_size)
    return data + bytes([padding_len] * padding_len)


def unpad_pkcs7(data: bytes) -> bytes:
    """移除 PKCS7 填充"""
    padding_len = data[-1]
    return data[:-padding_len]


def encrypt_and_encode(data: str) -> str:
    """
    使用 AES-256-CBC 加密并进行 Base64 编码
    
    Args:
        data: 要加密的数据
        
    Returns:
        加密并编码后的字符串
    """
    cipher = Cipher(algorithms.AES(AES_KEY), modes.CBC(AES_IV), backend=default_backend())
    encryptor = cipher.encryptor()
    
    padded_data = pad_pkcs7(data.encode('utf-8'))
    encrypted = encryptor.update(padded_data) + encryptor.finalize()
    
    return base64.b64encode(encrypted).decode('utf-8')


def decode_and_decrypt(encoded_data: str) -> str:
    """
    解码 Base64 后使用 AES-256-CBC 解密
    
    Args:
        encoded_data: 加密并编码后的字符串
        
    Returns:
        解密后的原始数据
    """
    cipher = Cipher(algorithms.AES(AES_KEY), modes.CBC(AES_IV), backend=default_backend())
    decryptor = cipher.decryptor()
    
    encrypted = base64.b64decode(encoded_data)
    decrypted = decryptor.update(encrypted) + decryptor.finalize()
    
    return unpad_pkcs7(decrypted).decode('utf-8')


# ============================================================================
# OSS 操作函数
# ============================================================================

def get_oss_bucket():
    """获取 OSS Bucket 实例"""
    auth = oss2.Auth(OSS_CONFIG["access_key_id"], OSS_CONFIG["access_key_secret"])
    bucket = oss2.Bucket(auth, OSS_CONFIG["endpoint"], OSS_CONFIG["bucket"])
    return bucket


def save_draft_to_oss(draft_content: str, draft_url: Optional[str] = None) -> dict:
    """
    保存草稿内容到 OSS
    
    Args:
        draft_content: 加密后的草稿内容
        draft_url: 现有草稿 URL（可选，用于更新）
        
    Returns:
        包含 draft_url 的结果字典
    """
    bucket = get_oss_bucket()
    
    if draft_url:
        # 更新现有草稿
        file_name = draft_url.replace('https://video-snot-12220.oss-cn-shanghai.aliyuncs.com/', '')
        if file_name.startswith('/'):
            file_name = file_name[1:]
    else:
        # 创建新草稿
        draft_id = str(uuid.uuid4())
        current_date = datetime.now().strftime('%Y-%m-%d')
        file_name = f"{current_date}/draft/{draft_id}.json"
    
    # 上传到 OSS
    bucket.put_object(file_name, draft_content.encode('utf-8'))
    
    # 构建 URL
    oss_url = f"https://video-snot-12220.oss-cn-shanghai.aliyuncs.com/{file_name}"
    draft_url = f"https://ts.fyshark.com/#/cozeToJianyin?drafId={oss_url}"
    
    return {
        "success": True,
        "draft_url": draft_url,
        "oss_url": oss_url,
    }


def fetch_draft_content(draft_url: str) -> str:
    """
    从 OSS 获取草稿内容
    
    Args:
        draft_url: 草稿 URL
        
    Returns:
        加密的草稿内容
    """
    # 提取 OSS URL
    if "drafId=" in draft_url:
        oss_url = draft_url.split("drafId=")[1]
    else:
        oss_url = draft_url
    
    # 添加时间戳防止缓存
    fetch_url = f"{oss_url}?time={datetime.now().timestamp()}"
    
    response = httpx.get(fetch_url, timeout=30)
    response.raise_for_status()
    
    return response.text


def extract_oss_url(draft_url: str) -> str:
    """
    从草稿 URL 中提取 OSS URL
    
    Args:
        draft_url: 完整的草稿 URL
        
    Returns:
        OSS URL
    """
    if "drafId=" in draft_url:
        return draft_url.split("drafId=")[1]
    return draft_url


# ============================================================================
# 时间转换函数
# ============================================================================

def seconds_to_microseconds(seconds: float) -> int:
    """秒转微秒"""
    return int(seconds * 1_000_000)


def microseconds_to_seconds(microseconds: int) -> float:
    """微秒转秒"""
    return microseconds / 1_000_000
