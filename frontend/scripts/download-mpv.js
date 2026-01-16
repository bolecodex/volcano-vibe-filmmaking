/**
 * MPV 下载脚本
 *
 * 自动下载适合当前平台的 MPV 二进制文件
 * 用于打包前准备 MPV 资源
 *
 * 使用方式：
 *   node scripts/download-mpv.js
 *   npm run prepare:mpv
 */

const https = require('https');
const http = require('http');
const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');
const os = require('os');

// ============================================================================
//                              配置
// ============================================================================

const MPV_DIR = path.join(__dirname, '..', 'resources', 'mpv');

// MPV 下载源
const MPV_SOURCES = {
  darwin: {
    // macOS - 使用 Homebrew 提取或官方构建
    url: 'https://laboratory.stolendata.net/~djinn/mpv_osx/mpv-latest.tar.gz',
    // 备用：使用 brew 安装后复制
    useBrew: true,
  },
  win32: {
    // Windows - shinchiro 的构建版本（最流行的 Windows 构建）
    url: 'https://github.com/shinchiro/mpv-winbuild-cmake/releases/latest/download/mpv-x86_64-20240114-git-a39f9b6.7z',
    // 或者使用 sourceforge
    altUrl: 'https://downloads.sourceforge.net/project/mpv-player-windows/release/mpv-0.37.0-x86_64.7z',
  },
  linux: {
    // Linux - 通常使用系统包管理器
    usePackageManager: true,
  },
};

// ============================================================================
//                              工具函数
// ============================================================================

function log(message) {
  console.log(`[MPV] ${message}`);
}

function error(message) {
  console.error(`[MPV] ❌ ${message}`);
}

function success(message) {
  console.log(`[MPV] ✅ ${message}`);
}

/**
 * 确保目录存在
 */
function ensureDir(dir) {
  if (!fs.existsSync(dir)) {
    fs.mkdirSync(dir, { recursive: true });
  }
}

/**
 * 下载文件
 */
function downloadFile(url, destPath) {
  return new Promise((resolve, reject) => {
    log(`下载: ${url}`);

    const file = fs.createWriteStream(destPath);
    const protocol = url.startsWith('https') ? https : http;

    const request = protocol.get(url, (response) => {
      // 处理重定向
      if (response.statusCode === 301 || response.statusCode === 302) {
        const redirectUrl = response.headers.location;
        log(`重定向到: ${redirectUrl}`);
        file.close();
        fs.unlinkSync(destPath);
        return downloadFile(redirectUrl, destPath).then(resolve).catch(reject);
      }

      if (response.statusCode !== 200) {
        reject(new Error(`下载失败: HTTP ${response.statusCode}`));
        return;
      }

      const totalSize = parseInt(response.headers['content-length'], 10);
      let downloadedSize = 0;

      response.on('data', (chunk) => {
        downloadedSize += chunk.length;
        if (totalSize) {
          const percent = ((downloadedSize / totalSize) * 100).toFixed(1);
          process.stdout.write(`\r[MPV] 下载进度: ${percent}%`);
        }
      });

      response.pipe(file);

      file.on('finish', () => {
        file.close();
        console.log(''); // 换行
        resolve(destPath);
      });
    });

    request.on('error', (err) => {
      fs.unlink(destPath, () => {});
      reject(err);
    });

    request.setTimeout(60000, () => {
      request.destroy();
      reject(new Error('下载超时'));
    });
  });
}

/**
 * 解压 tar.gz
 */
function extractTarGz(archivePath, destDir) {
  log(`解压: ${archivePath}`);
  execSync(`tar -xzf "${archivePath}" -C "${destDir}"`, { stdio: 'inherit' });
}

/**
 * 解压 7z (需要系统安装 7z)
 */
function extract7z(archivePath, destDir) {
  log(`解压: ${archivePath}`);

  // 尝试使用 7z 或 7za
  const commands = ['7z', '7za', '7zz'];
  let extracted = false;

  for (const cmd of commands) {
    try {
      execSync(`${cmd} x "${archivePath}" -o"${destDir}" -y`, { stdio: 'inherit' });
      extracted = true;
      break;
    } catch {
      continue;
    }
  }

  if (!extracted) {
    throw new Error('需要安装 7-Zip。Windows: choco install 7zip, macOS: brew install p7zip');
  }
}

// ============================================================================
//                              平台特定处理
// ============================================================================

/**
 * macOS: 使用 Homebrew 获取 MPV
 */
async function prepareMacOS() {
  ensureDir(MPV_DIR);

  // 检查是否已安装 MPV
  try {
    const mpvPath = execSync('which mpv', { encoding: 'utf8' }).trim();
    log(`发现系统 MPV: ${mpvPath}`);

    // 复制 mpv 可执行文件
    const destPath = path.join(MPV_DIR, 'mpv');
    fs.copyFileSync(mpvPath, destPath);
    fs.chmodSync(destPath, 0o755);

    success(`MPV 已复制到: ${destPath}`);
    return true;
  } catch {
    log('系统未安装 MPV，尝试使用 Homebrew 安装...');
  }

  // 尝试使用 Homebrew 安装
  try {
    execSync('brew --version', { stdio: 'ignore' });
    log('使用 Homebrew 安装 MPV...');
    execSync('brew install mpv', { stdio: 'inherit' });

    // 再次获取路径
    const mpvPath = execSync('which mpv', { encoding: 'utf8' }).trim();
    const destPath = path.join(MPV_DIR, 'mpv');
    fs.copyFileSync(mpvPath, destPath);
    fs.chmodSync(destPath, 0o755);

    success(`MPV 已安装并复制到: ${destPath}`);
    return true;
  } catch (err) {
    error(`Homebrew 安装失败: ${err.message}`);
  }

  // 尝试下载预编译版本
  log('尝试下载预编译版本...');
  const tempFile = path.join(os.tmpdir(), 'mpv.tar.gz');

  try {
    await downloadFile(MPV_SOURCES.darwin.url, tempFile);
    extractTarGz(tempFile, MPV_DIR);

    // 查找 mpv 可执行文件
    const files = fs.readdirSync(MPV_DIR);
    const mpvFile = files.find((f) => f === 'mpv' || f.endsWith('.app'));

    if (mpvFile) {
      success(`MPV 已下载到: ${MPV_DIR}`);
      return true;
    }
  } catch (err) {
    error(`下载失败: ${err.message}`);
  } finally {
    if (fs.existsSync(tempFile)) {
      fs.unlinkSync(tempFile);
    }
  }

  return false;
}

