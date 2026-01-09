# -*- coding: utf-8 -*-
"""
测试 Sora2 Provider 图生视频 (Image to Video)

使用本地图片测试 sora2 的图生视频功能
"""

import os
import sys
import time
import requests
from pathlib import Path
from dotenv import load_dotenv

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

load_dotenv()

# ============ 配置 ============
API_URL = "https://api.sora2.pub/v1/videos"

# 本地测试图片 - 使用 split_images 中的图片
TEST_IMAGE_PATH = project_root / "output/split_images/uploaded_image_1767617079245_top_left.jpg"


def get_api_key() -> str:
    """获取 API Key"""
    for key_name in ["IMAGE_GEN_API_KEY", "SORA2_API_KEY", "FAL_API_KEY"]:
        api_key = os.environ.get(key_name, "")
        if api_key:
            print(f"✅ 使用 {key_name}: {api_key[:15]}...")
            return api_key
    return ""


def test_sora2_i2v(image_path: str, prompt: str = "", orientation: str = "portrait", duration: str = "10", quality: str = "sd"):
    """测试图生视频
    
    Args:
        image_path: 本地图片路径
        prompt: 提示词（可选）
        orientation: portrait(竖屏) / landscape(横屏)  
        duration: 10 / 15 / 25 秒
        quality: sd(标清) / hd(高清)
    """
    
    api_key = get_api_key()
    if not api_key:
        print("❌ 未设置 API Key 环境变量")
        print("   请设置 IMAGE_GEN_API_KEY, SORA2_API_KEY 或 FAL_API_KEY")
        return None
    
    # 检查图片文件
    if not os.path.isfile(image_path):
        print(f"❌ 图片文件不存在: {image_path}")
        return None
    
    # 根据参数组合选择模型
    model_mapping = {
        ("portrait", "10", "sd"): "sora2-portrait",
        ("landscape", "10", "sd"): "sora2-landscape",
        ("portrait", "15", "sd"): "sora2-portrait-15s",
        ("landscape", "15", "sd"): "sora2-landscape-15s",
        ("portrait", "15", "hd"): "sora2-pro-portrait-hd-15s",
        ("landscape", "15", "hd"): "sora2-pro-landscape-hd-15s", 
        ("portrait", "25", "hd"): "sora2-pro-portrait-25s",
        ("landscape", "25", "hd"): "sora2-pro-landscape-25s",
    }
    
    model_id = model_mapping.get((orientation, duration, quality), "sora2-portrait")
    
    print(f"\n{'='*60}")
    print(f"🎬 Sora2 图生视频测试 (Image-to-Video)")
    print(f"{'='*60}")
    print(f"📷 图片: {image_path}")
    print(f"📝 提示词: {prompt or '(无)'}")
    print(f"🎥 模型: {model_id}")
    print(f"   - 方向: {orientation}")
    print(f"   - 时长: {duration}s")
    print(f"   - 画质: {quality}")
    print()
    
    # 读取图片
    with open(image_path, "rb") as f:
        img_data = f.read()
    
    # 获取 MIME 类型
    ext = Path(image_path).suffix.lower()
    content_type = "image/jpeg" if ext in [".jpg", ".jpeg"] else "image/png"
    
    # 构建 multipart/form-data 请求
    files = {
        "model": (None, model_id),
        "prompt": (None, prompt or "动态视频效果"),
        "input_reference": (f"image{ext}", img_data, content_type),
    }
    
    headers = {
        "Authorization": f"Bearer {api_key}",
    }
    
    print("⏳ 提交图生视频任务...")
    
    try:
        response = requests.post(API_URL, headers=headers, files=files, timeout=300)
        response.raise_for_status()
        data = response.json()
        
        task_id = data.get("id", "")
        if not task_id:
            print(f"❌ 未获取到 task_id，响应: {data}")
            return None
        
        print(f"✅ 任务已提交")
        print(f"   Task ID: {task_id}")
        print()
        
    except requests.exceptions.HTTPError as e:
        error_detail = ""
        try:
            error_detail = e.response.json()
        except:
            error_detail = e.response.text[:500] if e.response else ""
        print(f"❌ HTTP 错误: {e.response.status_code}")
        print(f"   详情: {error_detail}")
        return None
    except Exception as e:
        print(f"❌ 请求失败: {e}")
        return None
    
    # 轮询状态
    print("⏳ 等待生成完成...")
    max_wait = 600  # 最多等待10分钟
    start_time = time.time()
    
    while True:
        elapsed = time.time() - start_time
        if elapsed > max_wait:
            print(f"\n⏰ 超时，已等待 {max_wait} 秒")
            return task_id
        
        try:
            status_url = f"{API_URL}/{task_id}"
            response = requests.get(status_url, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            status = data.get("status", "").lower()
            progress = data.get("progress", 0)
            
            if status == "completed":
                print(f"\n✅ 生成完成!")
                video_url = data.get("video_url", "")
                if video_url:
                    print(f"   📹 视频URL: {video_url}")
                else:
                    # 尝试使用 content 端点
                    content_url = f"{API_URL}/{task_id}/content"
                    print(f"   📹 视频URL: {content_url}")
                return task_id
                
            elif status == "failed":
                error_info = data.get("error", {})
                error_msg = error_info.get("message", "未知错误") if isinstance(error_info, dict) else str(error_info)
                print(f"\n❌ 生成失败: {error_msg}")
                return task_id
            else:
                print(f"\r   状态: {status}, 进度: {progress}%, 已等待: {int(elapsed)}秒", end="", flush=True)
            
        except Exception as e:
            print(f"\n⚠️ 查询状态失败: {e}")
        
        time.sleep(5)


def main():
    """主函数"""
    print("=" * 60)
    print("Sora2 图生视频测试 (Image-to-Video)")
    print("=" * 60)
    print()
    
    # 检查测试图片
    if TEST_IMAGE_PATH.exists():
        image_path = str(TEST_IMAGE_PATH)
        print(f"📷 使用测试图片: {image_path}")
    else:
        print(f"❌ 测试图片不存在: {TEST_IMAGE_PATH}")
        print("   请提供一个有效的图片路径")
        return
    
    # 测试参数
    prompt = "镜头缓慢推进，人物表情自然，光影变化流畅"
    
    # 执行测试
    test_sora2_i2v(
        image_path=image_path,
        prompt=prompt,
        orientation="portrait",  # 竖屏
        duration="10",           # 10秒
        quality="sd"             # 标清
    )


if __name__ == "__main__":
    main()
