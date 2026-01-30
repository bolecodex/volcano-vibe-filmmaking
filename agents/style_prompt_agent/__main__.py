"""
风格提示词生成 Agent - 命令行入口

使用 LangChain v1 的 create_agent 模式。

使用方法:
    python -m agents.style_prompt_agent <novel_file>
    
示例:
    python -m agents.style_prompt_agent test_novels/no1.md
    python -m agents.style_prompt_agent test_novels/no1.md --output style_output.md
    python -m agents.style_prompt_agent test_novels/no1.md --model gpt-4o
    python -m agents.style_prompt_agent test_novels/no1.md --stream
"""

import argparse
import sys
from pathlib import Path

from .agent import create_style_prompt_agent, run_agent_stream, run_agent
from core.config import create_llm, get_llm_config


def main():
    parser = argparse.ArgumentParser(
        description="根据小说内容生成美术风格提示词 (LangChain Agent 模式)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python -m agents.style_prompt_agent test_novels/no1.md
    python -m agents.style_prompt_agent test_novels/no1.md --output style.md
    python -m agents.style_prompt_agent test_novels/no1.md --model gpt-4o --quiet
    python -m agents.style_prompt_agent test_novels/no1.md --stream
        """,
    )
    
    parser.add_argument(
        "novel_file",
        type=str,
        help="小说文件路径 (支持 .txt, .md 格式)",
    )
    
    parser.add_argument(
        "-o", "--output",
        type=str,
        default=None,
        help="输出文件路径 (可选，默认仅打印到终端)",
    )
    
    parser.add_argument(
        "-m", "--model",
        type=str,
        default=None,
        help="指定使用的 LLM 模型 (可选)",
    )
    
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="安静模式，减少输出",
    )
    
    parser.add_argument(
        "-s", "--stream",
        action="store_true",
        help="启用流式输出",
    )
    
    args = parser.parse_args()
    
    # 检查文件是否存在
    novel_path = Path(args.novel_file)
    if not novel_path.exists():
        print(f"❌ 错误: 文件不存在 - {args.novel_file}")
        sys.exit(1)
    
    verbose = not args.quiet
    
    print("\n" + "=" * 60)
    print("🤖 StylePromptAgent (LangChain v1 模式)")
    print("=" * 60)
    
    # 读取文件内容
    content = novel_path.read_text(encoding="utf-8")
    if len(content) > 3000:
        content_preview = content[:3000] + "..."
    else:
        content_preview = content
    
    # 配置模型
    if args.model:
        from core.config import use_model
        use_model(args.model)
    
    llm = create_llm()
    config = get_llm_config()
    
    if verbose:
        print(f"\n[QUEUE] 当前配置:")
        print(f"   Provider: {config.provider}")
        print(f"   Model: {config.get_model_name()}")
        print(f"   文件: {novel_path}")
        print(f"   内容长度: {len(content)} 字符")
    
    # 创建 Agent
    agent = create_style_prompt_agent(
        model=llm,
        verbose=verbose,
        streaming=args.stream,
    )
    
    # 构建任务消息
    task_message = f"""请分析以下小说内容的风格，并从风格库中匹配最佳风格:

{content_preview}

请执行以下步骤:
1. 先加载这段小说内容
2. 执行完整的风格匹配 (run_style_matching)
3. 返回匹配结果"""

    # 调用 Agent
    try:
        if args.stream:
            # 流式输出模式
            print("\n" + "=" * 60)
            print("[QUEUE] Agent 回复 (流式输出):")
            print("=" * 60)
            
            response_chunks = []
            for chunk in run_agent_stream(task_message, agent=agent):
                print(chunk, end="", flush=True)
                response_chunks.append(chunk)
            
            response = "".join(response_chunks)
            print()  # 换行
        else:
            # 非流式输出模式
            response = run_agent(task_message, agent=agent)
            
            print("\n" + "=" * 60)
            print("[QUEUE] Agent 回复:")
            print("=" * 60)
            print(response)
        
        # 保存到文件
        if args.output:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(response, encoding="utf-8")
            print(f"\n[SAVE] 结果已保存到: {args.output}")
        
        print("\n[OK] 处理完成!")
        
    except Exception as e:
        print(f"\n❌ Agent 执行失败: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
