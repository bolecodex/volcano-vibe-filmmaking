import { createPortal } from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { useOnboarding } from './OnboardingProvider';
import OnboardingTooltip from './OnboardingTooltip';

export default function OnboardingOverlay() {
  const { state, currentStep } = useOnboarding();
  const { targetRect, isTransitioning } = state;

  // 计算高亮区域
  const padding = currentStep?.spotlightPadding ?? 8;
  const spotlight = targetRect ? {
    x: targetRect.left - padding,
    y: targetRect.top - padding,
    width: targetRect.width + padding * 2,
    height: targetRect.height + padding * 2,
  } : null;

  const content = (
    <AnimatePresence>
      {state.isActive && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2 }}
          className="fixed inset-0 z-[9999]"
        >
          {/* 全屏遮罩层 - 阻止所有交互 */}
          <div
            className="absolute inset-0"
            onClick={(e) => e.stopPropagation()}
            onMouseDown={(e) => e.stopPropagation()}
            onPointerDown={(e) => e.stopPropagation()}
            style={{ pointerEvents: 'all' }}
          />

          {/* SVG 遮罩层 - 带镂空高亮 */}
          <svg
            className="absolute inset-0 w-full h-full"
            style={{ pointerEvents: 'none' }}
          >
            <defs>
              <mask id="onboarding-spotlight-mask">
                {/* 白色区域 = 显示遮罩 */}
                <rect x="0" y="0" width="100%" height="100%" fill="white" />
                {/* 黑色区域 = 镂空（透明） */}
                {spotlight && !isTransitioning && (
                  <motion.rect
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    x={spotlight.x}
                    y={spotlight.y}
                    width={spotlight.width}
                    height={spotlight.height}
                    rx="8"
                    fill="black"
                  />
                )}
              </mask>
            </defs>
            
            {/* 半透明遮罩 */}
            <rect
              x="0"
              y="0"
              width="100%"
              height="100%"
              fill="rgba(0, 0, 0, 0.35)"
              mask="url(#onboarding-spotlight-mask)"
            />
          </svg>

          {/* 高亮边框 */}
          {spotlight && !isTransitioning && (
            <motion.div
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.2, delay: 0.1 }}
              className="absolute pointer-events-none"
              style={{
                top: spotlight.y,
                left: spotlight.x,
                width: spotlight.width,
                height: spotlight.height,
                borderRadius: 8,
                border: '2px solid #2dd4bf',
                boxShadow: '0 0 20px rgba(45, 212, 191, 0.3)',
              }}
            />
          )}

          {/* 引导气泡 */}
          {currentStep && targetRect && !isTransitioning && (
            <OnboardingTooltip />
          )}
        </motion.div>
      )}
    </AnimatePresence>
  );

  // 使用 Portal 渲染到 body
  return createPortal(content, document.body);
}
