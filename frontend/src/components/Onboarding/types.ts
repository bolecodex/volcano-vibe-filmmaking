// 引导步骤配置
export interface OnboardingStep {
  id: string;
  target: string;                              // CSS 选择器
  title: string;
  description: string;
  placement: 'top' | 'bottom' | 'left' | 'right';
  spotlightPadding?: number;                   // 高亮区域内边距
}

// 引导状态
export interface OnboardingState {
  isActive: boolean;
  currentStepIndex: number;
  targetRect: DOMRect | null;
  isTransitioning: boolean;                    // 是否正在切换步骤
}

// Context 类型
export interface OnboardingContextValue {
  state: OnboardingState;
  currentStep: OnboardingStep | null;
  totalSteps: number;
  startTour: () => void;
  nextStep: () => void;
  prevStep: () => void;
  skipTour: () => void;
  // 注册回调（供 Home 页面使用）
  registerAction: (key: string, fn: () => void) => void;
}

// 气泡位置
export interface TooltipPosition {
  top: number;
  left: number;
  arrowDirection: 'top' | 'bottom' | 'left' | 'right';
}
