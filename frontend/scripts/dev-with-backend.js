#!/usr/bin/env node
/**
 * 开发环境启动脚本
 * 
 * 自动启动后端服务，然后启动 Electron 前端
 * 退出时自动关闭后端
 */

const { spawn, execSync } = require('child_process');
const path = require('path');
const http = require('http');

// ============================================================================
//                              配置
// ============================================================================

const BACKEND_PORT = 8765;
const BACKEND_HOST = '127.0.0.1';
const HEALTH_CHECK_URL = `http://${BACKEND_HOST}:${BACKEND_PORT}/api/health`;
const STARTUP_TIMEOUT = 30000; // 30秒超时
const HEALTH_CHECK_INTERVAL = 500; // 500ms 检查一次

// 项目根目录
const PROJECT_ROOT = path.join(__dirname, '..', '..');
const FRONTEND_DIR = path.join(PROJECT_ROOT, 'frontend');

// ============================================================================
//                              工具函数
// ============================================================================

function log(message) {
  const timestamp = new Date().toLocaleTimeString();
  console.log(`\x1b[36m[${timestamp}]\x1b[0m ${message}`);
}

function logSuccess(message) {
  console.log(`\x1b[32m✅ ${message}\x1b[0m`);
}

function logWarning(message) {
  console.log(`\x1b[33m⚠️  ${message}\x1b[0m`);
}

function logError(message) {
  console.log(`\x1b[31m❌ ${message}\x1b[0m`);
}

/**
 * 检查后端是否已在运行
 */
function checkBackendRunning() {
  return new Promise((resolve) => {
    const req = http.get(HEALTH_CHECK_URL, { timeout: 2000 }, (res) => {
      resolve(res.statusCode === 200);
    });
    req.on('error', () => resolve(false));
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
  });
}

/**
 * 等待后端就绪
 */
async function waitForBackend(timeout = STARTUP_TIMEOUT) {
  const startTime = Date.now();
  
  while (Date.now() - startTime < timeout) {
    if (await checkBackendRunning()) {
      return true;
    }
    await new Promise(r => setTimeout(r, HEALTH_CHECK_INTERVAL));
  }
  
  return false;
}

/**
 * 查找 Python 可执行文件
 */
function findPython() {
  const isWindows = process.platform === 'win32';
  const fs = require('fs');
  
  // 检查 .venv
  const venvPython = isWindows 
    ? path.join(PROJECT_ROOT, '.venv', 'Scripts', 'python.exe')
    : path.join(PROJECT_ROOT, '.venv', 'bin', 'python');
  
  try {
    fs.accessSync(venvPython);
    return venvPython;
  } catch {
    // 尝试 Homebrew Python (macOS) - 优先使用兼容版本
    if (process.platform === 'darwin') {
      // 按优先级尝试不同版本（langchain 目前不支持 3.14）
      const pythonVersions = [
        '/opt/homebrew/bin/python3.13',
        '/opt/homebrew/bin/python3.12',
        '/opt/homebrew/bin/python3.11',
      ];
      
      for (const pythonPath of pythonVersions) {
        try {
          fs.accessSync(pythonPath);
          return pythonPath;
        } catch {
          // 继续尝试下一个
        }
      }
    }
    
    // 使用系统 Python
    return isWindows ? 'python' : 'python3';
  }
}

// ============================================================================
//                              主逻辑
// ============================================================================

let backendProcess = null;
let electronProcess = null;
let isShuttingDown = false;

/**
 * 启动后端
 */
async function startBackend() {
  log('检查后端状态...');
  
  // 检查是否已在运行
  if (await checkBackendRunning()) {
    logSuccess('后端已在运行');
    return true;
  }
  
  log('启动后端服务...');
  
  const pythonPath = findPython();
  const serverPath = path.join(PROJECT_ROOT, 'backend', 'server.py');
  
  log(`Python: ${pythonPath}`);
  log(`Server: ${serverPath}`);
  
  backendProcess = spawn(pythonPath, [serverPath], {
    cwd: PROJECT_ROOT,
    env: {
      ...process.env,
      PORT: String(BACKEND_PORT),
      HOST: BACKEND_HOST,
      PYTHONPATH: PROJECT_ROOT,
      PYTHONUNBUFFERED: '1',
    },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  
  // 转发后端输出
  backendProcess.stdout.on('data', (data) => {
    const lines = data.toString().trim().split('\n');
    lines.forEach(line => {
      if (line) console.log(`\x1b[90m[Backend]\x1b[0m ${line}`);
    });
  });
  
  backendProcess.stderr.on('data', (data) => {
    const lines = data.toString().trim().split('\n');
    lines.forEach(line => {
      if (line) console.log(`\x1b[90m[Backend]\x1b[0m ${line}`);
    });
  });
  
  backendProcess.on('error', (err) => {
    logError(`后端启动失败: ${err.message}`);
  });
  
  backendProcess.on('close', (code) => {
    if (!isShuttingDown) {
      logWarning(`后端意外退出 (code: ${code})`);
    }
    backendProcess = null;
  });
  
  // 等待后端就绪
  log('等待后端就绪...');
  const ready = await waitForBackend();
  
  if (ready) {
    logSuccess(`后端已就绪: http://${BACKEND_HOST}:${BACKEND_PORT}`);
    return true;
  } else {
    logError('后端启动超时');
    return false;
  }
}

/**
 * 启动 Electron
 */
function startElectron() {
  log('启动 Electron 前端...');
  
  // 使用 dev:frontend 避免递归调用
  electronProcess = spawn('npm', ['run', 'dev:frontend'], {
    cwd: FRONTEND_DIR,
    env: process.env,
    stdio: 'inherit',
    shell: true,
  });
  
  electronProcess.on('close', (code) => {
    log(`Electron 已退出 (code: ${code})`);
    electronProcess = null;
    shutdown();
  });
}

/**
 * 关闭所有进程
 */
async function shutdown() {
  if (isShuttingDown) return;
  isShuttingDown = true;
  
  log('正在关闭...');
  
  // 关闭 Electron
  if (electronProcess) {
    electronProcess.kill('SIGTERM');
    electronProcess = null;
  }
  
  // 关闭后端 (发送 shutdown API)
  if (backendProcess) {
    log('关闭后端服务...');
    
    try {
      // 尝试优雅关闭
      const req = http.request(
        `http://${BACKEND_HOST}:${BACKEND_PORT}/api/shutdown`,
        { method: 'POST', timeout: 3000 },
        () => {}
      );
      req.on('error', () => {});
      req.end();
      
      // 等待进程退出
      await new Promise(resolve => setTimeout(resolve, 1000));
    } catch {
      // 忽略
    }
    
    // 强制关闭
    if (backendProcess) {
      backendProcess.kill('SIGTERM');
      backendProcess = null;
    }
  }
  
  logSuccess('已关闭');
  process.exit(0);
}

// ============================================================================
//                              入口
// ============================================================================

async function main() {
  console.log('\n\x1b[95m════════════════════════════════════════════════════════\x1b[0m');
  console.log('\x1b[95m  AI影视 开发环境\x1b[0m');
  console.log('\x1b[95m════════════════════════════════════════════════════════\x1b[0m\n');
  
  // 注册退出处理
  process.on('SIGINT', shutdown);
  process.on('SIGTERM', shutdown);
  process.on('exit', shutdown);
  
  // 启动后端
  const backendReady = await startBackend();
  
  if (!backendReady) {
    logError('后端启动失败，无法继续');
    process.exit(1);
  }
  
  // 启动前端
  startElectron();
}

main().catch((err) => {
  logError(`启动失败: ${err.message}`);
  process.exit(1);
});
