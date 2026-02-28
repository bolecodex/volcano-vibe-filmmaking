/**
 * FFmpeg 下载脚本
 *
 * 自动下载适合当前平台的 FFmpeg 二进制文件
 * 用于打包前准备 FFmpeg 资源
 *
 * 使用方式：
 *   node scripts/download-ffmpeg.js
 *   npm run prepare:ffmpeg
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

const FFMPEG_DIR = path.join(__dirname, '..', 'resources', 'ffmpeg');

// FFmpeg 下载源
const FFMPEG_SOURCES = {
  darwin: {
    // macOS - 使用 evermeet.cx 的静态构建版本
    arm64: 'https://evermeet.cx/ffmpeg/getrelease/ffmpeg/zip',
    x64: 'https://evermeet.cx/ffmpeg/getrelease/ffmpeg/zip',
    // 备用：使用 brew 安装后复制
    useBrew: true,
  },
  win32: {
    // Windows - 使用 gyan.dev 的构建版本
    url: 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip',
  },
  linux: {
    // Linux - 使用 John Van Sickle 的静态构建
    url: 'https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz',
  },
};

// ============================================================================
//                              工具函数
// ============================================================================

function log(message) {
  console.log(`[FFmpeg] ${message}`);
}

function error(message) {
  console.error(`[FFmpeg] ❌ ${message}`);
}

function success(message) {
  console.log(`[FFmpeg] ✅ ${message}`);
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
 * 下载文件（支持重定向）
 */
function downloadFile(url, destPath, maxRedirects = 5) {
  return new Promise((resolve, reject) => {
    if (maxRedirects <= 0) {
      reject(new Error('重定向次数过多'));
      return;
    }

    log(`下载: ${url}`);

    const protocol = url.startsWith('https') ? https : http;

    const request = protocol.get(url, (response) => {
      // 处理重定向
      if (response.statusCode === 301 || response.statusCode === 302 || response.statusCode === 307) {
        const redirectUrl = response.headers.location;
        log(`重定向到: ${redirectUrl}`);
        return downloadFile(redirectUrl, destPath, maxRedirects - 1).then(resolve).catch(reject);
      }

      if (response.statusCode !== 200) {
        reject(new Error(`下载失败: HTTP ${response.statusCode}`));
        return;
      }

      const file = fs.createWriteStream(destPath);
      const totalSize = parseInt(response.headers['content-length'], 10);
      let downloadedSize = 0;

      response.on('data', (chunk) => {
        downloadedSize += chunk.length;
        if (totalSize) {
          const percent = ((downloadedSize / totalSize) * 100).toFixed(1);
          process.stdout.write(`\r[FFmpeg] 下载进度: ${percent}%`);
        }
      });

      response.pipe(file);

      file.on('finish', () => {
        file.close();
        console.log(''); // 换行
        resolve(destPath);
      });

      file.on('error', (err) => {
        fs.unlink(destPath, () => {});
        reject(err);
      });
    });

    request.on('error', (err) => {
      reject(err);
    });

    request.setTimeout(120000, () => {
      request.destroy();
      reject(new Error('下载超时'));
    });
  });
}

/**
 * 解压 zip 文件（跨平台）
 */
function extractZip(archivePath, destDir) {
  log(`解压: ${archivePath}`);
  if (process.platform === 'win32') {
    // Windows: 使用 PowerShell 的 Expand-Archive
    execSync(
      `powershell -NoProfile -Command "Expand-Archive -Path '${archivePath}' -DestinationPath '${destDir}' -Force"`,
      { stdio: 'inherit' }
    );
  } else {
    execSync(`unzip -o "${archivePath}" -d "${destDir}"`, { stdio: 'inherit' });
  }
}

/**
 * 解压 tar.xz 文件
 */
function extractTarXz(archivePath, destDir) {
  log(`解压: ${archivePath}`);
  execSync(`tar -xJf "${archivePath}" -C "${destDir}"`, { stdio: 'inherit' });
}

// ============================================================================
//                              平台特定处理
// ============================================================================

/**
 * macOS: 使用 Homebrew 获取 FFmpeg
 */
