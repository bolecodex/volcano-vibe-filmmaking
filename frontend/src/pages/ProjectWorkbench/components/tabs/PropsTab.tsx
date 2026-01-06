/**
 * PropsTab - 道具列表 Tab 组件
 * 
 * 展示道具列表，支持查看详情、筛选等功能
 */
import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Loader2,
  Package,
  Plus,
  Sparkles,
  Star,
  User,
  Search,
} from 'lucide-react';
import { api } from '@/services/api';
import type { ProjectPropItem } from '@/types/novelAnalyzer';

// 将本地路径转换为静态路径
const convertToStaticPath = (path: string | null | undefined): string | null => {
  if (!path) return null;
  if (path.startsWith('http://') || path.startsWith('https://')) return path;
  const outputMatch = path.match(/output[/\\](.+)$/);
  if (outputMatch) {
    return `http://127.0.0.1:8765/static/output/${outputMatch[1].replace(/\\/g, '/')}`;
  }
  return null;
};

// 容器动画变体
const containerVariants = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.06 },
  },
};

// 卡片动画变体
const cardVariants = {
  hidden: { opacity: 0, y: 20, scale: 0.95 },
  show: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: { type: 'spring', stiffness: 300, damping: 24 },
  },
};

// 重要程度配色
const significanceColors: Record<string, string> = {
  'critical': 'from-red-500/20 to-orange-500/20 border-red-500/30 text-red-300',
  'high': 'from-amber-500/20 to-yellow-500/20 border-amber-500/30 text-amber-300',
  'medium': 'from-blue-500/20 to-cyan-500/20 border-blue-500/30 text-blue-300',
  'low': 'from-gray-500/20 to-slate-500/20 border-gray-500/30 text-gray-300',
};

// 分类图标
const categoryIcons: Record<string, React.ReactNode> = {
  'weapon': <Sparkles size={12} />,
  'artifact': <Star size={12} />,
  'tool': <Package size={12} />,
  'vehicle': <Package size={12} />,
  'clothing': <Package size={12} />,
  'default': <Package size={12} />,
};

interface PropsTabProps {
  analysisId: string | null;
  isLoading: boolean;
  onRefresh: () => void;
}

