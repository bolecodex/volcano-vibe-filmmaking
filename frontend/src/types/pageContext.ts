/**
 * 页面上下文类型定义
 * 
 * 用于向后端 Agent 提供当前页面状态信息，
 * 帮助 Agent 快速理解用户意图，减少不必要的反问。
 */

// 实体类型
export type EntityType = 'character' | 'scene' | 'shot' | 'prop' | 'style' | 'screenplay' | 'public_character';

// Tab 类型
export type TabType = 'screenplay' | 'style' | 'characters' | 'props' | 'scenes' | 'storyboard' | 'public-characters';

// 页面类型
export type PageType = 'home' | 'workbench' | 'character-library' | 'scene-library' | 'prop-library';

/**
 * 聚焦的实体
 */
export interface EntityFocus {
  /** 实体类型 */
  type: EntityType;
  /** 实体 ID */
  id: number;
  /** 实体名称（用于展示） */
  name?: string;
  /** 额外上下文信息 */
  context?: Record<string, any>;
}

/**
 * 选中的实体（用于批量操作）
 */
export interface SelectedEntity {
  /** 实体类型 */
  type: string;
  /** 实体 ID */
  id: number;
  /** 实体名称（用于展示） */
  name?: string;
}

/**
 * 页面状态
 */
export interface PageState {
  /** 是否处于编辑模式 */
  editing?: boolean;
  /** 当前打开的弹窗 */
  modal?: string;
  /** 展开的面板 */
  expanded?: string[];
}

/**
 * 页面上下文
 */
export interface PageContext {
  /** 当前页面标识 */
  page: PageType;
  /** 当前 Tab 标识 */
  tab?: TabType;
  /** 当前聚焦的实体 */
  focus?: EntityFocus;
  /** 选中的实体列表（批量操作） */
  selected?: SelectedEntity[];
  /** 页面状态 */
  state?: PageState;
}

/**
 * PageContext 上下文值类型
 */
export interface PageContextValue {
  /** 当前页面上下文 */
  context: PageContext;
  /** 设置当前页面 */
  setPage: (page: PageType) => void;
  /** 设置当前 Tab */
  setTab: (tab: TabType) => void;
  /** 设置聚焦的实体 */
  setFocusedEntity: (focus: EntityFocus | null) => void;
  /** 设置选中的实体列表 */
  setSelectedEntities: (selected: SelectedEntity[]) => void;
  /** 添加选中的实体 */
  addSelectedEntity: (entity: SelectedEntity) => void;
  /** 移除选中的实体 */
  removeSelectedEntity: (entityId: number) => void;
  /** 清空选中的实体 */
  clearSelectedEntities: () => void;
  /** 设置编辑状态 */
  setEditing: (editing: boolean) => void;
  /** 设置弹窗状态 */
  setModal: (modal: string | undefined) => void;
  /** 重置页面上下文 */
  resetContext: () => void;
}
