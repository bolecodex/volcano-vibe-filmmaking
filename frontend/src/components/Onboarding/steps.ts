import type { OnboardingStep } from './types';

// 引导步骤配置
export const ONBOARDING_STEPS: OnboardingStep[] = [
  {
    id: 'docs',
    target: '[data-onboarding="docs-button"]',
    title: '查看使用文档',
    description: '遇到问题？点击这里打开使用文档，快速了解各项功能的使用方法。',
    placement: 'bottom',
    spotlightPadding: 8,
  },
  {
    id: 'settings',
    target: '[data-onboarding="settings-button"]',
    title: '打开设置',
    description: '点击这里打开设置面板，配置 API 密钥和剪映路径。',
    placement: 'bottom',
    spotlightPadding: 8,
  },
  {
    id: 'api-key',
    target: '[data-onboarding="api-key-section"]',
    title: '配置 API 密钥',
    description: '在这里填入你的 API 密钥。点击「获取密钥」可快速获取，点击「使用文档」了解详情。',
    placement: 'left',
    spotlightPadding: 12,
  },
  {
    id: 'jianying-path',
    target: '[data-onboarding="jianying-path-section"]',
    title: '配置剪映草稿路径',
    description: '设置剪映草稿目录，用于导出项目到剪映。点击「自动检测」可快速定位。',
    placement: 'top',
    spotlightPadding: 12,
  },
  {
    id: 'save',
    target: '[data-onboarding="save-button"]',
    title: '记得保存',
    description: '配置完成后，务必点击「保存」按钮，否则设置不会生效。',
    placement: 'top',
    spotlightPadding: 8,
  },
];

// localStorage 相关常量
export const ONBOARDING_STORAGE_KEY = 'novel_split_onboarding_completed';
export const ONBOARDING_VERSION = 'v2';  // 更新版本号，强制重新显示引导
