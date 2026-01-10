/**
 * electron-builder afterPack 钩子
 *
 * 修复 Mac/Linux 下 Python 可执行文件的权限问题
 */

const fs = require('fs');
const path = require('path');

exports.default = async function (context) {
  const { appOutDir, electronPlatformName } = context;

  console.log(`[afterPack] 平台: ${electronPlatformName}`);
  console.log(`[afterPack] 输出目录: ${appOutDir}`);

  if (electronPlatformName === 'darwin') {
    // macOS: 修复 .app 包内的权限
    const appName = context.packager.appInfo.productFilename;
    const resourcesPath = path.join(appOutDir, `${appName}.app`, 'Contents', 'Resources');

    fixPermissions(resourcesPath);
  } else if (electronPlatformName === 'linux') {
    // Linux: 修复 resources 目录内的权限
    const resourcesPath = path.join(appOutDir, 'resources');
    fixPermissions(resourcesPath);
  }
  // Windows 不需要修复权限
};

function fixPermissions(resourcesPath) {
  // 修复 Python 后端可执行文件
  const pyExecutables = [path.join(resourcesPath, 'ai-movie-backend', 'ai-movie-backend')];

  // 修复 FFmpeg 可执行文件
  const ffmpegExecutables = [
    path.join(resourcesPath, 'ffmpeg', 'ffmpeg-darwin'),
    path.join(resourcesPath, 'ffmpeg', 'ffprobe-darwin'),
    path.join(resourcesPath, 'ffmpeg', 'ffmpeg-linux'),
    path.join(resourcesPath, 'ffmpeg', 'ffprobe-linux')
  ];

  const allExecutables = [...pyExecutables, ...ffmpegExecutables];

  for (const execPath of allExecutables) {
    if (fs.existsSync(execPath)) {
      try {
        fs.chmodSync(execPath, '755');
        console.log(`[afterPack] 已修复权限: ${execPath}`);
      } catch (err) {
        console.warn(`[afterPack] 修复权限失败: ${execPath}`, err.message);
      }
    }
  }
}
