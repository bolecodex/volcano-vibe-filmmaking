/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // 主色调 - 橙色品牌色
        primary: '#f97316',
        'primary-hover': '#ea580c',
        'primary-light': 'rgba(249, 115, 22, 0.15)',
        
        // 背景色 - 深灰色调
        'bg-primary': '#1a1a1a',
        'bg-secondary': '#242424',
        'bg-tertiary': '#2d2d2d',
        'bg-elevated': '#363636',
        'bg-input': '#1f1f1f',
        
        // 边框
        border: 'rgba(255, 255, 255, 0.06)',
        'border-hover': 'rgba(255, 255, 255, 0.12)',
        'border-focus': 'rgba(249, 115, 22, 0.5)',
        
        // 文字
        'text-primary': '#fafafa',
        'text-secondary': '#a3a3a3',
        'text-muted': '#737373',
        'text-placeholder': '#525252',
        
        // 状态色
        success: '#22c55e',
        warning: '#f59e0b',
        error: '#ef4444',
        info: '#3b82f6',
        running: '#f97316',
        
        // 状态指示器
        'status-online': '#22c55e',
        'status-offline': '#6b7280',
        'status-busy': '#f97316',
      },
      borderRadius: {
        sm: '4px',
        md: '8px',
        lg: '12px',
        xl: '16px',
      },
      fontFamily: {
        sans: ['Inter', 'PingFang SC', 'Microsoft YaHei', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Fira Code', 'Consolas', 'monospace'],
      },
    },
  },
  plugins: [],
}

