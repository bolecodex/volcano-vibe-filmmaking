#!/usr/bin/env python3
"""
测试 base64 图片提交功能

流程：
1. 使用文生图生成一张图片并保存到本地
2. 读取本地图片，转换为 base64 格式
3. 使用 base64 图片作为输入，调用图生图
4. 验证是否支持 base64 格式的图片提交
"""

import os
import sys
import base64
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from agents.image_tools import (
    generate_image,
    edit_image,
    _image_to_data_url,
)


def test_text_to_image():
    """测试文生图，返回保存的本地路径"""
    print("=" * 60)
    print("📸 步骤 1: 文生图测试")
    print("=" * 60)
    
    save_dir = project_root / "output" / "test_base64"
    save_dir.mkdir(parents=True, exist_ok=True)
    
    prompt = "A cute anime cat sitting on a colorful cushion, soft lighting, pastel colors, kawaii style"
    
    print(f"提示词: {prompt}")
    print(f"保存目录: {save_dir}")
    
    result = generate_image(
        prompt=prompt,
        aspect_ratio="1:1",
        image_size="auto_2K",
        num_images=1,
        save_to_path=str(save_dir),
        filename_prefix="step1_text2img",
    )
    
    print(f"\n生成结果: {result}")
    
    if result.get("success"):
        files = result.get("files", [])
        urls = result.get("urls", [])
        print(f"✅ 文生图成功!")
        print(f"   - 生成 URL: {urls}")
        print(f"   - 本地文件: {files}")
        return files[0] if files else None
    else:
        print(f"❌ 文生图失败: {result.get('error')}")
        return None


def test_local_path_to_base64(image_path: str):
    """测试本地图片转 base64"""
    print("\n" + "=" * 60)
    print("🔄 步骤 2: 本地图片转 base64")
    print("=" * 60)
    
    print(f"本地图片路径: {image_path}")
    
    try:
        data_url = _image_to_data_url(image_path)
        print(f"✅ 转换成功!")
        print(f"   - Data URL 长度: {len(data_url)} 字符")
        print(f"   - Data URL 前缀: {data_url[:50]}...")
        return data_url
    except Exception as e:
        print(f"❌ 转换失败: {e}")
        return None


def test_image_to_image_with_base64(base64_data_url: str):
    """测试使用 base64 图片进行图生图"""
    print("\n" + "=" * 60)
    print("🎨 步骤 3: 使用 base64 图片进行图生图")
    print("=" * 60)
    
    save_dir = project_root / "output" / "test_base64"
    
    prompt = "Transform into a cyberpunk style with neon lights, futuristic, high tech"
    
    print(f"编辑提示词: {prompt}")
    print(f"输入图片: base64 格式 ({len(base64_data_url)} 字符)")
    
    result = edit_image(
        prompt=prompt,
        image_urls=[base64_data_url],  # 使用 base64 data URL
        image_size="auto_2K",
        num_images=1,
        save_to_path=str(save_dir),
        filename_prefix="step3_base64_i2i",
    )
    
    print(f"\n图生图结果: {result}")
    
    if result.get("success"):
        files = result.get("files", [])
        urls = result.get("urls", [])
        print(f"✅ 图生图成功! 支持 base64 图片提交!")
        print(f"   - 生成 URL: {urls}")
        print(f"   - 本地文件: {files}")
        return True
    else:
        print(f"❌ 图生图失败: {result.get('error')}")
        return False


def test_image_to_image_with_local_path(image_path: str):
    """测试使用本地路径进行图生图（自动转换为 base64）"""
    print("\n" + "=" * 60)
    print("📁 步骤 4: 使用本地路径进行图生图（自动 base64 转换）")
    print("=" * 60)
    
    save_dir = project_root / "output" / "test_base64"
    
    prompt = "Add a magical starry background with sparkles and aurora"
    
    print(f"编辑提示词: {prompt}")
    print(f"输入图片路径: {image_path}")
    
    result = edit_image(
        prompt=prompt,
        image_urls=[image_path],  # 直接使用本地路径
        image_size="auto_2K",
        num_images=1,
        save_to_path=str(save_dir),
        filename_prefix="step4_localpath_i2i",
    )
    
    print(f"\n图生图结果: {result}")
    
    if result.get("success"):
        files = result.get("files", [])
        urls = result.get("urls", [])
        print(f"✅ 本地路径自动转换成功!")
        print(f"   - 生成 URL: {urls}")
        print(f"   - 本地文件: {files}")
        return True
    else:
        print(f"❌ 图生图失败: {result.get('error')}")
        return False


def main():
    """主测试流程"""
    print("\n" + "🚀" * 30)
    print("    测试 base64 图片提交功能")
    print("🚀" * 30 + "\n")
    
    # 步骤 1: 文生图
    image_path = test_text_to_image()
    
    if not image_path:
        print("\n❌ 测试中止: 文生图失败，无法继续后续测试")
        return
    
    # 步骤 2: 转换为 base64
    base64_data_url = test_local_path_to_base64(image_path)
    
    if not base64_data_url:
        print("\n❌ 测试中止: base64 转换失败")
        return
    
    # 步骤 3: 使用 base64 进行图生图
    base64_success = test_image_to_image_with_base64(base64_data_url)
    
    # 步骤 4: 使用本地路径进行图生图（验证自动转换）
    local_path_success = test_image_to_image_with_local_path(image_path)
    
    # 总结
    print("\n" + "=" * 60)
    print("📊 测试总结")
    print("=" * 60)
    print(f"文生图:               ✅ 成功")
    print(f"base64 转换:          ✅ 成功")
    print(f"base64 图生图:        {'✅ 成功' if base64_success else '❌ 失败'}")
    print(f"本地路径自动转换:      {'✅ 成功' if local_path_success else '❌ 失败'}")
    
    if base64_success:
        print("\n🎉 结论: API 支持 base64 格式的图片提交!")
    else:
        print("\n⚠️ 结论: API 可能不支持 base64 格式，请检查错误信息")


if __name__ == "__main__":
    main()