export default function PropsTab({
  analysisId,
  isLoading: parentLoading,
  onRefresh,
}: PropsTabProps) {
  const [props, setProps] = useState<ProjectPropItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const [selectedSignificance, setSelectedSignificance] = useState<string | null>(null);

  // 加载道具数据
  const loadProps = useCallback(async () => {
    if (!analysisId) return;
    
    setIsLoading(true);
    try {
      const response = await api.getProjectProps(analysisId, {
        category: selectedCategory || undefined,
        significance: selectedSignificance || undefined,
        name: searchQuery || undefined,
        limit: 100,
      });
      
      if (response.success) {
        setProps(response.data || []);
      }
    } catch (err) {
      console.error('加载道具数据失败:', err);
    } finally {
      setIsLoading(false);
    }
  }, [analysisId, selectedCategory, selectedSignificance, searchQuery]);

  // 初始加载
  useEffect(() => {
    loadProps();
  }, [loadProps]);

  // 过滤道具
  const filteredProps = props.filter((prop) => {
    const nameMatch = prop.name.toLowerCase().includes(searchQuery.toLowerCase());
    const categoryMatch = !selectedCategory || prop.category === selectedCategory;
    const significanceMatch = !selectedSignificance || prop.significance === selectedSignificance;
    return nameMatch && categoryMatch && significanceMatch;
  });

  // 获取所有分类
  const categories = [...new Set(props.map((p) => p.category).filter(Boolean))];
  const significances = [...new Set(props.map((p) => p.significance).filter(Boolean))];

  // 加载中状态
  if ((isLoading || parentLoading) && props.length === 0) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex flex-col items-center gap-4"
        >
          <div className="relative">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-amber-500/20 to-orange-500/20 flex items-center justify-center">
              <Loader2 className="w-7 h-7 text-amber-400 animate-spin" />
            </div>
          </div>
          <span className="text-white/40 text-sm">正在加载道具信息...</span>
        </motion.div>
      </div>
    );
  }

  // 空状态
  if (props.length === 0) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-center"
        >
          <div className="w-20 h-20 rounded-3xl bg-white/[0.02] border border-white/[0.06] flex items-center justify-center mx-auto mb-6">
            <Package size={32} className="text-white/15" />
          </div>
          <p className="text-white/30 text-sm">暂无道具数据</p>
          <p className="text-white/20 text-xs mt-2">道具将在分析完成后显示</p>
        </motion.div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* 工具栏 */}
      <div className="flex-shrink-0 px-4 py-2.5 border-b border-white/[0.04]">
        <div className="flex items-center justify-between gap-4">
          {/* 左侧：统计和筛选 */}
          <div className="flex items-center gap-3">
            <span className="text-white/50 text-sm">
              共 <span className="text-white/70">{props.length}</span> 个道具
            </span>
            
            {/* 分类筛选 */}
            {categories.length > 0 && (
              <div className="flex items-center gap-1">
                <button
                  onClick={() => setSelectedCategory(null)}
                  className={`px-2 py-1 text-xs rounded transition-all cursor-pointer ${
                    !selectedCategory
                      ? 'bg-white/10 text-white'
                      : 'text-white/40 hover:text-white/60'
                  }`}
                >
                  全部
                </button>
                {categories.slice(0, 4).map((cat) => (
                  <button
                    key={cat}
                    onClick={() => setSelectedCategory(selectedCategory === cat ? null : cat || null)}
                    className={`px-2 py-1 text-xs rounded transition-all cursor-pointer ${
                      selectedCategory === cat
                        ? 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                        : 'text-white/40 hover:text-white/60'
                    }`}
                  >
                    {cat}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* 右侧：搜索 */}
          <div className="relative">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-white/30" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="搜索道具..."
              className="w-48 pl-8 pr-3 py-1.5 bg-white/[0.03] border border-white/[0.06] rounded-lg
                       text-sm text-white/80 placeholder:text-white/30
                       focus:outline-none focus:border-white/[0.12] transition-colors"
            />
          </div>
        </div>
      </div>

      {/* 道具网格 */}
      <div className="flex-1 overflow-y-auto custom-scrollbar">
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="show"
          className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4 p-6"
        >
          {filteredProps.map((prop) => {
            const imageUrl = convertToStaticPath(prop.image_path) || prop.image_url;
            const significanceStyle = significanceColors[prop.significance || 'low'] || significanceColors.low;
            const categoryIcon = categoryIcons[prop.category || 'default'] || categoryIcons.default;

            return (
              <motion.div
                key={prop.id}
                variants={cardVariants}
                whileHover={{ y: -4 }}
                className="group cursor-pointer"
              >
                <div className="relative aspect-square rounded-xl overflow-hidden bg-gradient-to-br from-white/[0.03] to-white/[0.01] border border-white/[0.06] group-hover:border-amber-500/30 transition-all">
                  {/* 图片 */}
                  {imageUrl ? (
                    <img
                      src={imageUrl}
                      alt={prop.name}
                      className="absolute inset-0 w-full h-full object-cover"
                    />
                  ) : (
                    <div className="absolute inset-0 flex flex-col items-center justify-center bg-gradient-to-br from-amber-500/5 to-orange-500/5">
                      <Package size={32} className="text-amber-500/30 mb-2" />
                      <span className="text-white/20 text-xs">暂无图片</span>
                    </div>
                  )}

                  {/* 分类和重要程度标签 */}
                  <div className="absolute top-2 left-2 right-2 flex justify-between items-start">
                    {prop.category && (
                      <span className="px-1.5 py-0.5 bg-black/60 backdrop-blur-sm text-[10px] text-white/70 rounded flex items-center gap-1">
                        {categoryIcon}
                        {prop.category}
                      </span>
                    )}
                    {prop.significance && (
                      <span className={`px-1.5 py-0.5 rounded text-[10px] bg-gradient-to-r ${significanceStyle}`}>
                        {prop.significance}
                      </span>
                    )}
                  </div>

                  {/* 持有者标签 */}
                  {prop.owner_character_name && (
                    <div className="absolute bottom-2 left-2 right-2">
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 bg-black/60 backdrop-blur-sm text-[10px] text-white/70 rounded">
                        <User size={10} />
                        {prop.owner_character_name}
                      </span>
                    </div>
                  )}

                  {/* 悬浮操作层 */}
                  <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity flex items-end p-3">
                    <div className="flex-1">
                      {prop.description && (
                        <p className="text-white/60 text-xs line-clamp-3">
                          {prop.description}
                        </p>
                      )}
                    </div>
                  </div>
                </div>

                {/* 道具信息 */}
                <div className="mt-3">
                  <h3 className="text-sm font-medium text-white truncate group-hover:text-amber-300 transition-colors">
                    {prop.name}
                  </h3>
                  {prop.origin && (
                    <p className="text-xs text-white/40 mt-1 truncate">{prop.origin}</p>
                  )}
                </div>
              </motion.div>
            );
          })}

          {/* 添加道具卡片 */}
          <motion.div
            variants={cardVariants}
            whileHover={{ scale: 1.02 }}
            className="aspect-square rounded-xl border-2 border-dashed border-white/[0.08] hover:border-amber-500/30 flex flex-col items-center justify-center cursor-pointer transition-all group"
          >
            <div className="w-12 h-12 rounded-xl bg-white/[0.03] group-hover:bg-amber-500/10 flex items-center justify-center mb-3 transition-colors">
              <Plus size={24} className="text-white/20 group-hover:text-amber-400 transition-colors" />
            </div>
            <span className="text-white/30 group-hover:text-amber-300 text-sm transition-colors">
              添加道具
            </span>
          </motion.div>
        </motion.div>
      </div>
    </div>
  );
}

