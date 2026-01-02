"""
测试 LLM 配置是否正常工作
"""

import sys
sys.path.insert(0, "/Users/m007/codes/novel_split")

from core.config.llm_config import (
    LLMConfig,
    get_llm_config,
    create_llm,
    use_model,
    list_available_models,
    UNIFIED_BASE_URL,
    UNIFIED_API_KEY,
    DEFAULT_MODEL,
    AVAILABLE_MODELS,
)


def test_config():
    """测试配置是否正确"""
    print("=" * 60)
    print("测试 LLM 配置")
    print("=" * 60)
    
    print(f"\n📍 统一 API 地址: {UNIFIED_BASE_URL}")
    print(f"🔑 API 密钥: {UNIFIED_API_KEY[:20]}...")
    print(f"📦 默认模型: {DEFAULT_MODEL}")
    print(f"📋 可用模型: {AVAILABLE_MODELS}")
    
    # 测试配置创建
    config = get_llm_config()
    print(f"\n✅ 当前配置: {config}")
    

def test_model(model_name: str):
    """测试指定模型是否可用"""
    print(f"\n{'='*60}")
    print(f"测试模型: {model_name}")
    print("=" * 60)
    
    try:
        # 切换到指定模型
        config = use_model(model_name)
        print(f"📍 配置: {config}")
        
        # 创建 LLM 实例
        llm = create_llm()
        print(f"✅ LLM 实例创建成功: {type(llm).__name__}")
        
        # 发送测试请求
        print(f"📤 发送测试请求...")
        response = llm.invoke("你好，请用一句话介绍自己。")
        
        # 获取响应内容
        if hasattr(response, 'content'):
            content = response.content
        else:
            content = str(response)
        
        print(f"📥 响应内容: {content[:200]}..." if len(content) > 200 else f"📥 响应内容: {content}")
        print(f"✅ 模型 {model_name} 测试通过!")
        return True
        
    except Exception as e:
        print(f"❌ 模型 {model_name} 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主测试函数"""
    # 显示配置信息
    test_config()
    
    # 测试所有可用模型
    results = {}
    for model in AVAILABLE_MODELS:
        results[model] = test_model(model)
    
    # 汇总结果
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    
    for model, success in results.items():
        status = "✅ 通过" if success else "❌ 失败"
        print(f"  {model}: {status}")
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    print(f"\n总计: {passed}/{total} 个模型测试通过")
    
    return all(results.values())


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

