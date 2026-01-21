import { useMemo, useRef, useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { ChevronLeft, ChevronRight, X } from 'lucide-react';
import { useOnboarding } from './OnboardingProvider';
import type { TooltipPosition } from './types';

const TOOLTIP_WIDTH = 320;
const TOOLTIP_GAP = 16;
const VIEWPORT_PADDING = 16;

export default function OnboardingTooltip() {
  const { state, currentStep, totalSteps, nextStep, prevStep, skipTour } = useOnboarding();
  const { targetRect, currentStepIndex } = state;
  const tooltipRef = useRef<HTMLDivElement>(null);
  const [tooltipHeight, setTooltipHeight] = useState(180);

  // 获取实际 tooltip 高度
  useEffect(() => {
    if (tooltipRef.current) {
      setTooltipHeight(tooltipRef.current.offsetHeight);
    }
  }, [currentStep]);

  // 计算气泡位置
  const position = useMemo((): TooltipPosition | null => {
    if (!targetRect || !currentStep) return null;

    const padding = currentStep.spotlightPadding ?? 8;
    const spotlightRect = {
      top: targetRect.top - padding,
      left: targetRect.left - padding,
      right: targetRect.right + padding,
      bottom: targetRect.bottom + padding,
      width: targetRect.width + padding * 2,
      height: targetRect.height + padding * 2,
    };

    const viewport = {
      width: window.innerWidth,
      height: window.innerHeight,
    };

    let top = 0;
    let left = 0;
    let arrowDirection: 'top' | 'bottom' | 'left' | 'right' = 'top';
    const placement = currentStep.placement;

    // 计算各个方向的位置
    switch (placement) {
      case 'bottom':
        top = spotlightRect.bottom + TOOLTIP_GAP;
        left = spotlightRect.left + spotlightRect.width / 2 - TOOLTIP_WIDTH / 2;
        arrowDirection = 'top';
        break;
      case 'top':
        top = spotlightRect.top - tooltipHeight - TOOLTIP_GAP;
        left = spotlightRect.left + spotlightRect.width / 2 - TOOLTIP_WIDTH / 2;
        arrowDirection = 'bottom';
        break;
      case 'left':
        top = spotlightRect.top + spotlightRect.height / 2 - tooltipHeight / 2;
        left = spotlightRect.left - TOOLTIP_WIDTH - TOOLTIP_GAP;
        arrowDirection = 'right';
        break;
      case 'right':
        top = spotlightRect.top + spotlightRect.height / 2 - tooltipHeight / 2;
        left = spotlightRect.right + TOOLTIP_GAP;
        arrowDirection = 'left';
        break;
    }

    // 边界约束
    if (left < VIEWPORT_PADDING) {
      left = VIEWPORT_PADDING;
    }
    if (left + TOOLTIP_WIDTH > viewport.width - VIEWPORT_PADDING) {
      left = viewport.width - TOOLTIP_WIDTH - VIEWPORT_PADDING;
    }
    if (top < VIEWPORT_PADDING) {
      top = VIEWPORT_PADDING;
    }
    if (top + tooltipHeight > viewport.height - VIEWPORT_PADDING) {
      top = viewport.height - tooltipHeight - VIEWPORT_PADDING;
    }

    return { top, left, arrowDirection };
  }, [targetRect, currentStep, tooltipHeight]);

  if (!position || !currentStep) return null;

  const isFirstStep = currentStepIndex === 0;
  const isLastStep = currentStepIndex === totalSteps - 1;

  return (
    <motion.div
      ref={tooltipRef}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: 8 }}
      transition={{ duration: 0.2 }}
      className="absolute z-[10000]"
      style={{
        top: position.top,
        left: position.left,
        width: TOOLTIP_WIDTH,
        pointerEvents: 'all',
      }}
    >
      {/* 气泡卡片 */}
      <div
        className="bg-[#1e1e22] border border-[#2dd4bf]/30 rounded-xl overflow-hidden"
        style={{
          boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.5), 0 0 30px rgba(45, 212, 191, 0.15)',
        }}
      >
        {/* 关闭按钮 */}
        <button
          onClick={skipTour}
          className="absolute top-3 right-3 p-1 text-gray-500 hover:text-white 
                     hover:bg-white/5 rounded transition-colors"
        >
          <X size={16} />
        </button>

        {/* 标题 */}
        <div className="px-4 pt-4 pb-2 pr-10">
          <h3 className="text-base font-semibold text-white">
            {currentStep.title}
          </h3>
        </div>

        {/* 描述 */}
        <div className="px-4 pb-4">
          <p className="text-sm text-gray-400 leading-relaxed">
            {currentStep.description}
          </p>
        </div>

        {/* 底部操作栏 */}
        <div className="px-4 py-3 border-t border-white/[0.06] flex items-center justify-between">
          {/* 进度指示器 */}
          <div className="flex items-center gap-1.5">
            {Array.from({ length: totalSteps }).map((_, index) => (
              <div
                key={index}
                className={`w-2 h-2 rounded-full transition-colors ${
                  index === currentStepIndex
                    ? 'bg-[#2dd4bf]'
                    : index < currentStepIndex
                    ? 'bg-[#2dd4bf]/50'
                    : 'bg-gray-600'
                }`}
              />
            ))}
          </div>

          {/* 操作按钮 */}
          <div className="flex items-center gap-2">
            {!isFirstStep && (
              <button
                onClick={prevStep}
                className="flex items-center gap-1 px-3 py-1.5 text-xs text-gray-400 
                           bg-[#2a2a2e] border border-white/[0.08] rounded-md
                           hover:text-white hover:bg-[#333338] transition-colors"
              >
                <ChevronLeft size={14} />
                上一步
              </button>
            )}
            <button
              onClick={nextStep}
              className="flex items-center gap-1 px-4 py-1.5 text-xs font-medium
                         bg-[#2dd4bf] hover:bg-[#14b8a6] text-black rounded-md transition-colors"
            >
              {isLastStep ? '完成' : '下一步'}
              {!isLastStep && <ChevronRight size={14} />}
            </button>
          </div>
        </div>
      </div>

      {/* 箭头 - 根据方向显示 */}
      <Arrow direction={position.arrowDirection} targetRect={targetRect!} tooltipLeft={position.left} />
    </motion.div>
  );
}

// 箭头组件
function Arrow({ 
  direction, 
  targetRect,
  tooltipLeft,
}: { 
  direction: 'top' | 'bottom' | 'left' | 'right';
  targetRect: DOMRect;
  tooltipLeft: number;
}) {
  // 计算箭头在气泡上的相对位置，使其指向目标中心
  const targetCenterX = targetRect.left + targetRect.width / 2;
  const arrowOffset = Math.max(16, Math.min(TOOLTIP_WIDTH - 16, targetCenterX - tooltipLeft));

  const baseStyle = {
    position: 'absolute' as const,
    width: 12,
    height: 12,
    background: '#1e1e22',
    border: '1px solid rgba(45, 212, 191, 0.3)',
    transform: 'rotate(45deg)',
  };

  switch (direction) {
    case 'top':
      return (
        <div
          style={{
            ...baseStyle,
            top: -6,
            left: arrowOffset - 6,
            borderRight: 'none',
            borderBottom: 'none',
          }}
        />
      );
    case 'bottom':
      return (
        <div
          style={{
            ...baseStyle,
            bottom: -6,
            left: arrowOffset - 6,
            borderLeft: 'none',
            borderTop: 'none',
          }}
        />
      );
    case 'left':
      return (
        <div
          style={{
            ...baseStyle,
            left: -6,
            top: '50%',
            marginTop: -6,
            borderRight: 'none',
            borderTop: 'none',
          }}
        />
      );
    case 'right':
      return (
        <div
          style={{
            ...baseStyle,
            right: -6,
            top: '50%',
            marginTop: -6,
            borderLeft: 'none',
            borderBottom: 'none',
          }}
        />
      );
    default:
      return null;
  }
}