/**
 * Windows: 下载预编译版本
 */
async function prepareWindows() {
  ensureDir(MPV_DIR);

  // 检查是否已有 mpv.exe
  const mpvExe = path.join(MPV_DIR, 'mpv.exe');
  if (fs.existsSync(mpvExe)) {
    log('MPV 已存在，跳过下载');
    return true;
  }

  // 尝试使用 Chocolatey 或 Scoop
  try {
    // 尝试 scoop
    const scoopMpv = execSync('scoop which mpv 2>nul', { encoding: 'utf8' }).trim();
    if (scoopMpv && fs.existsSync(scoopMpv)) {
      const mpvDir = path.dirname(scoopMpv);
      log(`发现 Scoop 安装的 MPV: ${mpvDir}`);

      // 复制所有必需文件
      const files = fs.readdirSync(mpvDir);
      for (const file of files) {
        if (file.endsWith('.exe') || file.endsWith('.dll')) {
          fs.copyFileSync(path.join(mpvDir, file), path.join(MPV_DIR, file));
        }
      }
      success('MPV 文件已复制');
      return true;
    }
  } catch {
    // Scoop 未安装或 MPV 不存在
  }

  // 下载预编译版本
  log('下载 Windows 版 MPV...');
  const tempFile = path.join(os.tmpdir(), 'mpv.7z');

  try {
    await downloadFile(MPV_SOURCES.win32.url, tempFile);
    extract7z(tempFile, MPV_DIR);

    // 可能解压到子目录，需要移动文件
    const subDirs = fs.readdirSync(MPV_DIR).filter((f) => {
      return fs.statSync(path.join(MPV_DIR, f)).isDirectory();
    });

    if (subDirs.length === 1) {
      const subDir = path.join(MPV_DIR, subDirs[0]);
      const files = fs.readdirSync(subDir);
      for (const file of files) {
        fs.renameSync(path.join(subDir, file), path.join(MPV_DIR, file));
      }
      fs.rmdirSync(subDir);
    }

    if (fs.existsSync(mpvExe)) {
      success(`MPV 已下载到: ${MPV_DIR}`);
      return true;
    }
  } catch (err) {
    error(`下载失败: ${err.message}`);
  } finally {
    if (fs.existsSync(tempFile)) {
      fs.unlinkSync(tempFile);
    }
  }

  return false;
}

/**
 * Linux: 提示使用包管理器
 */
async function prepareLinux() {
  ensureDir(MPV_DIR);

  // 检查是否已安装
  try {
    const mpvPath = execSync('which mpv', { encoding: 'utf8' }).trim();
    log(`发现系统 MPV: ${mpvPath}`);

    // Linux 下通常使用系统安装的 MPV，不需要复制
    // 创建一个符号链接或记录路径
    const destPath = path.join(MPV_DIR, 'mpv');

    // 创建符号链接
    if (!fs.existsSync(destPath)) {
      fs.symlinkSync(mpvPath, destPath);
    }

    success('MPV 已配置');
    return true;
  } catch {
    log('系统未安装 MPV');
  }

  // 提示安装
  console.log(`
请使用包管理器安装 MPV:

  Ubuntu/Debian:
    sudo apt install mpv

  Fedora:
    sudo dnf install mpv

  Arch Linux:
    sudo pacman -S mpv

安装后重新运行此脚本。
`);

  return false;
}

// ============================================================================
//                              主函数
// ============================================================================

async function main() {
  console.log('');
  console.log('╔═══════════════════════════════════════╗');
  console.log('║       MPV 下载与准备脚本              ║');
  console.log('╚═══════════════════════════════════════╝');
  console.log('');

  const platform = process.platform;
  log(`检测到平台: ${platform}`);

  let result = false;

  switch (platform) {
    case 'darwin':
      result = await prepareMacOS();
      break;
    case 'win32':
      result = await prepareWindows();
      break;
    case 'linux':
      result = await prepareLinux();
      break;
    default:
      error(`不支持的平台: ${platform}`);
      process.exit(1);
  }

  if (result) {
    console.log('');
    success('MPV 准备完成！');
    console.log(`   目录: ${MPV_DIR}`);

    // 列出文件
    if (fs.existsSync(MPV_DIR)) {
      const files = fs.readdirSync(MPV_DIR);
      console.log(`   文件: ${files.length} 个`);
      files.slice(0, 5).forEach((f) => console.log(`         - ${f}`));
      if (files.length > 5) {
        console.log(`         ... 还有 ${files.length - 5} 个文件`);
      }
    }
    console.log('');
  } else {
    console.log('');
    error('MPV 准备失败，请手动安装');
    console.log('');
    process.exit(1);
  }
}

main().catch((err) => {
  error(err.message);
  process.exit(1);
});
