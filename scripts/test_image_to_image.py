"""
测试图生图功能

测试流程：
1. 使用文生图生成不同尺寸的图片
2. 使用图生图对生成的图片进行编辑
3. 验证尺寸是否正确保持/变换
"""

import os
import sys
import json
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.image_tools import (
    generate_image,
    edit_image,
    text_to_image,
    image_to_image,
)


def get_image_size(image_path: str) -> tuple[int, int]:
    """获取图片尺寸"""
    try:
        from PIL import Image
        with Image.open(image_path) as img:
            return img.size  # (width, height)
    except ImportError:
        print("⚠️ 需要安装 Pillow: pip install Pillow")
        return (0, 0)


def test_text_to_image():
    """测试文生图 - 生成不同尺寸的图片"""
    print("\n" + "=" * 60)
    print("🎨 测试1: 文生图 - 生成不同尺寸的图片")
    print("=" * 60)
    
    output_dir = Path("output/test_i2i")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    test_cases = [
        {
            "name": "正方形 (1:1)",
            "prompt": "A beautiful red rose in a crystal vase, studio lighting, white background",
            "aspect_ratio": "1:1",
            "prefix": "t2i_square",
        },
        {
            "name": "横向 (16:9)",
            "prompt": "A serene mountain landscape at sunset, golden hour lighting, panoramic view",
            "aspect_ratio": "16:9",
            "prefix": "t2i_landscape",
        },
        {
            "name": "竖向 (9:16)",
            "prompt": "A tall lighthouse on a cliff, dramatic sky, vertical composition",
            "aspect_ratio": "9:16",
            "prefix": "t2i_portrait",
        },
    ]
    
    generated_images = []
    
    for case in test_cases:
        print(f"\n📸 生成: {case['name']}")
        print(f"   Prompt: {case['prompt'][:50]}...")
        
        result = generate_image(
            prompt=case["prompt"],
            aspect_ratio=case["aspect_ratio"],
            image_size="auto_2K",
            save_to_path=str(output_dir),
            filename_prefix=case["prefix"],
        )
        
        if result.get("success"):
            print(f"   ✅ 成功! URLs: {len(result.get('urls', []))}")
            files = result.get("files", [])
            if files:
                for f in files:
                    size = get_image_size(f)
                    print(f"   📁 文件: {f}")
                    print(f"   📐 尺寸: {size[0]} x {size[1]}")
                    generated_images.append({
                        "file": f,
                        "name": case["name"],
                        "aspect_ratio": case["aspect_ratio"],
                        "size": size,
                    })
            else:
                # 只有 URL，记录下来
                urls = result.get("urls", [])
                if urls:
                    generated_images.append({
                        "url": urls[0],
                        "name": case["name"],
                        "aspect_ratio": case["aspect_ratio"],
                        "size": None,
                    })
        else:
            print(f"   ❌ 失败: {result.get('error')}")
    
    return generated_images


def test_image_to_image_keep_size(source_images: list):
    """测试图生图 - 保持原图尺寸"""
    print("\n" + "=" * 60)
    print("🖼️ 测试2: 图生图 - 保持原图尺寸 (默认)")
    print("=" * 60)
    
    output_dir = Path("output/test_i2i")
    
    results = []
    
    for img_info in source_images:
        source = img_info.get("file") or img_info.get("url")
        if not source:
            continue
            
        print(f"\n🔄 编辑: {img_info['name']}")
        print(f"   原图: {source}")
        if img_info.get("size"):
            print(f"   原尺寸: {img_info['size'][0]} x {img_info['size'][1]}")
        
        # 使用默认设置，应该保持原图尺寸
        result = edit_image(
            prompt="Add a soft golden glow effect to the image, enhance colors slightly",
            image_urls=[source],
            # 不指定 image_size，使用默认值
            save_to_path=str(output_dir),
            filename_prefix=f"i2i_keep_{img_info['aspect_ratio'].replace(':', '_')}",
        )
        
        if result.get("success"):
            print(f"   ✅ 成功!")
            files = result.get("files", [])
            if files:
                for f in files:
                    new_size = get_image_size(f)
                    print(f"   📁 输出: {f}")
                    print(f"   📐 新尺寸: {new_size[0]} x {new_size[1]}")
                    results.append({
                        "source": img_info,
                        "output_file": f,
                        "output_size": new_size,
                    })
        else:
            print(f"   ❌ 失败: {result.get('error')}")
    
    return results


