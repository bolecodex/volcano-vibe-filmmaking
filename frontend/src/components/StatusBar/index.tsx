import { useNotificationStatus } from '@/hooks/useNotification';
import { Wifi, WifiOff } from 'lucide-react';

export default function StatusBar() {
  const { isConnected, error } = useNotificationStatus();
  
  return (
    <div className="h-9 bg-[#0a0a0c]/80 backdrop-blur-xl border-t border-white/[0.04] 
                    flex items-center justify-between px-6 relative z-20">
      {/* 左侧: SSE 连接状态 */}
      <div className="flex items-center gap-2">
        {isConnected ? (
          <div className="flex items-center gap-1.5 text-xs text-emerald-400/80">
            <Wifi className="w-3.5 h-3.5" />
            <span>实时连接</span>
          </div>
        ) : (
          <div className="flex items-center gap-1.5 text-xs text-amber-400/80">
            <WifiOff className="w-3.5 h-3.5" />
            <span>{error || '连接中...'}</span>
          </div>
        )}
      </div>
      
      {/* 中间: 版权信息 */}
      <div className="text-xs text-gray-600 flex items-center gap-2">
        <span className="inline-block w-1.5 h-1.5 rounded-full bg-emerald-500/60 animate-pulse" />
        <span>© 2025 深圳市速推智创科技有限公司·版权所有</span>
      </div>
      
      {/* 右侧: 占位保持对称 */}
      <div className="w-20" />
    </div>
  );
}
