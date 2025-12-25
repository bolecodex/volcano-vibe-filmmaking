#!/usr/bin/env python3
"""
导出 LangSmith 单个 Trace 的完整调用树到 JSON 文件

用法:
    python scripts/export_langsmith_trace.py <run_id>
    
示例:
    python scripts/export_langsmith_trace.py d5bda3f4-9f38-4774-8ad5-7307d1f66239
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from langsmith import Client

# 加载环境变量
load_dotenv()

def serialize_run(run) -> dict:
    """将 Run 对象序列化为可 JSON 化的字典"""
    return {
        "id": str(run.id),
        "name": run.name,
        "run_type": run.run_type,
        "status": run.status,
        "inputs": run.inputs,
        "outputs": run.outputs,
        "error": run.error,
        "start_time": run.start_time.isoformat() if run.start_time else None,
        "end_time": run.end_time.isoformat() if run.end_time else None,
        "latency": run.latency,
        "total_tokens": run.total_tokens,
        "prompt_tokens": run.prompt_tokens,
        "completion_tokens": run.completion_tokens,
        "total_cost": run.total_cost,
        "extra": run.extra,
        "tags": run.tags,
        "feedback_stats": run.feedback_stats,
    }

def get_run_tree(client: Client, run_id: str, depth: int = 0) -> dict:
    """递归获取完整的调用树"""
    indent = "  " * depth
    run = client.read_run(run_id)
    print(f"{indent}├─ {run.name} ({run.run_type})")
    run_data = serialize_run(run)
    
    # 获取子 runs
    child_runs = list(client.list_runs(parent_run_id=run_id))
    if child_runs:
        # 按开始时间排序
        child_runs.sort(key=lambda r: r.start_time or datetime.min)
        run_data["children"] = [
            get_run_tree(client, str(child.id), depth + 1) for child in child_runs
        ]
    
    return run_data

def main():
    parser = argparse.ArgumentParser(description="导出 LangSmith Trace 到 JSON")
    parser.add_argument("run_id", help="要导出的 Run ID")
    parser.add_argument("-o", "--output", help="输出文件名（可选，默认自动生成）")
    args = parser.parse_args()
    
    # 检查 API Key（支持两种命名）
    api_key = os.getenv("LANGCHAIN_API_KEY") or os.getenv("LANGSMITH_API_KEY")
    if not api_key:
        print("错误: 请设置 LANGCHAIN_API_KEY 或 LANGSMITH_API_KEY 环境变量")
        sys.exit(1)
    
    client = Client(api_key=api_key)
    
    print(f"正在获取 Run: {args.run_id}")
    
    try:
        trace_tree = get_run_tree(client, args.run_id)
    except Exception as e:
        print(f"错误: 无法获取 Run - {e}")
        sys.exit(1)
    
    # 确定输出路径
    data_dir = Path(__file__).parent.parent / "data"
    data_dir.mkdir(exist_ok=True)
    
    if args.output:
        output_file = data_dir / args.output
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = data_dir / f"trace_{args.run_id[:8]}_{timestamp}.json"
    
    # 写入文件
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(trace_tree, f, ensure_ascii=False, indent=2, default=str)
    
    print(f"已导出到: {output_file}")
    print(f"根节点: {trace_tree['name']} ({trace_tree['run_type']})")
    print(f"状态: {trace_tree['status']}")
    print(f"耗时: {trace_tree['latency']:.2f}s" if trace_tree['latency'] else "耗时: N/A")

if __name__ == "__main__":
    main()
