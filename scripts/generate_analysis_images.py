#!/usr/bin/env python3
"""
📸 Analysis JSON 图像生成脚本

读取 analysis.json，对角色和场景的 prompt 进行文生图：
- characters: 生成图片路径保存到 elementCtx.toneAudioUrl (实际存图片路径)
- scenes: 生成图片路径保存到 elementCtx.image
"""

import os
import sys
import json
import time
from pathlib import Path
from typing import Dict, Any, Optional

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# 加载环境变量
try:
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env")
except ImportError:
    pass


def get_replicate_client():
    """获取 Replicate 客户端"""
    try:
        import replicate
    except ImportError:
        raise ImportError("未安装 replicate 库。请运行: pip install replicate")
    
    if not os.environ.get("REPLICATE_API_TOKEN"):
        raise ValueError("未设置 REPLICATE_API_TOKEN 环境变量")
    
    return replicate


def generate_image(
    prompt: str,
    save_path: Path,
    filename: str,
    size: str = "2K",
    aspect_ratio: str = "1:1",
) -> Optional[str]:
    """
    生成单张图片并保存到本地
    
    Args:
        prompt: 图像描述提示词
        save_path: 保存目录
        filename: 文件名（不含扩展名）
        size: 分辨率 "2K"/"4K"
        aspect_ratio: 宽高比
        
    Returns:
        保存的文件路径，失败返回 None
    """
    try:
        replicate = get_replicate_client()
        
        # 构建输入参数
        input_params = {
            "prompt": prompt,
            "size": size,
            "aspect_ratio": aspect_ratio,
            "sequential_image_generation": "disabled",
        }
        
        print(f"  🎨 正在生成: {filename}")
        print(f"     Prompt: {prompt[:80]}...")
        
        # 调用 API
        output = replicate.run("bytedance/seedream-4.5", input=input_params)
        
        # 保存图片
        save_path.mkdir(parents=True, exist_ok=True)
        file_path = save_path / f"{filename}.png"
        
        for item in output:
            if hasattr(item, 'read'):
                with open(file_path, "wb") as f:
                    f.write(item.read())
                print(f"  ✅ 已保存: {file_path}")
                return str(file_path)
        
        print(f"  ❌ 未获取到图片数据")
        return None
        
    except Exception as e:
        print(f"  ❌ 生成失败: {str(e)}")
        return None


def process_characters(
    characters: list,
    output_dir: Path,
    delay: float = 1.0,
) -> int:
    """
    处理角色列表，生成图片
    
    Args:
        characters: 角色列表
        output_dir: 图片保存目录
        delay: 请求间隔（秒）
        
    Returns:
        成功生成的数量
    """
    success_count = 0
    char_dir = output_dir / "characters"
    
    print(f"\n{'='*60}")
    print(f"🎭 开始处理角色图片 (共 {len(characters)} 个)")
    print(f"{'='*60}")
    
    for i, char in enumerate(characters, 1):
        ctx = char.get("elementCtx", {})
        name = ctx.get("name", f"character_{i}")
        prompt = ctx.get("prompt", "")
        
        if not prompt:
            print(f"\n[{i}/{len(characters)}] {name}: 跳过（无 prompt）")
            continue
        
        print(f"\n[{i}/{len(characters)}] 角色: {name}")
        
        # 生成文件名（使用 elementId 确保唯一）
        element_id = char.get("elementId", str(i))
        filename = f"char_{element_id}_{name}"
        # 清理文件名中的非法字符
        filename = "".join(c if c.isalnum() or c in "_-" else "_" for c in filename)
        
        # 生成图片（角色用正方形）
        file_path = generate_image(
            prompt=prompt,
            save_path=char_dir,
            filename=filename,
            size="2K",
            aspect_ratio="1:1",
        )
        
        if file_path:
            # 保存路径到 toneAudioUrl（按用户要求）
            ctx["toneAudioUrl"] = file_path
            # 同时也更新 images.frontPath
            if "images" not in ctx:
                ctx["images"] = {}
            ctx["images"]["frontPath"] = file_path
            success_count += 1
        
        # 请求间隔，避免触发限流
        if i < len(characters):
            time.sleep(delay)
    
    return success_count


