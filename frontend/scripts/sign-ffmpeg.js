#!/usr/bin/env node
const { execSync } = require('child_process');
const path = require('path');
const fs = require('fs');

/**
 * 对 ffmpeg 和 Python 后端二进制文件进行代码签名
 * 这个脚本会在打包后、公证前运行
 * 包含权限修复和签名功能
 */
async function signBinaries(context) {
  const { appOutDir, electronPlatformName } = context;
  
  console.log(`[afterPack] 平台: ${electronPlatformName}`);
  console.log(`[afterPack] 输出目录: ${appOutDir}`);

  // 步骤 1: 修复权限（所有平台）
  if (electronPlatformName === 'darwin') {
    const appName = context.packager.appInfo.productFilename;
    const resourcesPath = path.join(appOutDir, `${appName}.app`, 'Contents', 'Resources');
    fixPermissions(resourcesPath);
  } else if (electronPlatformName === 'linux') {
    const resourcesPath = path.join(appOutDir, 'resources');
    fixPermissions(resourcesPath);
  }
  // Windows 不需要修复权限

  // 步骤 2: 只在 macOS 平台执行签名
  if (electronPlatformName !== 'darwin') {
    console.log('⏭️  跳过二进制签名：非 macOS 平台');
    return;
  }

  // 检查是否跳过签名
  if (process.env.CSC_IDENTITY_AUTO_DISCOVERY === 'false' || process.env.SKIP_SIGN === 'true') {
    console.log('⏭️  跳过二进制签名：CSC_IDENTITY_AUTO_DISCOVERY=false 或 SKIP_SIGN=true');
    return;
  }

  console.log('🔐 开始对二进制文件进行签名...');

  const appPath = path.join(
    context.appOutDir,
    `${context.packager.appInfo.productFilename}.app`
  );

  const resourcesPath = path.join(appPath, 'Contents/Resources');

  // 需要签名的二进制文件路径
  const binaryPaths = [
    // FFmpeg 二进制文件 (支持多种命名)
    path.join(resourcesPath, 'ffmpeg/ffmpeg'),
    path.join(resourcesPath, 'ffmpeg/ffprobe'),
    path.join(resourcesPath, 'ffmpeg/ffmpeg-darwin'),
    path.join(resourcesPath, 'ffmpeg/ffprobe-darwin'),
    // MPV 播放器
    path.join(resourcesPath, 'mpv/mpv'),
    // Python 后端二进制文件
    path.join(resourcesPath, 'ai-movie-backend/ai-movie-backend'),
  ];

  // 从环境变量获取签名身份，支持多种命名方式
  const identity = process.env.SIGNING_IDENTITY || 
                   process.env.APPLE_SIGNING_IDENTITY ||
                   process.env.CSC_NAME ||
                   'yi liu (3DP337K4T3)';
  console.log(`🆔 使用签名身份: ${identity}`);

  const entitlementsPath = path.join(__dirname, '../build/entitlements.mac.plist');
  console.log(`📋 权限文件: ${entitlementsPath}`);

  for (const binaryPath of binaryPaths) {
    if (!fs.existsSync(binaryPath)) {
      console.warn(`⚠️  文件不存在，跳过: ${binaryPath}`);
      continue;
    }

    try {
      console.log(`📝 正在签名: ${path.basename(binaryPath)}`);
      
      // 设置执行权限
      execSync(`chmod +x "${binaryPath}"`, { stdio: 'inherit' });
      
      // 对二进制文件进行签名，添加重试机制
      let signSuccess = false;
      let lastError = null;
      const maxRetries = 3;
      
      for (let i = 0; i < maxRetries; i++) {
        try {
          console.log(`📝 签名尝试 ${i + 1}/${maxRetries}...`);
          
          // 对二进制文件进行签名
          const signCmd = `codesign --force --sign "${identity}" \
            --options runtime \
            --timestamp \
            --entitlements "${entitlementsPath}" \
            "${binaryPath}"`;
          
          execSync(signCmd, { stdio: 'pipe' });
          signSuccess = true;
          break;
        } catch (err) {
          lastError = err;
          console.warn(`⚠️  签名尝试 ${i + 1} 失败${i < maxRetries - 1 ? '，等待 2 秒后重试...' : ''}`);
          if (i < maxRetries - 1) {
            // 等待 2 秒后重试
            execSync('sleep 2');
          }
        }
      }
      
      if (!signSuccess) {
        // 如果时间戳服务不可用，尝试不使用时间戳签名（仅用于本地测试）
        console.warn('⚠️  时间戳服务不可用，尝试不使用时间戳进行签名（仅限本地测试）...');
        try {
          const signCmdNoTimestamp = `codesign --force --sign "${identity}" \
            --options runtime \
            --entitlements "${entitlementsPath}" \
            "${binaryPath}"`;
          
          execSync(signCmdNoTimestamp, { stdio: 'inherit' });
          console.log('⚠️  使用无时间戳签名成功（此版本不适用于分发）');
        } catch (noTimestampError) {
          console.error(`❌ 签名失败: ${path.basename(binaryPath)}`);
          console.error('错误信息:', lastError?.message || noTimestampError.message);
          throw lastError || noTimestampError;
        }
      }
      
      // 验证签名
      execSync(`codesign --verify --deep --strict --verbose=2 "${binaryPath}"`, { stdio: 'inherit' });
      
      console.log(`✅ 签名成功: ${path.basename(binaryPath)}`);
    } catch (error) {
      console.error(`❌ 签名失败: ${path.basename(binaryPath)}`);
      console.error('错误信息:', error.message);
      throw error;
    }
  }

  console.log('🎉 所有二进制文件签名完成！');
}

/**
 * 修复可执行文件权限
 */
function fixPermissions(resourcesPath) {
  // 修复 Python 后端可执行文件
  const pyExecutables = [path.join(resourcesPath, 'ai-movie-backend', 'ai-movie-backend')];

  // 修复 FFmpeg 可执行文件
  const ffmpegExecutables = [
    path.join(resourcesPath, 'ffmpeg', 'ffmpeg'),
    path.join(resourcesPath, 'ffmpeg', 'ffprobe'),
    path.join(resourcesPath, 'ffmpeg', 'ffmpeg-darwin'),
    path.join(resourcesPath, 'ffmpeg', 'ffprobe-darwin'),
    path.join(resourcesPath, 'ffmpeg', 'ffmpeg-linux'),
    path.join(resourcesPath, 'ffmpeg', 'ffprobe-linux'),
    // MPV
    path.join(resourcesPath, 'mpv', 'mpv'),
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

module.exports = signBinaries;
