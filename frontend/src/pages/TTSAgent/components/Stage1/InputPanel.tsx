/**
 * 阶段一：输入面板组件
 */

import { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Wand2, Loader2, Sparkles, X, MessageSquareText } from 'lucide-react';

interface InputPanelProps {
  onSubmit: (input: string) => Promise<void>;
  onCancel?: () => void;
  isLoading: boolean;
  isAnalyzing?: boolean;
  streamingContent?: string;
}

// 示例主题 - 多种输入类型
const examples = [
  // 类型1: 简单主题词
  {
    label: '📝 主题词',
    content: `科幻冒险故事`,
  },
  // 类型2: 小说片段（带描写）
  {
    label: '📖 小说片段',
    content: `夜色如墨，李明独自站在天台边缘，城市的霓虹灯在他脚下闪烁。

"你不应该来这里。"身后传来一个低沉的声音。

李明没有回头，嘴角浮现一丝苦笑："三年了，我一直在等这一天。"

那人缓缓走近，月光照亮了他的脸——是张伟，李明曾经最信任的兄弟。

"事情不是你想的那样。"张伟的声音有些颤抖，"当年...我也是被逼无奈。"

李明终于转过身，目光如刀："被逼无奈？那我父亲的死，也是被逼无奈吗？"`,
  },
  // 类型3: 纯对话
  {
    label: '💬 纯对话',
    content: `甲：你听说了吗？公司要裁员了。
乙：真的假的？消息可靠吗？
甲：HR部门的人透露的，应该八九不离十。
乙：那我们部门会受影响吗？
甲：不好说，听说主要是砍业务线。
乙：唉，这年头工作真不好找。
甲：是啊，还是多存点钱保险。`,
  },
  // 类型4: 独白/旁白
  {
    label: '🎭 独白旁白',
    content: `旁白：公元2157年，地球已不再适合人类居住。最后一艘方舟飞船正在进行最终的起航准备。

船长（内心独白）：这是人类最后的希望了。四百年的准备，三代人的牺牲，就为了今天这一刻。我不能失败，绝对不能。

旁白：倒计时开始，所有人屏住了呼吸。

船长：启动主引擎！
副官：主引擎启动，一切正常。
船长（内心独白）：再见了，地球。我们一定会找到新家园的。`,
  },
  // 类型5: 剧本格式
  {
    label: '🎬 剧本格式',
    content: `【场景：咖啡厅内，午后阳光透过玻璃窗洒落】

（女主角小雨坐在靠窗位置，不安地搅动咖啡）

小雨：（看表）他怎么还没来...

（门铃响起，男主角阿杰推门而入，神色匆忙）

阿杰：（喘着气）对不起，路上堵车了。

小雨：（冷淡地）没关系，我也刚到。

阿杰：（察觉气氛不对）你...是不是有什么话要跟我说？

小雨：（深呼吸）阿杰，我们...分手吧。

【BGM渐强，镜头特写阿杰震惊的表情】`,
  },
  // 类型6: 广播稿/新闻播报
  {
    label: '📻 播报稿',
    content: `主播：各位听众朋友们，大家好！欢迎收听今天的早间新闻。

主播：首先来关注今天的头条。据气象台消息，受冷空气影响，我市今明两天将迎来大幅降温，最低气温将降至零下五度，请市民朋友们注意防寒保暖。

主播：接下来是一则科技新闻。我国自主研发的新一代量子计算机在昨天成功完成了一百万次运算测试，这标志着我国在量子计算领域取得了重大突破。

主播：以上就是今天的主要新闻，稍后我们将为您带来详细报道。`,
  },
  // 类型7: 有声书/故事
  {
    label: '📚 有声故事',
    content: `从前，在一个遥远的王国里，住着一位善良的公主。她有一头金色的长发，和一双像星星一样明亮的眼睛。

每天清晨，公主都会来到王宫的花园里，和小动物们一起玩耍。小鸟会落在她的肩头唱歌，蝴蝶会围着她翩翩起舞。

有一天，一个神秘的旅人来到了王国。他告诉公主，在遥远的北方，有一座被冰封的城堡，城堡里藏着能够拯救世界的宝物。

公主决定踏上寻宝的旅程。她收拾好行囊，告别了父王母后，骑上白马，向着北方出发了。`,
  },
  // 类型8: 多人会议
  {
    label: '👥 会议记录',
    content: `主持人：好的，今天的产品周会正式开始。首先请产品经理汇报一下本周进度。

产品经理：好的。本周我们完成了用户反馈系统的需求文档，已经提交给技术部评审。

技术总监：我看了文档，有几个技术实现上的问题需要讨论一下。

产品经理：没问题，会后我们单独对一下。

运营总监：我这边有个紧急需求，双十一活动页面需要在下周上线。

主持人：这个需求需要排期吗？

技术总监：需要评估一下工作量，今天下午给结论。

主持人：好的，那我们继续下一个议题。`,
  },
];