async function prepareMacOS() {
  ensureDir(FFMPEG_DIR);

  // 检查是否已有 ffmpeg
  const ffmpegPath = path.join(FFMPEG_DIR, 'ffmpeg');
  const ffprobePath = path.join(FFMPEG_DIR, 'ffprobe');
  
  if (fs.existsSync(ffmpegPath) && fs.existsSync(ffprobePath)) {
    log('FFmpeg 已存在，跳过下载');
    return true;
  }

  // 检查系统是否已安装 FFmpeg
  try {
    const ffmpegSystemPath = execSync('which ffmpeg', { encoding: 'utf8' }).trim();
    const ffprobeSystemPath = execSync('which ffprobe', { encoding: 'utf8' }).trim();
    
    log(`发现系统 FFmpeg: ${ffmpegSystemPath}`);
    log(`发现系统 FFprobe: ${ffprobeSystemPath}`);

    // 复制可执行文件
    fs.copyFileSync(ffmpegSystemPath, ffmpegPath);
    fs.copyFileSync(ffprobeSystemPath, ffprobePath);
    fs.chmodSync(ffmpegPath, 0o755);
    fs.chmodSync(ffprobePath, 0o755);

    success('FFmpeg 已复制到资源目录');
    return true;
  } catch {
    log('系统未安装 FFmpeg，尝试使用 Homebrew 安装...');
  }

  // 尝试使用 Homebrew 安装
  try {
    execSync('brew --version', { stdio: 'ignore' });
    log('使用 Homebrew 安装 FFmpeg...');
    execSync('brew install ffmpeg', { stdio: 'inherit' });

    // 再次获取路径
    const ffmpegSystemPath = execSync('which ffmpeg', { encoding: 'utf8' }).trim();
    const ffprobeSystemPath = execSync('which ffprobe', { encoding: 'utf8' }).trim();
    
    fs.copyFileSync(ffmpegSystemPath, ffmpegPath);
    fs.copyFileSync(ffprobeSystemPath, ffprobePath);
    fs.chmodSync(ffmpegPath, 0o755);
    fs.chmodSync(ffprobePath, 0o755);

    success('FFmpeg 已安装并复制到资源目录');
    return true;
  } catch (err) {
    error(`Homebrew 安装失败: ${err.message}`);
  }

  // 尝试下载预编译版本
  log('尝试下载预编译版本...');
  const tempFile = path.join(os.tmpdir(), 'ffmpeg.zip');

  try {
    const arch = process.arch === 'arm64' ? 'arm64' : 'x64';
    await downloadFile(FFMPEG_SOURCES.darwin[arch], tempFile);
    extractZip(tempFile, FFMPEG_DIR);

    // 查找 ffmpeg 可执行文件
    const files = fs.readdirSync(FFMPEG_DIR);
    const ffmpegFile = files.find((f) => f === 'ffmpeg' || f.startsWith('ffmpeg'));

    if (ffmpegFile) {
      // 确保文件在正确位置
      const sourcePath = path.join(FFMPEG_DIR, ffmpegFile);
      if (sourcePath !== ffmpegPath && fs.existsSync(sourcePath)) {
        fs.renameSync(sourcePath, ffmpegPath);
      }
      fs.chmodSync(ffmpegPath, 0o755);
      success('FFmpeg 已下载');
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
  ensureDir(FFMPEG_DIR);

  // 检查是否已有 ffmpeg.exe
  const ffmpegExe = path.join(FFMPEG_DIR, 'ffmpeg.exe');
  const ffprobeExe = path.join(FFMPEG_DIR, 'ffprobe.exe');
  
  if (fs.existsSync(ffmpegExe) && fs.existsSync(ffprobeExe)) {
    log('FFmpeg 已存在，跳过下载');
    return true;
  }

  // 下载预编译版本
  log('下载 Windows 版 FFmpeg...');
  const tempFile = path.join(os.tmpdir(), 'ffmpeg.zip');

  try {
    await downloadFile(FFMPEG_SOURCES.win32.url, tempFile);
    extractZip(tempFile, FFMPEG_DIR);

    // 查找并移动文件（通常解压后在子目录中）
    const subDirs = fs.readdirSync(FFMPEG_DIR).filter((f) => {
      return fs.statSync(path.join(FFMPEG_DIR, f)).isDirectory();
    });

    for (const subDir of subDirs) {
      const binDir = path.join(FFMPEG_DIR, subDir, 'bin');
      if (fs.existsSync(binDir)) {
        const binFiles = fs.readdirSync(binDir);
        for (const file of binFiles) {
          if (file.endsWith('.exe')) {
            fs.renameSync(path.join(binDir, file), path.join(FFMPEG_DIR, file));
          }
        }
      }
      // 清理子目录
      fs.rmSync(path.join(FFMPEG_DIR, subDir), { recursive: true, force: true });
    }

    if (fs.existsSync(ffmpegExe)) {
      success('FFmpeg 已下载');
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
 * Linux: 下载静态构建版本
 */
async function prepareLinux() {
  ensureDir(FFMPEG_DIR);

  // 检查是否已有 ffmpeg
  const ffmpegPath = path.join(FFMPEG_DIR, 'ffmpeg');
  const ffprobePath = path.join(FFMPEG_DIR, 'ffprobe');
  
  if (fs.existsSync(ffmpegPath) && fs.existsSync(ffprobePath)) {
    log('FFmpeg 已存在，跳过下载');
    return true;
  }

  // 检查系统是否已安装
  try {
    const systemFfmpeg = execSync('which ffmpeg', { encoding: 'utf8' }).trim();
    const systemFfprobe = execSync('which ffprobe', { encoding: 'utf8' }).trim();
    
    log(`发现系统 FFmpeg: ${systemFfmpeg}`);
    
    fs.copyFileSync(systemFfmpeg, ffmpegPath);
    fs.copyFileSync(systemFfprobe, ffprobePath);
    fs.chmodSync(ffmpegPath, 0o755);
    fs.chmodSync(ffprobePath, 0o755);

    success('FFmpeg 已复制');
    return true;
  } catch {
    log('系统未安装 FFmpeg');
  }

  // 下载静态构建版本
  log('下载 Linux 版 FFmpeg...');
  const tempFile = path.join(os.tmpdir(), 'ffmpeg.tar.xz');

  try {
    await downloadFile(FFMPEG_SOURCES.linux.url, tempFile);
    extractTarXz(tempFile, FFMPEG_DIR);

    // 查找并移动文件
    const subDirs = fs.readdirSync(FFMPEG_DIR).filter((f) => {
      return fs.statSync(path.join(FFMPEG_DIR, f)).isDirectory();
    });

    for (const subDir of subDirs) {
      const ffmpegSrc = path.join(FFMPEG_DIR, subDir, 'ffmpeg');
      const ffprobeSrc = path.join(FFMPEG_DIR, subDir, 'ffprobe');
      
      if (fs.existsSync(ffmpegSrc)) {
        fs.renameSync(ffmpegSrc, ffmpegPath);
      }
      if (fs.existsSync(ffprobeSrc)) {
        fs.renameSync(ffprobeSrc, ffprobePath);
      }
      // 清理子目录
      fs.rmSync(path.join(FFMPEG_DIR, subDir), { recursive: true, force: true });
    }

    if (fs.existsSync(ffmpegPath)) {
      fs.chmodSync(ffmpegPath, 0o755);
      fs.chmodSync(ffprobePath, 0o755);
      success('FFmpeg 已下载');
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

// ============================================================================
//                              主函数
// ============================================================================

async function main() {
  console.log('');
  console.log('╔═══════════════════════════════════════╗');
  console.log('║     FFmpeg 下载与准备脚本             ║');
  console.log('╚═══════════════════════════════════════╝');
  console.log('');

  const platform = process.platform;
  log(`检测到平台: ${platform}`);
  log(`CPU 架构: ${process.arch}`);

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
    success('FFmpeg 准备完成！');
    console.log(`   目录: ${FFMPEG_DIR}`);

    // 列出文件
    if (fs.existsSync(FFMPEG_DIR)) {
      const files = fs.readdirSync(FFMPEG_DIR);
      console.log(`   文件: ${files.length} 个`);
      files.forEach((f) => console.log(`         - ${f}`));
    }
    console.log('');
  } else {
    console.log('');
    error('FFmpeg 准备失败');
    console.log('');
    console.log('请手动安装 FFmpeg:');
    console.log('  macOS:   brew install ffmpeg');
    console.log('  Windows: choco install ffmpeg 或下载: https://ffmpeg.org/download.html');
    console.log('  Linux:   sudo apt install ffmpeg');
    console.log('');
    process.exit(1);
  }
}

main().catch((err) => {
  error(err.message);
  process.exit(1);
});
