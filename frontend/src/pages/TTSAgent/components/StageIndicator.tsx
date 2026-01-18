/**
 * 阶段进度指示器组件
 */

import { motion } from 'framer-motion';
import { Check, MessageSquare, Mic2, Volume2 } from 'lucide-react';
import type { Stage, SessionStatus } from '../types/tts';

interface StageIndicatorProps {
  currentStage: Stage;
  status: SessionStatus;
}

interface StageConfig {
  stage: Stage;
  label: string;
  icon: React.ReactNode;
}

const stages: StageConfig[] = [
  { stage: 1, label: '对话分析', icon: <MessageSquare size={16} /> },
  { stage: 2, label: '音色匹配', icon: <Mic2 size={16} /> },
  { stage: 3, label: '语音合成', icon: <Volume2 size={16} /> },
];

export default function StageIndicator({ currentStage, status }: StageIndicatorProps) {
  const getStageStatus = (stage: Stage): 'pending' | 'active' | 'completed' => {
    if (stage < currentStage) return 'completed';
    if (stage === currentStage) {
      // 检查是否在进行中
      if (stage === 1 && ['analyzing'].includes(status)) return 'active';
      if (stage === 2 && ['matching'].includes(status)) return 'active';
      if (stage === 3 && ['synthesizing'].includes(status)) return 'active';
      // 如果当前阶段完成
      if (stage === 1 && ['dialogue_ready', 'matching', 'voice_ready', 'synthesizing', 'completed'].includes(status)) return 'completed';
      if (stage === 2 && ['voice_ready', 'synthesizing', 'completed'].includes(status)) return 'completed';
      if (stage === 3 && status === 'completed') return 'completed';
      return 'active';
    }
    return 'pending';
  };

  return (
    <div className="flex items-center justify-center gap-4">
      {stages.map((stageConfig, index) => {
        const stageStatus = getStageStatus(stageConfig.stage);
        const isLast = index === stages.length - 1;

        return (
          <div key={stageConfig.stage} className="flex items-center gap-4">
            {/* 阶段节点 */}
            <motion.div
              initial={{ scale: 0.8, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              transition={{ delay: index * 0.1 }}
              className="flex items-center gap-3"
            >
              {/* 图标 */}
              <div
                className={`w-10 h-10 rounded-xl flex items-center justify-center transition-all ${
                  stageStatus === 'completed'
                    ? 'bg-emerald-500/20 text-emerald-400'
                    : stageStatus === 'active'
                    ? 'bg-pink-500/20 text-pink-400 ring-2 ring-pink-500/30'
                    : 'bg-white/5 text-gray-600'
                }`}
              >
                {stageStatus === 'completed' ? (
                  <Check size={18} />
                ) : (
                  stageConfig.icon
                )}
              </div>

              {/* 标签 */}
              <div>
                <span
                  className={`text-sm font-medium ${
                    stageStatus === 'completed'
                      ? 'text-emerald-400'
                      : stageStatus === 'active'
                      ? 'text-white'
                      : 'text-gray-600'
                  }`}
                >
                  {stageConfig.label}
                </span>
                {stageStatus === 'active' && (
                  <div className="text-xs text-gray-500 mt-0.5">
                    {status === 'analyzing' && '分析中...'}
                    {status === 'dialogue_ready' && '待确认'}
                    {status === 'matching' && '匹配中...'}
                    {status === 'voice_ready' && '待确认'}
                    {status === 'synthesizing' && '合成中...'}
                    {status === 'completed' && '已完成'}
                  </div>
                )}
              </div>
            </motion.div>

            {/* 连接线 */}
            {!isLast && (
              <div className="flex items-center">
                <motion.div
                  initial={{ scaleX: 0 }}
                  animate={{ scaleX: 1 }}
                  transition={{ delay: index * 0.1 + 0.2 }}
                  className={`w-16 h-0.5 origin-left ${
                    stageStatus === 'completed'
                      ? 'bg-emerald-500/50'
                      : 'bg-white/10'
                  }`}
                />
                <div
                  className={`w-2 h-2 rounded-full ${
                    stageStatus === 'completed'
                      ? 'bg-emerald-500/50'
                      : 'bg-white/10'
                  }`}
                />
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
