#!/usr/bin/env python3
"""
FAL 图像生成工具测试脚本

测试不同的尺寸、比例和参数组合
"""

import os
import sys
import json
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
load_dotenv()

from agents.image_tools import (
    text_to_image,
    text_to_image_custom_size,
    generate_multiple_images,
    generate_image,
    FAL_API_URL,
    FAL_API_KEY,
)


def print_section(title: str):
    """打印分节标题"""
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def print_result(result: dict):
    """格式化打印结果"""
    if result.get("success"):
        print(f"  ✅ 成功!")
        print(f"  📊 生成数量: {result.get('count', 0)}")
        print(f"  🎲 种子值: {result.get('seed', 'N/A')}")
        if result.get("urls"):
            print(f"  🔗 URLs:")
            for i, url in enumerate(result["urls"]):
                print(f"     [{i}] {url[:80]}...")
        if result.get("files"):
            print(f"  📁 保存文件:")
            for f in result["files"]:
                print(f"     {f}")
        if result.get("warnings"):
            print(f"  ⚠️ 警告:")
            for w in result["warnings"]:
                print(f"     {w}")
    else:
        print(f"  ❌ 失败: {result.get('error', '未知错误')}")


def test_config():
    """测试配置是否正确"""
    print_section("1. 检查配置")
    
    print(f"  API URL: {FAL_API_URL}")
    print(f"  API Key: {'已设置 (' + FAL_API_KEY[:10] + '...)' if FAL_API_KEY else '❌ 未设置!'}")
    
    if not FAL_API_KEY:
        print("\n  ⚠️ 请在 .env 文件中设置 FAL_API_KEY")
        return False
    return True


def test_basic_generation():
    """测试基础文生图"""
    print_section("2. 测试基础文生图 (auto_2K)")
    
    prompt = "A cute cat sitting on a windowsill, looking at the sunset, warm lighting, cozy atmosphere"
    print(f"  Prompt: {prompt[:50]}...")
    print(f"  Size: auto_2K")
    
    result_str = text_to_image.invoke({
        "prompt": prompt,
        "image_size": "auto_2K",
        "num_images": 1,
    })
    
    result = json.loads(result_str)
    print_result(result)
    return result.get("success", False)


def test_different_sizes():
    """测试不同尺寸"""
    print_section("3. 测试不同预设尺寸")
    
    sizes = ["auto_2K", "auto_4K"]
    prompt = "A beautiful landscape with mountains and a lake, photorealistic"
    
    results = {}
    for size in sizes:
        print(f"\n  📐 测试尺寸: {size}")
        
        result = generate_image(
            prompt=prompt,
            image_size=size,
            num_images=1,
        )
        
        print_result(result)
        results[size] = result.get("success", False)
    
    return all(results.values())


def test_custom_size():
    """测试自定义尺寸"""
    print_section("4. 测试自定义尺寸")
    
    # 测试不同宽高比
    test_cases = [
        {"width": 2048, "height": 2048, "desc": "1:1 正方形"},
        {"width": 2560, "height": 1440, "desc": "16:9 横屏"},
        {"width": 1440, "height": 2560, "desc": "9:16 竖屏"},
        {"width": 2048, "height": 1536, "desc": "4:3 传统"},
    ]
    
    prompt = "A futuristic city skyline at night, neon lights, cyberpunk style"
    
    results = {}
    for case in test_cases:
        print(f"\n  📐 测试: {case['desc']} ({case['width']}x{case['height']})")
        
        result_str = text_to_image_custom_size.invoke({
            "prompt": prompt,
            "width": case["width"],
            "height": case["height"],
            "num_images": 1,
        })
        
        result = json.loads(result_str)
        print_result(result)
        results[case["desc"]] = result.get("success", False)
    
    return all(results.values())


