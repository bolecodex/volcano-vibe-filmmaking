#!/usr/bin/env python3
"""
将小说文件转换为 UTF-8 编码，并保留前 10 章
"""

import os
import re

def convert_and_truncate(file_path, max_chapters=10):
    """转换编码并截取前 N 章"""
    print(f"\n处理文件: {file_path}")
    
    # 读取原始字节
    with open(file_path, 'rb') as f:
        raw_data = f.read()
    
    # 尝试常见的中文编码
    content = None
    used_encoding = None
    for enc in ['utf-8', 'gb18030', 'gbk', 'gb2312']:
        try:
            content = raw_data.decode(enc)
            used_encoding = enc
            break
        except:
            continue
    
    if content is None:
        print(f"  错误: 无法解码文件")
        return False
    
    print(f"  检测到编码: {used_encoding}")
    print(f"  原始字数: {len(content)}")
    
    # 匹配章节标题的正则表达式
    # 支持: 第X章、第一章、Chapter X 等格式
    chapter_pattern = r'^(第[一二三四五六七八九十百千\d]+章|Chapter\s*\d+|第\d+节)'
    
    # 找到所有章节位置
    chapter_positions = []
    for match in re.finditer(chapter_pattern, content, re.MULTILINE | re.IGNORECASE):
        chapter_positions.append(match.start())
    
    print(f"  找到章节数: {len(chapter_positions)}")
    
    if len(chapter_positions) == 0:
        print(f"  警告: 未找到章节标记，保留全部内容")
        truncated_content = content
    elif len(chapter_positions) <= max_chapters:
        print(f"  章节数不足 {max_chapters}，保留全部内容")
        truncated_content = content
    else:
        # 截取到第 11 章开始位置（即保留前 10 章）
        end_pos = chapter_positions[max_chapters]
        truncated_content = content[:end_pos].rstrip()
        print(f"  保留前 {max_chapters} 章")
    
    print(f"  截取后字数: {len(truncated_content)}")
    
    # 以 UTF-8 编码写回
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(truncated_content)
    
    print(f"  已保存为 UTF-8 编码")
    return True

def main():
    # 前三本小说文件
    novels = [
        "test-xiaoshuo/《大唐第一家丁》作者：君如意.txt",
        "test-xiaoshuo/《末世之恐怖风暴》作者：古羲.txt",
        "test-xiaoshuo/《智能手表》作者：床上王爷.txt"
    ]
    
    print("=" * 50)
    print("小说编码转换工具 - 保留前 10 章")
    print("=" * 50)
    
    success_count = 0
    for novel in novels:
        if os.path.exists(novel):
            if convert_and_truncate(novel, max_chapters=10):
                success_count += 1
        else:
            print(f"\n文件不存在: {novel}")
    
    print("\n" + "=" * 50)
    print(f"处理完成: {success_count}/{len(novels)} 个文件")
    print("=" * 50)

if __name__ == "__main__":
    main()
