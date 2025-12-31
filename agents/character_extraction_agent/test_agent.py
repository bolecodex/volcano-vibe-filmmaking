"""
测试 CharacterExtractionAgent
"""
import sys
sys.path.insert(0, '/Users/x013/novel_split')

from agents.character_extraction_agent import CharacterExtractionAgent

# 测试用小说文本
TEST_NOVEL_TEXT = """
第一章 初遇

清晨的阳光透过窗帘洒进屋内，林小雨揉了揉惺忪的睡眼，从床上坐起来。她今年二十三岁，一头乌黑的长发披在肩上，五官清秀，肤白如雪。

"小雨，起床了没？"门外传来妈妈王秀兰的声音。

"起了起了！"林小雨应了一声，开始穿衣服。

今天是她入职新公司的第一天。换上那条深蓝色的职业裙，她对着镜子整理了一下，满意地点了点头。

来到客厅，父亲林建国正在看报纸。他是个五十多岁的中年男人，头发已经有些花白，但精神矍铄。

"爸，我走了。"林小雨说道。

"路上注意安全。"林建国放下报纸，慈祥地看着女儿，"第一天上班，好好表现。"

到了公司，林小雨见到了她的直属上司——技术部经理张浩。张浩三十出头，身材高大，五官棱角分明，戴着一副金丝眼镜，看起来干练而儒雅。

"你就是林小雨？"张浩站起身来，"欢迎加入我们团队。"

"张经理好，我会努力工作的。"林小雨微微鞠躬。

张浩笑了笑："不用那么拘谨，叫我张哥就行。"
"""


def main():
    print("=" * 60)
    print("🎭 CharacterExtractionAgent 测试")
    print("=" * 60)
    
    # 初始化Agent
    agent = CharacterExtractionAgent(
        style="写实",
        verbose=True
    )
    
    print("\n📖 测试文本预览:")
    print(TEST_NOVEL_TEXT[:200] + "...")
    
    print("\n" + "=" * 60)
    print("▶ 开始两步流程测试 (提取角色 + 生成绘画提示词)")
    print("=" * 60)
    
    # 执行两步流程
    result = agent.process(TEST_NOVEL_TEXT)
    
    # 输出结果
    print("\n" + "-" * 40)
    print("📋 步骤1: 角色信息JSON")
    print("-" * 40)
    print(result.characters_json)
    
    print("\n" + "-" * 40)
    print("🎨 步骤2: 绘画提示词")
    print("-" * 40)
    print(result.art_prompts)
    
    print("\n" + "-" * 40)
    print(f"📊 共提取 {len(result.characters)} 个角色:")
    print("-" * 40)
    for char in result.characters:
        print(f"  • {char.name} ({char.gender})")
        if char.aliases:
            print(f"    别名: {', '.join(char.aliases)}")
        if char.appearance:
            print(f"    外貌: {char.appearance}")
    
    print("\n" + "=" * 60)
    print("✅ 测试完成!")
    print("=" * 60)


if __name__ == "__main__":
    main()