def test_multiple_images():
    """测试批量生成"""
    print_section("5. 测试批量生成")
    
    prompt = "A magical forest with glowing mushrooms, fantasy art style"
    num = 2
    
    print(f"  Prompt: {prompt[:50]}...")
    print(f"  请求数量: {num}")
    
    result_str = generate_multiple_images.invoke({
        "prompt": prompt,
        "num_images": num,
        "max_images": 1,
        "image_size": "auto_2K",
    })
    
    result = json.loads(result_str)
    print_result(result)
    
    actual_count = result.get("count", 0)
    print(f"  实际生成: {actual_count} 张")
    
    return result.get("success", False)


def test_with_seed():
    """测试固定种子"""
    print_section("6. 测试固定种子 (可复现性)")
    
    prompt = "A red apple on a wooden table, studio lighting"
    seed = 12345
    
    print(f"  Prompt: {prompt}")
    print(f"  Seed: {seed}")
    
    result_str = generate_multiple_images.invoke({
        "prompt": prompt,
        "num_images": 1,
        "seed": seed,
        "image_size": "auto_2K",
    })
    
    result = json.loads(result_str)
    print_result(result)
    
    returned_seed = result.get("seed")
    print(f"  返回种子: {returned_seed}")
    
    return result.get("success", False)


def test_save_to_local():
    """测试保存到本地"""
    print_section("7. 测试保存到本地")
    
    save_dir = project_root / "output" / "test_fal"
    prompt = "A simple geometric pattern, minimalist design, black and white"
    
    print(f"  保存目录: {save_dir}")
    print(f"  Prompt: {prompt[:50]}...")
    
    result_str = text_to_image.invoke({
        "prompt": prompt,
        "image_size": "auto_2K",
        "num_images": 1,
        "save_path": str(save_dir),
        "filename_prefix": "test_save",
    })
    
    result = json.loads(result_str)
    print_result(result)
    
    # 检查文件是否存在
    if result.get("files"):
        for f in result["files"]:
            exists = Path(f).exists()
            print(f"  文件存在检查: {f} -> {'✅' if exists else '❌'}")
    
    return result.get("success", False)


def run_all_tests():
    """运行所有测试"""
    print("\n" + "🎨" * 30)
    print("       FAL 图像生成工具测试")
    print("🎨" * 30)
    
    # 检查配置
    if not test_config():
        print("\n❌ 配置检查失败，请先设置 FAL_API_KEY")
        return
    
    # 运行测试
    tests = [
        ("基础文生图", test_basic_generation),
        ("不同预设尺寸", test_different_sizes),
        ("自定义尺寸", test_custom_size),
        ("批量生成", test_multiple_images),
        ("固定种子", test_with_seed),
        ("保存到本地", test_save_to_local),
    ]
    
    results = {}
    for name, test_func in tests:
        try:
            results[name] = test_func()
        except Exception as e:
            print(f"\n  ❌ 测试异常: {e}")
            results[name] = False
    
    # 汇总结果
    print_section("测试结果汇总")
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    for name, success in results.items():
        status = "✅ 通过" if success else "❌ 失败"
        print(f"  {status} - {name}")
    
    print(f"\n  总计: {passed}/{total} 通过")
    
    if passed == total:
        print("\n  🎉 所有测试通过!")
    else:
        print(f"\n  ⚠️ 有 {total - passed} 个测试失败")


def run_quick_test():
    """快速测试 - 只运行一个基础测试"""
    print("\n🚀 快速测试模式")
    
    if not test_config():
        print("\n❌ 配置检查失败")
        return
    
    test_basic_generation()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="FAL 图像生成工具测试")
    parser.add_argument("--quick", "-q", action="store_true", help="只运行快速测试")
    parser.add_argument("--test", "-t", type=str, help="运行指定测试 (basic/sizes/custom/multiple/seed/save)")
    
    args = parser.parse_args()
    
    if args.quick:
        run_quick_test()
    elif args.test:
        test_map = {
            "basic": test_basic_generation,
            "sizes": test_different_sizes,
            "custom": test_custom_size,
            "multiple": test_multiple_images,
            "seed": test_with_seed,
            "save": test_save_to_local,
        }
        if args.test in test_map:
            if test_config():
                test_map[args.test]()
        else:
            print(f"未知测试: {args.test}")
            print(f"可用测试: {', '.join(test_map.keys())}")
    else:
        run_all_tests()