def test_image_to_image_change_size(source_images: list):
    """测试图生图 - 改变输出尺寸"""
    print("\n" + "=" * 60)
    print("🔄 测试3: 图生图 - 改变输出尺寸")
    print("=" * 60)
    
    output_dir = Path("output/test_i2i")
    
    # 选择一张源图进行测试
    if not source_images:
        print("   ⚠️ 没有可用的源图片")
        return []
    
    source_img = source_images[0]
    source = source_img.get("file") or source_img.get("url")
    
    print(f"\n源图: {source}")
    if source_img.get("size"):
        print(f"原尺寸: {source_img['size'][0]} x {source_img['size'][1]}")
    
    # 测试不同的输出尺寸设置
    test_cases = [
        {
            "name": "auto_2K (默认)",
            "image_size": "auto_2K",
            "prefix": "i2i_2k",
        },
        {
            "name": "auto_4K (高清)",
            "image_size": "auto_4K",
            "prefix": "i2i_4k",
        },
    ]
    
    results = []
    
    for case in test_cases:
        print(f"\n🔄 测试: {case['name']}")
        
        result = edit_image(
            prompt="Transform the image into an artistic watercolor painting style",
            image_urls=[source],
            image_size=case["image_size"],
            save_to_path=str(output_dir),
            filename_prefix=case["prefix"],
        )
        
        if result.get("success"):
            print(f"   ✅ 成功!")
            files = result.get("files", [])
            if files:
                for f in files:
                    new_size = get_image_size(f)
                    print(f"   📁 输出: {f}")
                    print(f"   📐 尺寸: {new_size[0]} x {new_size[1]}")
                    results.append({
                        "test": case["name"],
                        "file": f,
                        "size": new_size,
                    })
            urls = result.get("urls", [])
            if urls:
                print(f"   🔗 URL: {urls[0][:80]}...")
        else:
            print(f"   ❌ 失败: {result.get('error')}")
    
    return results


def test_multi_image_edit(source_images: list):
    """测试多图编辑"""
    print("\n" + "=" * 60)
    print("🎭 测试4: 多图输入编辑")
    print("=" * 60)
    
    output_dir = Path("output/test_i2i")
    
    if len(source_images) < 2:
        print("   ⚠️ 需要至少2张源图片进行多图测试")
        return []
    
    # 获取前两张图的路径
    sources = []
    for img in source_images[:2]:
        src = img.get("file") or img.get("url")
        if src:
            sources.append(src)
    
    if len(sources) < 2:
        print("   ⚠️ 没有足够的可用图片")
        return []
    
    print(f"\n输入图片:")
    for i, src in enumerate(sources):
        print(f"   图{i+1}: {src}")
    
    result = edit_image(
        prompt="Blend these two images together harmoniously, combining elements from both in an artistic way",
        image_urls=sources,
        image_size="auto_2K",
        save_to_path=str(output_dir),
        filename_prefix="i2i_multi",
    )
    
    if result.get("success"):
        print(f"\n✅ 多图编辑成功!")
        files = result.get("files", [])
        if files:
            for f in files:
                size = get_image_size(f)
                print(f"   📁 输出: {f}")
                print(f"   📐 尺寸: {size[0]} x {size[1]}")
        urls = result.get("urls", [])
        if urls:
            print(f"   🔗 URL: {urls[0][:80]}...")
        return [result]
    else:
        print(f"\n❌ 失败: {result.get('error')}")
        return []


def main():
    """主测试流程"""
    print("\n" + "=" * 60)
    print("🧪 FAL 图生图功能测试")
    print("=" * 60)
    
    # 检查 API Key
    from agents.image_tools import FAL_API_KEY
    if not FAL_API_KEY:
        print("\n❌ 错误: 未设置 FAL_API_KEY 环境变量")
        print("请在 .env 文件中设置: FAL_API_KEY=your_api_key")
        return
    
    print(f"\n✅ API Key 已配置 (长度: {len(FAL_API_KEY)})")
    
    # 测试1: 文生图生成不同尺寸
    generated_images = test_text_to_image()
    
    if not generated_images:
        print("\n⚠️ 文生图测试未生成图片，跳过图生图测试")
        return
    
    print(f"\n📊 文生图生成了 {len(generated_images)} 张图片")
    
    # 测试2: 图生图保持原图尺寸
    keep_size_results = test_image_to_image_keep_size(generated_images)
    
    # 测试3: 图生图改变尺寸
    change_size_results = test_image_to_image_change_size(generated_images)
    
    # 测试4: 多图编辑
    multi_results = test_multi_image_edit(generated_images)
    
    # 汇总结果
    print("\n" + "=" * 60)
    print("📊 测试结果汇总")
    print("=" * 60)
    
    print(f"\n文生图: {len(generated_images)} 张")
    print(f"图生图(保持尺寸): {len(keep_size_results)} 张")
    print(f"图生图(改变尺寸): {len(change_size_results)} 张")
    print(f"多图编辑: {len(multi_results)} 次")
    
    # 尺寸对比
    if keep_size_results:
        print("\n📐 尺寸保持测试结果:")
        for r in keep_size_results:
            src_size = r["source"].get("size", (0, 0))
            out_size = r.get("output_size", (0, 0))
            match = "✅" if src_size == out_size else "⚠️"
            print(f"   {match} {r['source']['name']}: {src_size} -> {out_size}")
    
    print("\n✨ 测试完成!")
    print(f"📁 输出目录: output/test_i2i/")


if __name__ == "__main__":
    main()

