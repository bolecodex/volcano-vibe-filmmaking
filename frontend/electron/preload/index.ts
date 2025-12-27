import { contextBridge, ipcRenderer } from 'electron';

// 定义暴露给渲染进程的 API
const api = {
  // ========== 文件操作 ==========
  file: {
    // 打开文件夹选择对话框
    openFolder: () => ipcRenderer.invoke('file:openFolder'),
    
    // 打开文件选择对话框
    openFile: (options?: Electron.OpenDialogOptions) => 
      ipcRenderer.invoke('file:openFile', options),
  },

  // ========== 窗口操作 ==========
  window: {
    minimize: () => ipcRenderer.invoke('window:minimize'),
    maximize: () => ipcRenderer.invoke('window:maximize'),
    close: () => ipcRenderer.invoke('window:close'),
    isMaximized: () => ipcRenderer.invoke('window:isMaximized'),
  },

  // ========== Shell 操作 ==========
  shell: {
    openExternal: (url: string) => ipcRenderer.invoke('shell:openExternal', url),
    showItemInFolder: (path: string) => ipcRenderer.invoke('shell:showItemInFolder', path),
  },

  // ========== 应用路径 ==========
  app: {
    getPath: (name: 'home' | 'appData' | 'userData' | 'desktop' | 'documents') => 
      ipcRenderer.invoke('app:getPath', name),
    getAppPath: () => ipcRenderer.invoke('app:getAppPath'),
    getDefaultDraftsPath: () => ipcRenderer.invoke('app:getDefaultDraftsPath'),
    isDev: () => ipcRenderer.invoke('app:isDev'),
  },
};

// 暴露到全局
contextBridge.exposeInMainWorld('electron', api);

// 类型声明
export type ElectronAPI = typeof api;

