#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🧪 TTS Agent API 测试脚本

测试 TTS API 的完整流程：
1. 创建会话
2. 分析输入
3. 匹配音色
4. 批量合成

使用方法:
    python scripts/test_tts_api.py
    python scripts/test_tts_api.py --base-url http://localhost:8000
"""

import asyncio
import httpx
import argparse
import json
from datetime import datetime


class TTSApiTester:
    """TTS API 测试器"""
    
    def __init__(self, base_url: str = "http://localhost:8765"):
        self.base_url = base_url.rstrip("/")
        self.api_base = f"{self.base_url}/api/tts"
        self.session_id = None
        self.results = []
    
    def log(self, status: str, message: str, details: str = ""):
        """记录测试结果"""
        icon = "✅" if status == "pass" else "❌" if status == "fail" else "⏳"
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] {icon} {message}")
        if details:
            print(f"         {details}")
        
        self.results.append({
            "status": status,
            "message": message,
            "details": details,
            "timestamp": timestamp,
        })
    
    async def test_health(self, client: httpx.AsyncClient) -> bool:
        """测试服务健康状态"""
        try:
            response = await client.get(f"{self.base_url}/api/health")
            if response.status_code == 200:
                self.log("pass", "服务健康检查通过")
                return True
            else:
                self.log("fail", "服务健康检查失败", f"Status: {response.status_code}")
                return False
        except Exception as e:
            self.log("fail", "无法连接到服务", str(e))
            return False
    
    async def test_create_session(self, client: httpx.AsyncClient) -> bool:
        """测试创建会话"""
        try:
            response = await client.post(
                f"{self.api_base}/sessions",
                json={}
            )
            
            if response.status_code == 200:
                data = response.json()
                self.session_id = data.get("session_id")
                self.log("pass", "创建会话成功", f"Session ID: {self.session_id}")
                return True
            else:
                self.log("fail", "创建会话失败", f"Status: {response.status_code}, Response: {response.text}")
                return False
        except Exception as e:
            self.log("fail", "创建会话异常", str(e))
            return False
    
    async def test_list_sessions(self, client: httpx.AsyncClient) -> bool:
        """测试获取会话列表"""
        try:
            response = await client.get(f"{self.api_base}/sessions")
            
            if response.status_code == 200:
                data = response.json()
                total = data.get("total", 0)
                self.log("pass", f"获取会话列表成功", f"共 {total} 个会话")
                return True
            else:
                self.log("fail", "获取会话列表失败", f"Status: {response.status_code}")
                return False
        except Exception as e:
            self.log("fail", "获取会话列表异常", str(e))
            return False
    
    async def test_get_session(self, client: httpx.AsyncClient) -> bool:
        """测试获取会话详情"""
        if not self.session_id:
            self.log("fail", "获取会话详情失败", "没有有效的 session_id")
            return False
        
        try:
            response = await client.get(f"{self.api_base}/sessions/{self.session_id}")
            
            if response.status_code == 200:
                data = response.json()
                status = data.get("status")
                self.log("pass", f"获取会话详情成功", f"状态: {status}")
                return True
            else:
                self.log("fail", "获取会话详情失败", f"Status: {response.status_code}")
                return False
        except Exception as e:
            self.log("fail", "获取会话详情异常", str(e))
            return False
    
    async def test_analyze(self, client: httpx.AsyncClient, user_input: str = "职场面试") -> bool:
        """测试分析输入"""
        if not self.session_id:
            self.log("fail", "分析输入失败", "没有有效的 session_id")
            return False
        
        try:
            self.log("info", f"开始分析输入: {user_input}")
            
            response = await client.post(
                f"{self.api_base}/sessions/{self.session_id}/analyze",
                json={"user_input": user_input},
                timeout=120.0  # 分析可能需要较长时间
            )
            
            if response.status_code == 200:
                data = response.json()
                dialogue_count = len(data.get("dialogue_list", []))
                input_type = data.get("input_type")
                self.log("pass", f"分析输入成功", f"类型: {input_type}, 对话数: {dialogue_count}")
                
                # 打印对话列表预览
                for item in data.get("dialogue_list", [])[:3]:
                    print(f"         #{item.get('index')} {item.get('character')}: {item.get('text')[:30]}...")
                
                return True
            else:
                self.log("fail", "分析输入失败", f"Status: {response.status_code}, Response: {response.text[:200]}")
                return False
        except Exception as e:
            self.log("fail", "分析输入异常", str(e))
            return False
    
    async def test_match_voices(self, client: httpx.AsyncClient) -> bool:
        """测试匹配音色"""
        if not self.session_id:
            self.log("fail", "匹配音色失败", "没有有效的 session_id")
            return False
        
        try:
            self.log("info", "开始匹配音色")
            
            response = await client.post(
                f"{self.api_base}/sessions/{self.session_id}/match",
                timeout=120.0
            )
            
            if response.status_code == 200:
                data = response.json()
                mapping_count = len(data.get("voice_mapping", []))
                self.log("pass", f"匹配音色成功", f"映射数: {mapping_count}")
                
                # 打印音色映射
                for mapping in data.get("voice_mapping", []):
                    print(f"         {mapping.get('character')} → {mapping.get('voice_name')}")
                
                return True
            else:
                self.log("fail", "匹配音色失败", f"Status: {response.status_code}, Response: {response.text[:200]}")
                return False
        except Exception as e:
            self.log("fail", "匹配音色异常", str(e))
            return False
    
    async def test_synthesize(self, client: httpx.AsyncClient) -> bool:
        """测试批量合成"""
        if not self.session_id:
            self.log("fail", "批量合成失败", "没有有效的 session_id")
            return False
        
        try:
            self.log("info", "开始批量合成")
            
            response = await client.post(
                f"{self.api_base}/sessions/{self.session_id}/synthesize",
                timeout=300.0  # 合成可能需要更长时间
            )
            
            if response.status_code == 200:
                data = response.json()
                audio_count = len(data.get("audio_files", []))
                merged = data.get("merged_audio")
                self.log("pass", f"批量合成成功", f"音频数: {audio_count}, 合并音频: {bool(merged)}")
                return True
            else:
                self.log("fail", "批量合成失败", f"Status: {response.status_code}, Response: {response.text[:200]}")
                return False
        except Exception as e:
            self.log("fail", "批量合成异常", str(e))
            return False
    
    async def test_get_voices(self, client: httpx.AsyncClient) -> bool:
        """测试获取音色列表"""
        try:
            response = await client.get(f"{self.api_base}/voices")
            
            if response.status_code == 200:
                data = response.json()
                voice_count = len(data.get("voices", []))
                self.log("pass", f"获取音色列表成功", f"共 {voice_count} 个音色")
                return True
            else:
                self.log("fail", "获取音色列表失败", f"Status: {response.status_code}")
                return False
        except Exception as e:
            self.log("fail", "获取音色列表异常", str(e))
            return False
    
    async def test_get_voice_categories(self, client: httpx.AsyncClient) -> bool:
        """测试获取音色分类"""
        try:
            response = await client.get(f"{self.api_base}/voices/categories")
            
            if response.status_code == 200:
                data = response.json()
                category_count = len(data.get("categories", []))
                self.log("pass", f"获取音色分类成功", f"共 {category_count} 个分类")
                return True
            else:
                self.log("fail", "获取音色分类失败", f"Status: {response.status_code}")
                return False
        except Exception as e:
            self.log("fail", "获取音色分类异常", str(e))
            return False
    
    async def test_delete_session(self, client: httpx.AsyncClient) -> bool:
        """测试删除会话"""
        if not self.session_id:
            self.log("fail", "删除会话失败", "没有有效的 session_id")
            return False
        
        try:
            response = await client.delete(f"{self.api_base}/sessions/{self.session_id}")
            
            if response.status_code == 200:
                self.log("pass", "删除会话成功")
                return True
            else:
                self.log("fail", "删除会话失败", f"Status: {response.status_code}")
                return False
        except Exception as e:
            self.log("fail", "删除会话异常", str(e))
            return False
    
    async def run_all_tests(self, full_pipeline: bool = False):
        """运行所有测试"""
        print("\n" + "=" * 60)
        print("🧪 TTS Agent API 测试")
        print("=" * 60)
        print(f"📍 API Base: {self.api_base}")
        print(f"🕐 开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("-" * 60 + "\n")
        
        async with httpx.AsyncClient() as client:
            # 基础测试
            await self.test_health(client)
            await self.test_get_voices(client)
            await self.test_get_voice_categories(client)
            await self.test_list_sessions(client)
            await self.test_create_session(client)
            await self.test_get_session(client)
            
            # 完整流程测试
            if full_pipeline:
                print("\n" + "-" * 60)
                print("🔄 运行完整流程测试...")
                print("-" * 60 + "\n")
                
                await self.test_analyze(client, "职场面试")
                await self.test_match_voices(client)
                await self.test_synthesize(client)
            
            # 清理
            await self.test_delete_session(client)
        
        # 统计结果
        passed = sum(1 for r in self.results if r["status"] == "pass")
        failed = sum(1 for r in self.results if r["status"] == "fail")
        total = passed + failed
        
        print("\n" + "=" * 60)
        print(f"📊 测试结果: {passed}/{total} 通过")
        if failed > 0:
            print(f"❌ {failed} 个测试失败")
        else:
            print("✅ 所有测试通过！")
        print("=" * 60 + "\n")
        
        return failed == 0


async def main():
    parser = argparse.ArgumentParser(description="TTS Agent API 测试")
    parser.add_argument(
        "--base-url",
        default="http://localhost:8765",
        help="API 基础 URL (默认: http://localhost:8765)"
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="运行完整流程测试 (包括分析、匹配、合成)"
    )
    args = parser.parse_args()
    
    tester = TTSApiTester(base_url=args.base_url)
    success = await tester.run_all_tests(full_pipeline=args.full)
    
    return 0 if success else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)
