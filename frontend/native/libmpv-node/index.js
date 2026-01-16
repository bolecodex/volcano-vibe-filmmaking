/**
 * libmpv-node - Node.js N-API bindings for libmpv
 */

'use strict';

const path = require('path');

let nativeModule = null;
let loadError = null;

/**
 * 尝试加载原生模块
 */
function tryLoadNativeModule() {
  if (nativeModule !== null || loadError !== null) {
    return;
  }
  
  try {
    // 尝试使用 node-gyp-build 加载
    const gypBuild = require('node-gyp-build');
    nativeModule = gypBuild(path.join(__dirname));
    console.log('[libmpv-node] 原生模块加载成功');
  } catch (err) {
    loadError = err;
    console.warn('[libmpv-node] 原生模块加载失败:', err.message);
  }
}

/**
 * 检查 libmpv 是否可用
 */
function isAvailable() {
  tryLoadNativeModule();
  return nativeModule !== null;
}

/**
 * 获取版本信息
 */
function getVersion() {
  if (!isAvailable()) {
    return 'unavailable';
  }
  
  // TODO: 从 libmpv 获取版本
  return '0.35.0';
}

/**
 * MPVPlayer 类封装
 */
class MPVPlayer {
  constructor(options = {}) {
    tryLoadNativeModule();
    
    if (!nativeModule) {
      throw new Error('libmpv-node native module not available: ' + (loadError?.message || 'unknown error'));
    }
    
    this._native = new nativeModule.MPVPlayer();
    this._eventCallback = null;
    this._pollingInterval = null;
  }
  
  // 生命周期
  initialize() {
    return this._native.initialize();
  }
  
  destroy() {
    this.stopEventPolling();
    return this._native.destroy();
  }
  
  isInitialized() {
    return this._native.isInitialized();
  }
  
  // 文件加载
  loadFile(filePath) {
    return this._native.loadFile(filePath);
  }
  
  // 播放控制
  play() {
    return this._native.play();
  }
  
  pause() {
    return this._native.pause();
  }
  
  stop() {
    return this._native.stop();
  }
  
  seek(seconds, mode = 'absolute') {
    return this._native.seek(seconds, mode);
  }
  
  // 属性操作
  getProperty(name) {
    return this._native.getProperty(name);
  }
  
  setProperty(name, value) {
    return this._native.setProperty(name, value);
  }
  
  // 音量控制
  setVolume(volume) {
    return this._native.setVolume(volume);
  }
  
  setMute(muted) {
    return this._native.setMute(muted);
  }
  
  // 事件处理
  waitEvent(timeout = 0) {
    return this._native.waitEvent(timeout);
  }
  
  getState() {
    return this._native.getState();
  }
  
  // 事件轮询
  startEventPolling(callback, interval = 16) {
    if (this._pollingInterval) {
      return;
    }
    
    this._eventCallback = callback;
    this._pollingInterval = setInterval(() => {
      let event;
      while ((event = this.waitEvent(0)) !== null) {
        if (this._eventCallback) {
          this._eventCallback(event);
        }
      }
    }, interval);
  }
  
  stopEventPolling() {
    if (this._pollingInterval) {
      clearInterval(this._pollingInterval);
      this._pollingInterval = null;
    }
    this._eventCallback = null;
  }
  
  // 事件监听 (Promise-based)
  onEvent(eventName) {
    return new Promise((resolve) => {
      const checkEvent = () => {
        const event = this.waitEvent(0.1);
        if (event && event.event_name === eventName) {
          resolve(event);
        } else if (event === null) {
          setTimeout(checkEvent, 16);
        } else {
          setTimeout(checkEvent, 16);
        }
      };
      checkEvent();
    });
  }
}

module.exports = {
  MPVPlayer,
  isAvailable,
  getVersion,
};
