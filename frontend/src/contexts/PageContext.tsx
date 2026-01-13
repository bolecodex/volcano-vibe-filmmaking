/**
 * 🎯 页面上下文 Provider (PageContext)
 * 
 * 提供页面上下文状态管理，用于向 Agent 传递当前页面信息。
 * 
 * 使用方式:
 * ```tsx
 * // 在 App.tsx 中包裹
 * <PageContextProvider>
 *   <App />
 * </PageContextProvider>
 * 
 * // 在 Tab 组件中设置聚焦实体
 * const { setFocusedEntity, setTab } = usePageContext();
 * 
 * useEffect(() => {
 *   setTab('characters');
 * }, []);
 * 
 * const handleCharacterClick = (character) => {
 *   setFocusedEntity({
 *     type: 'character',
 *     id: character.id,
 *     name: character.name,
 *   });
 * };
 * 
 * // 在 ChatPanel 中获取上下文
 * const { context } = usePageContext();
 * // 发送消息时附带 context
 * ```
 */

import React, { createContext, useContext, useState, useCallback, useMemo } from 'react';
import type {
  PageContext,
  PageContextValue,
  PageType,
  TabType,
  EntityFocus,
  SelectedEntity,
} from '@/types/pageContext';

// ============ 默认值 ============

const defaultContext: PageContext = {
  page: 'home',
  tab: undefined,
  focus: undefined,
  selected: [],
  state: {
    editing: false,
    modal: undefined,
    expanded: [],
  },
};

// ============ Context ============

const PageContextContext = createContext<PageContextValue | null>(null);

// ============ Provider ============

interface PageContextProviderProps {
  children: React.ReactNode;
  /** 初始页面（可选） */
  initialPage?: PageType;
}

export function PageContextProvider({ children, initialPage = 'home' }: PageContextProviderProps) {
  const [context, setContext] = useState<PageContext>({
    ...defaultContext,
    page: initialPage,
  });

  // 设置当前页面
  const setPage = useCallback((page: PageType) => {
    setContext((prev) => ({
      ...prev,
      page,
      // 切换页面时清空聚焦和选中状态
      focus: undefined,
      selected: [],
    }));
  }, []);

  // 设置当前 Tab
  const setTab = useCallback((tab: TabType) => {
    setContext((prev) => ({
      ...prev,
      tab,
      // 切换 Tab 时清空聚焦状态，保留选中状态（因为可能是批量操作）
      focus: undefined,
    }));
  }, []);

  // 设置聚焦的实体
  const setFocusedEntity = useCallback((focus: EntityFocus | null) => {
    setContext((prev) => ({
      ...prev,
      focus: focus ?? undefined,
    }));
  }, []);

  // 设置选中的实体列表
  const setSelectedEntities = useCallback((selected: SelectedEntity[]) => {
    setContext((prev) => ({
      ...prev,
      selected,
    }));
  }, []);

  // 添加选中的实体
  const addSelectedEntity = useCallback((entity: SelectedEntity) => {
    setContext((prev) => {
      // 检查是否已存在
      const exists = prev.selected?.some((e) => e.type === entity.type && e.id === entity.id);
      if (exists) return prev;
      
      return {
        ...prev,
        selected: [...(prev.selected || []), entity],
      };
    });
  }, []);

  // 移除选中的实体
  const removeSelectedEntity = useCallback((entityId: number) => {
    setContext((prev) => ({
      ...prev,
      selected: prev.selected?.filter((e) => e.id !== entityId) || [],
    }));
  }, []);

  // 清空选中的实体
  const clearSelectedEntities = useCallback(() => {
    setContext((prev) => ({
      ...prev,
      selected: [],
    }));
  }, []);

  // 设置编辑状态
  const setEditing = useCallback((editing: boolean) => {
    setContext((prev) => ({
      ...prev,
      state: {
        ...prev.state,
        editing,
      },
    }));
  }, []);

  // 设置弹窗状态
  const setModal = useCallback((modal: string | undefined) => {
    setContext((prev) => ({
      ...prev,
      state: {
        ...prev.state,
        modal,
      },
    }));
  }, []);

  // 重置页面上下文
  const resetContext = useCallback(() => {
    setContext(defaultContext);
  }, []);

  // Memoize context value
  const contextValue = useMemo<PageContextValue>(
    () => ({
      context,
      setPage,
      setTab,
      setFocusedEntity,
      setSelectedEntities,
      addSelectedEntity,
      removeSelectedEntity,
      clearSelectedEntities,
      setEditing,
      setModal,
      resetContext,
    }),
    [
      context,
      setPage,
      setTab,
      setFocusedEntity,
      setSelectedEntities,
      addSelectedEntity,
      removeSelectedEntity,
      clearSelectedEntities,
      setEditing,
      setModal,
      resetContext,
    ]
  );

  return (
    <PageContextContext.Provider value={contextValue}>
      {children}
    </PageContextContext.Provider>
  );
}

// ============ Hook ============

/**
 * 获取页面上下文
 */
export function usePageContext(): PageContextValue {
  const context = useContext(PageContextContext);
  if (!context) {
    throw new Error('usePageContext must be used within a PageContextProvider');
  }
  return context;
}

/**
 * 可选地获取页面上下文（不抛出错误）
 * 用于可能在 Provider 外部使用的组件
 */
export function usePageContextOptional(): PageContextValue | null {
  return useContext(PageContextContext);
}

export default PageContextContext;
