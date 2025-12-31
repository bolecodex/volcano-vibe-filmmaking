export default function StatusBar() {
  return (
    <div className="h-9 bg-[#0a0a0c]/80 backdrop-blur-xl border-t border-white/[0.04] 
                    flex items-center justify-center px-6 relative z-20">
      {/* 中间: 版权信息 */}
      <div className="text-xs text-gray-600 flex items-center gap-2">
        <span className="inline-block w-1.5 h-1.5 rounded-full bg-emerald-500/60 animate-pulse" />
        <span>© 2025 深圳市速推智创科技有限公司·版权所有</span>
      </div>
    </div>
  );
}
