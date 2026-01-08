# -*- coding: utf-8 -*-
"""
测试 nano-banana 模型的文生图和图生图功能
"""

import os
import sys

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.services.media.providers.fal_image import FalImageProvider


def test_text_to_image():
    """测试 nano-banana 文生图"""
    print("\n" + "=" * 60)
    print("测试 nano-banana 文生图 (Text-to-Image)")
    print("=" * 60)
    
    provider = FalImageProvider()
    
    result = provider.text_to_image(
        prompt="A cute golden retriever puppy playing in a sunny garden with colorful flowers",
        model="nano-banana",
        aspect_ratio="16:9",
        num_images=1,
        output_format="png"
    )
    
    print(f"\n状态: {result.status}")
    print(f"成功: {result.success}")
    
    if result.success and result.assets:
        print(f"生成图片数量: {len(result.assets)}")
        for i, asset in enumerate(result.assets):
            print(f"  图片 {i+1}: {asset.url}")
    else:
        print(f"错误: {result.error_message}")
        print(f"错误代码: {result.error_code}")
    
    print(f"耗时: {result.elapsed_seconds}s")
    
    return result


def test_image_to_image():
    """测试 nano-banana 图生图/图片编辑"""
    print("\n" + "=" * 60)
    print("测试 nano-banana 图生图/编辑 (Image-to-Image)")
    print("=" * 60)
    
    provider = FalImageProvider()
    
    # 使用示例图片 URL
    test_image_urls = [
        "https://storage.googleapis.com/falserverless/example_inputs/nano-banana-edit-input.png"
    ]
    
    result = provider.image_to_image(
        prompt="Transform this into a watercolor painting style with soft colors",
        image_urls=test_image_urls,
        model="nano-banana",
        aspect_ratio="auto",  # 保持原图比例
        num_images=1,
        output_format="png"
    )
    
    print(f"\n状态: {result.status}")
    print(f"成功: {result.success}")
    
    if result.success and result.assets:
        print(f"生成图片数量: {len(result.assets)}")
        for i, asset in enumerate(result.assets):
            print(f"  图片 {i+1}: {asset.url}")
    else:
        print(f"错误: {result.error_message}")
        print(f"错误代码: {result.error_code}")
    
    print(f"耗时: {result.elapsed_seconds}s")
    
    return result


def test_nano_banana_pro_t2i():
    """测试 nano-banana-pro 文生图"""
    print("\n" + "=" * 60)
    print("测试 nano-banana-pro 文生图 (Text-to-Image)")
    print("=" * 60)
    
    provider = FalImageProvider()
    
    result = provider.text_to_image(
        prompt="A breathtaking mountain landscape at sunset with golden light, professional photography",
        model="nano-banana-pro",
        aspect_ratio="16:9",
        num_images=1,
        output_format="png",
        resolution="2K",  # 使用 2K 分辨率
        enable_web_search=False
    )
    
    print(f"\n状态: {result.status}")
    print(f"成功: {result.success}")
    
    if result.success and result.assets:
        print(f"生成图片数量: {len(result.assets)}")
        for i, asset in enumerate(result.assets):
            print(f"  图片 {i+1}: {asset.url}")
    else:
        print(f"错误: {result.error_message}")
        print(f"错误代码: {result.error_code}")
    
    print(f"耗时: {result.elapsed_seconds}s")
    
    return result


def test_nano_banana_pro_i2i():
    """测试 nano-banana-pro 图生图/图片编辑"""
    print("\n" + "=" * 60)
    print("测试 nano-banana-pro 图生图/编辑 (Image-to-Image)")
    print("=" * 60)
    
    provider = FalImageProvider()
    
    # 使用示例图片 URL
    test_image_urls = [
        "https://storage.googleapis.com/falserverless/example_inputs/nano-banana-edit-input.png"
    ]
    
    result = provider.image_to_image(
        prompt="Transform this into an oil painting masterpiece with vibrant colors",
        image_urls=test_image_urls,
        model="nano-banana-pro",
        aspect_ratio="auto",  # 保持原图比例
        num_images=1,
        output_format="png",
        resolution="2K",  # 使用 2K 分辨率
        enable_web_search=False
    )
    
    print(f"\n状态: {result.status}")
    print(f"成功: {result.success}")
    
    if result.success and result.assets:
        print(f"生成图片数量: {len(result.assets)}")
        for i, asset in enumerate(result.assets):
            print(f"  图片 {i+1}: {asset.url}")
    else:
        print(f"错误: {result.error_message}")
        print(f"错误代码: {result.error_code}")
    
    print(f"耗时: {result.elapsed_seconds}s")
    
    return result


def main():
    """运行所有测试"""
    print("\n" + "#" * 60)
    print("# nano-banana 系列模型测试")
    print("#" * 60)
    
    # 检查 API Key
    api_key = os.environ.get("FAL_API_KEY", "")
    if not api_key:
        print("\n⚠️  警告: 未设置 FAL_API_KEY 环境变量")
        print("请设置环境变量后再运行测试:")
        print("  export FAL_API_KEY=your_api_key")
        return
    
    print(f"\n✓ FAL_API_KEY 已设置 (长度: {len(api_key)})")
    
    # 测试 nano-banana 文生图
    t2i_result = test_text_to_image()
    
    # 测试 nano-banana 图生图
    i2i_result = test_image_to_image()
    
    # 测试 nano-banana-pro 文生图
    pro_t2i_result = test_nano_banana_pro_t2i()
    
    # 测试 nano-banana-pro 图生图
    pro_i2i_result = test_nano_banana_pro_i2i()
    
    # 总结
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    print(f"nano-banana 文生图 (t2i):     {'✓ 成功' if t2i_result.success else '✗ 失败'}")
    print(f"nano-banana 图生图 (i2i):     {'✓ 成功' if i2i_result.success else '✗ 失败'}")
    print(f"nano-banana-pro 文生图 (t2i): {'✓ 成功' if pro_t2i_result.success else '✗ 失败'}")
    print(f"nano-banana-pro 图生图 (i2i): {'✓ 成功' if pro_i2i_result.success else '✗ 失败'}")


if __name__ == "__main__":
    main()