export default function InputPanel({ 
  onSubmit, 
  onCancel,
  isLoading, 
  isAnalyzing = false,
  streamingContent = '',
}: InputPanelProps) {
  const [input, setInput] = useState('');
  const streamingRef = useRef<HTMLDivElement>(null);

  // 自动滚动到流式内容底部
  useEffect(() => {
    if (streamingRef.current && streamingContent) {
      streamingRef.current.scrollTop = streamingRef.current.scrollHeight;
    }
  }, [streamingContent]);

  const handleSubmit = async () => {
    if (!input.trim() || isLoading) return;
    await onSubmit(input.trim());
  };

  const handleExample = (content: string) => {
    setInput(content);
  };

  const handleCancel = () => {
    onCancel?.();
  };

  return (
    <div className="w-full h-full flex flex-col">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex-1 bg-white/[0.02] rounded-2xl border border-white/5 p-6 flex flex-col"
      >
        {/* 标题行 - 左对齐，紧凑 */}
        <div className="flex items-center gap-3 mb-4">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-pink-500/20 to-rose-500/20 
                        flex items-center justify-center flex-shrink-0">
            <Sparkles size={20} className="text-pink-400" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-white">输入内容</h2>
            <p className="text-xs text-gray-500">
              输入主题、对话或长文，AI 将自动分析并生成对话列表
            </p>
          </div>
        </div>

        {/* 输入框 - 填充可用空间 */}
        <div className="flex-1 mb-4 min-h-[120px]">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="请输入主题（如：职场面试）、对话内容或长文..."
            disabled={isAnalyzing}
            className="w-full h-full px-4 py-3 bg-white/5 border border-white/10 rounded-xl
                     text-gray-200 placeholder:text-gray-600 resize-none
                     focus:outline-none focus:border-pink-500/30 focus:ring-2 focus:ring-pink-500/10
                     transition-all disabled:opacity-50"
          />
        </div>

        {/* 分析中状态 - 带流式输出展示 */}
        <AnimatePresence>
          {isAnalyzing && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 'auto' }}
              exit={{ opacity: 0, height: 0 }}
              className="mb-6"
            >
              <div className="p-5 bg-black/40 rounded-xl border border-pink-500/20 backdrop-blur-sm">
                {/* 顶部状态栏 */}
                <div className="flex items-center gap-3 mb-4 pb-3 border-b border-white/5">
                  <div className="relative">
                    <div className="w-8 h-8 rounded-full bg-gradient-to-br from-pink-500/20 to-rose-500/20 
                                  flex items-center justify-center">
                      <MessageSquareText size={16} className="text-pink-400" />
                    </div>
                    <span className="absolute -bottom-0.5 -right-0.5 w-2.5 h-2.5 rounded-full bg-pink-500 animate-pulse" />
                  </div>
                  <div className="flex-1">
                    <p className="text-sm font-medium text-gray-200">AI 正在分析您的输入</p>
                    <p className="text-xs text-gray-500">识别输入类型并生成对话列表...</p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-pink-500 animate-pulse" />
                    <span className="w-1.5 h-1.5 rounded-full bg-pink-500/60 animate-pulse" style={{ animationDelay: '150ms' }} />
                    <span className="w-1.5 h-1.5 rounded-full bg-pink-500/30 animate-pulse" style={{ animationDelay: '300ms' }} />
                  </div>
                </div>
                
                {/* 流式内容展示区 */}
                <div 
                  ref={streamingRef}
                  className="min-h-[120px] max-h-[280px] overflow-y-auto rounded-lg bg-black/30 p-4
                           font-mono text-sm leading-relaxed custom-scrollbar"
                >
                  {streamingContent ? (
                    <motion.div
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      className="text-gray-300 whitespace-pre-wrap break-words"
                    >
                      {streamingContent}
                      <span className="inline-block w-2 h-4 ml-0.5 bg-pink-400 animate-pulse" />
                    </motion.div>
                  ) : (
                    <div className="flex items-center justify-center h-full gap-2 text-gray-500">
                      <Loader2 size={16} className="animate-spin text-pink-400/60" />
                      <span className="text-xs">等待响应...</span>
                    </div>
                  )}
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* 底部操作区 - 示例标签和按钮在同一行 */}
        <div className="flex items-end gap-4 flex-shrink-0">
          {/* 示例标签 */}
          {!isAnalyzing && (
            <div className="flex-1 min-w-0">
              <p className="text-xs text-gray-500 mb-2">快速示例：</p>
              <div className="flex flex-wrap gap-2">
                {examples.map((example) => (
                  <button
                    key={example.label}
                    onClick={() => handleExample(example.content)}
                    className="px-3 py-1.5 text-xs text-gray-400 bg-white/5 
                             hover:bg-white/10 hover:text-white rounded-lg 
                             border border-white/5 transition-all"
                  >
                    {example.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* 按钮区 */}
          <div className="flex-shrink-0">
            {isAnalyzing ? (
              <motion.button
                whileHover={{ scale: 1.01 }}
                whileTap={{ scale: 0.99 }}
                onClick={handleCancel}
                className="px-8 py-3 bg-gray-700 text-white font-medium rounded-xl
                         hover:bg-gray-600 transition-all
                         flex items-center justify-center gap-2"
              >
                <X size={18} />
                取消分析
              </motion.button>
            ) : (
              <motion.button
                whileHover={{ scale: 1.01 }}
                whileTap={{ scale: 0.99 }}
                onClick={handleSubmit}
                disabled={!input.trim() || isLoading}
                className="px-8 py-3 bg-gradient-to-r from-pink-500 to-rose-500 
                         text-white font-medium rounded-xl
                         hover:from-pink-400 hover:to-rose-400 transition-all
                         shadow-lg shadow-pink-500/20
                         disabled:opacity-50 disabled:cursor-not-allowed
                         flex items-center justify-center gap-2"
              >
                {isLoading ? (
                  <>
                    <Loader2 size={18} className="animate-spin" />
                    分析中...
                  </>
                ) : (
                  <>
                    <Wand2 size={18} />
                    开始分析
                  </>
                )}
              </motion.button>
            )}
          </div>
        </div>
      </motion.div>
    </div>
  );
}
