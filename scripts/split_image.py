"""
图片切分脚本
将一张2x2网格图片切分成四张独立的图片
"""

from PIL import Image
import os
import sys


def split_image_into_four(input_path: str, output_dir: str = None) -> list[str]:
    """
    将一张2x2网格图片切分成四张图片
    
    Args:
        input_path: 输入图片路径
        output_dir: 输出目录，默认为输入图片所在目录
        
    Returns:
        生成的四张图片的路径列表
    """
    # 打开图片
    img = Image.open(input_path)
    width, height = img.size
    
    print(f"原始图片尺寸: {width} x {height}")
    
    # 计算每张子图的尺寸
    half_width = width // 2
    half_height = height // 2
    
    print(f"每张子图尺寸: {half_width} x {half_height}")
    
    # 设置输出目录
    if output_dir is None:
        output_dir = os.path.dirname(input_path)
    
    # 确保输出目录存在
    os.makedirs(output_dir, exist_ok=True)
    
    # 获取原始文件名（不含扩展名）
    base_name = os.path.splitext(os.path.basename(input_path))[0]
    
    # 定义四个区域的裁剪坐标 (left, upper, right, lower)
    regions = {
        "top_left": (0, 0, half_width, half_height),
        "top_right": (half_width, 0, width, half_height),
        "bottom_left": (0, half_height, half_width, height),
        "bottom_right": (half_width, half_height, width, height),
    }
    
    output_paths = []
    
    for name, box in regions.items():
        # 裁剪图片
        cropped = img.crop(box)
        
        # 生成输出文件名
        output_path = os.path.join(output_dir, f"{base_name}_{name}.jpg")
        
        # 保存图片
        cropped.save(output_path, "JPEG", quality=95)
        
        print(f"已保存: {output_path}")
        output_paths.append(output_path)
    
    return output_paths


def main():
    # 测试图片路径
    input_image = "/Users/x013/.gemini/antigravity/brain/9ab52e5f-a06b-48e2-972c-d0af5a03fcf2/uploaded_image_1767617079245.jpg"
    
    # 输出目录
    output_directory = "/Users/x013/Desktop/project/novel_split/output/split_images"
    
    print("=" * 50)
    print("开始切分图片...")
    print("=" * 50)
    
    try:
        output_paths = split_image_into_four(input_image, output_directory)
        
        print("=" * 50)
        print("切分完成！生成的图片:")
        for path in output_paths:
            print(f"  - {path}")
        print("=" * 50)
        
    except Exception as e:
        print(f"错误: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