def process_scenes(
    scenes: list,
    output_dir: Path,
    delay: float = 1.0,
) -> int:
    """
    处理场景列表，生成图片
    
    Args:
        scenes: 场景列表
        output_dir: 图片保存目录
        delay: 请求间隔（秒）
        
    Returns:
        成功生成的数量
    """
    success_count = 0
    scene_dir = output_dir / "scenes"
    
    print(f"\n{'='*60}")
    print(f"🏞️ 开始处理场景图片 (共 {len(scenes)} 个)")
    print(f"{'='*60}")
    
    for i, scene in enumerate(scenes, 1):
        ctx = scene.get("elementCtx", {})
        name = ctx.get("name", f"scene_{i}")
        prompt = ctx.get("prompt", "")
        
        if not prompt:
            print(f"\n[{i}/{len(scenes)}] {name}: 跳过（无 prompt）")
            continue
        
        print(f"\n[{i}/{len(scenes)}] 场景: {name}")
        
        # 生成文件名
        element_id = scene.get("elementId", str(i))
        filename = f"scene_{element_id}_{name}"
        filename = "".join(c if c.isalnum() or c in "_-" else "_" for c in filename)
        
        # 生成图片（场景用 16:9 宽屏）
        file_path = generate_image(
            prompt=prompt,
            save_path=scene_dir,
            filename=filename,
            size="2K",
            aspect_ratio="16:9",
        )
        
        if file_path:
            # 保存路径到 image
            ctx["image"] = file_path
            success_count += 1
        
        # 请求间隔
        if i < len(scenes):
            time.sleep(delay)
    
    return success_count


def main(
    input_file: str = "output/novel_analysis/analysis.json",
    output_dir: str = "output/novel_analysis/images",
    delay: float = 1.0,
):
    """
    主函数
    
    Args:
        input_file: 输入的 analysis.json 文件路径
        output_dir: 图片保存目录
        delay: API 请求间隔（秒）
    """
    # 解析路径
    input_path = PROJECT_ROOT / input_file
    output_path = PROJECT_ROOT / output_dir
    
    print(f"📁 输入文件: {input_path}")
    print(f"📂 输出目录: {output_path}")
    
    # 读取 JSON
    if not input_path.exists():
        print(f"❌ 文件不存在: {input_path}")
        return 1
    
    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    entities = data.get("entities", {})
    characters = entities.get("characters", [])
    scenes = entities.get("scenes", [])
    
    print(f"\n📊 数据统计:")
    print(f"   - 角色数量: {len(characters)}")
    print(f"   - 场景数量: {len(scenes)}")
    
    # 处理角色
    char_success = process_characters(characters, output_path, delay)
    
    # 处理场景
    scene_success = process_scenes(scenes, output_path, delay)
    
    # 保存更新后的 JSON
    print(f"\n{'='*60}")
    print(f"💾 保存更新后的 JSON...")
    
    with open(input_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    print(f"✅ 已保存到: {input_path}")
    
    # 汇总
    print(f"\n{'='*60}")
    print(f"📈 生成完成汇总:")
    print(f"   - 角色图片: {char_success}/{len(characters)} 成功")
    print(f"   - 场景图片: {scene_success}/{len(scenes)} 成功")
    print(f"{'='*60}")
    
    return 0


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="为 analysis.json 中的角色和场景生成图片")
    parser.add_argument(
        "-i", "--input",
        default="output/novel_analysis/analysis.json",
        help="输入的 analysis.json 文件路径 (相对于项目根目录)",
    )
    parser.add_argument(
        "-o", "--output",
        default="output/novel_analysis/images",
        help="图片保存目录 (相对于项目根目录)",
    )
    parser.add_argument(
        "-d", "--delay",
        type=float,
        default=1.0,
        help="API 请求间隔秒数 (默认 1.0)",
    )
    parser.add_argument(
        "--characters-only",
        action="store_true",
        help="仅处理角色",
    )
    parser.add_argument(
        "--scenes-only",
        action="store_true",
        help="仅处理场景",
    )
    
    args = parser.parse_args()
    
    # 如果指定了 only 参数，修改 main 逻辑
    if args.characters_only or args.scenes_only:
        input_path = PROJECT_ROOT / args.input
        output_path = PROJECT_ROOT / args.output
        
        with open(input_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        entities = data.get("entities", {})
        
        if args.characters_only:
            process_characters(entities.get("characters", []), output_path, args.delay)
        
        if args.scenes_only:
            process_scenes(entities.get("scenes", []), output_path, args.delay)
        
        with open(input_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    else:
        sys.exit(main(args.input, args.output, args.delay))

