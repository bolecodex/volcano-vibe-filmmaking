import { createContext, useContext, useState, useCallback, useEffect, useRef, ReactNode } from 'react';
import type { OnboardingState, OnboardingContextValue } from './types';
import { ONBOARDING_STEPS, ONBOARDING_STORAGE_KEY, ONBOARDING_VERSION } from './steps';
import OnboardingOverlay from './OnboardingOverlay';

const OnboardingContext = createContext<OnboardingContextValue | null>(null);

// 等待元素出现
function waitForElement(selector: string, timeout: number = 3000): Promise<Element | null> {
  return new Promise((resolve) => {
    const element = document.querySelector(selector);
    if (element) {
      resolve(element);
      return;
    }

    const observer = new MutationObserver(() => {
      const el = document.querySelector(selector);
      if (el) {
        observer.disconnect();
        resolve(el);
      }
    });

    observer.observe(document.body, { childList: true, subtree: true });

    setTimeout(() => {
      observer.disconnect();
      resolve(null);
    }, timeout);
  });
}

export function OnboardingProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<OnboardingState>({
    isActive: false,
    currentStepIndex: 0,
    targetRect: null,
    isTransitioning: false,
  });

  // 存储注册的回调
  const actionsRef = useRef<Map<string, () => void>>(new Map());
  const hasStartedRef = useRef(false);

  // 检查是否需要显示引导
  const shouldShowOnboarding = useCallback(() => {
    const stored = localStorage.getItem(ONBOARDING_STORAGE_KEY);
    return stored !== ONBOARDING_VERSION;
  }, []);

  // 更新目标元素位置
  const updateTargetRect = useCallback(() => {
    if (!state.isActive) return;
    
    const currentStep = ONBOARDING_STEPS[state.currentStepIndex];
    if (!currentStep) return;

    const target = document.querySelector(currentStep.target);
    if (target) {
      const rect = target.getBoundingClientRect();
      setState(prev => ({ ...prev, targetRect: rect }));
    }
  }, [state.isActive, state.currentStepIndex]);

  // 监听窗口变化，更新位置
  useEffect(() => {
    if (!state.isActive) return;

    updateTargetRect();

    window.addEventListener('resize', updateTargetRect);
    window.addEventListener('scroll', updateTargetRect, true);

    // MutationObserver 监听 DOM 变化
    const observer = new MutationObserver(() => {
      requestAnimationFrame(updateTargetRect);
    });
    observer.observe(document.body, { childList: true, subtree: true, attributes: true });

    return () => {
      window.removeEventListener('resize', updateTargetRect);
      window.removeEventListener('scroll', updateTargetRect, true);
      observer.disconnect();
    };
  }, [state.isActive, state.currentStepIndex, updateTargetRect]);

  // 开始引导
  const startTour = useCallback(() => {
    setState({
      isActive: true,
      currentStepIndex: 0,
      targetRect: null,
      isTransitioning: false,
    });
    
    // 延迟获取第一个元素位置
    requestAnimationFrame(() => {
      const firstStep = ONBOARDING_STEPS[0];
      const target = document.querySelector(firstStep.target);
      if (target) {
        setState(prev => ({ ...prev, targetRect: target.getBoundingClientRect() }));
      }
    });
  }, []);

  // 下一步
  const nextStep = useCallback(async () => {
    const nextIndex = state.currentStepIndex + 1;

    if (nextIndex >= ONBOARDING_STEPS.length) {
      // 完成引导
      localStorage.setItem(ONBOARDING_STORAGE_KEY, ONBOARDING_VERSION);
      setState(prev => ({ ...prev, isActive: false }));
      return;
    }

    setState(prev => ({ ...prev, isTransitioning: true }));

    const nextStepConfig = ONBOARDING_STEPS[nextIndex];

    // 执行步骤切换前的回调
    // Step 2 -> Step 3: 打开设置弹窗
    if (nextStepConfig.id === 'api-key') {
      const openSettings = actionsRef.current.get('openSettings');
      if (openSettings) {
        openSettings();
        await new Promise(resolve => setTimeout(resolve, 400));
      }
    }

    // Step 3 -> Step 4: 切换到存储 Tab
    if (nextStepConfig.id === 'jianying-path') {
      const switchToStorageTab = actionsRef.current.get('switchToStorageTab');
      if (switchToStorageTab) {
        switchToStorageTab();
        await new Promise(resolve => setTimeout(resolve, 300));
      }
    }

    // 等待目标元素出现
    const targetElement = await waitForElement(nextStepConfig.target, 2000);
    
    if (targetElement) {
      const rect = targetElement.getBoundingClientRect();
      setState(prev => ({
        ...prev,
        currentStepIndex: nextIndex,
        targetRect: rect,
        isTransitioning: false,
      }));
    } else {
      // 元素未找到，跳过这一步
      console.warn(`[Onboarding] Target element not found: ${nextStepConfig.target}`);
      setState(prev => ({
        ...prev,
        currentStepIndex: nextIndex,
        targetRect: null,
        isTransitioning: false,
      }));
    }
  }, [state.currentStepIndex]);

  // 上一步
  const prevStep = useCallback(async () => {
    if (state.currentStepIndex <= 0) return;

    const currentStepConfig = ONBOARDING_STEPS[state.currentStepIndex];
    const prevIndex = state.currentStepIndex - 1;
    const prevStepConfig = ONBOARDING_STEPS[prevIndex];

    setState(prev => ({ ...prev, isTransitioning: true }));

    // 从 API 密钥步骤回退到设置按钮步骤，需要关闭设置弹窗
    if (currentStepConfig.id === 'api-key') {
      const closeSettings = actionsRef.current.get('closeSettings');
      if (closeSettings) {
        closeSettings();
        await new Promise(resolve => setTimeout(resolve, 300));
      }
    }

    // 从剪映路径步骤回退到 API 密钥步骤，需要切换回 LLM Tab
    if (currentStepConfig.id === 'jianying-path') {
      const switchToLLMTab = actionsRef.current.get('switchToLLMTab');
      if (switchToLLMTab) {
        switchToLLMTab();
        await new Promise(resolve => setTimeout(resolve, 200));
      }
    }

    // 等待目标元素出现
    const targetElement = await waitForElement(prevStepConfig.target, 2000);
    
    setState(prev => ({
      ...prev,
      currentStepIndex: prevIndex,
      targetRect: targetElement ? targetElement.getBoundingClientRect() : null,
      isTransitioning: false,
    }));
  }, [state.currentStepIndex]);

  // 跳过引导
  const skipTour = useCallback(() => {
    localStorage.setItem(ONBOARDING_STORAGE_KEY, ONBOARDING_VERSION);
    setState(prev => ({ ...prev, isActive: false }));
  }, []);

  // 注册回调
  const registerAction = useCallback((key: string, fn: () => void) => {
    actionsRef.current.set(key, fn);
    
    // 如果是首次注册 openSettings，检查是否需要启动引导
    if (key === 'openSettings' && !hasStartedRef.current && shouldShowOnboarding()) {
      hasStartedRef.current = true;
      // 延迟启动，确保页面渲染完成
      setTimeout(() => {
        startTour();
      }, 800);
    }
  }, [shouldShowOnboarding, startTour]);

  const currentStep = state.isActive ? ONBOARDING_STEPS[state.currentStepIndex] : null;

  return (
    <OnboardingContext.Provider
      value={{
        state,
        currentStep,
        totalSteps: ONBOARDING_STEPS.length,
        startTour,
        nextStep,
        prevStep,
        skipTour,
        registerAction,
      }}
    >
      {children}
      {state.isActive && <OnboardingOverlay />}
    </OnboardingContext.Provider>
  );
}

// Hook
export function useOnboarding() {
  const context = useContext(OnboardingContext);
  if (!context) {
    throw new Error('useOnboarding must be used within an OnboardingProvider');
  }
  return context;
}

// 辅助函数: 重置引导状态（用于测试）
export function resetOnboarding() {
  localStorage.removeItem(ONBOARDING_STORAGE_KEY);
}
