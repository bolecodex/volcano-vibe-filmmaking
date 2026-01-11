#!/usr/bin/env node
const { argv } = require('yargs');

async function notarizeApp(options) {
  try {
    console.log('🚀 开始公证流程...');
    console.log('📋 公证配置信息:');
    
    // 动态导入 ES 模块
    const { notarize } = await import('@electron/notarize');
    
    var appPath;
    const { isFromMain } = options;
    if (isFromMain) {
      appPath = argv.appPath || "release/mac-arm64/速推AI.app";
      console.log('📁 运行模式: 主脚本模式');
    } else {
        const { electronPlatformName, appOutDir } = options;
        console.log(`🖥️  目标平台: ${electronPlatformName}`);
        if (electronPlatformName !== 'darwin') {
          console.log('⏭️  跳过公证：非 macOS 平台');
          return;
        }
        const appName = options.packager.appInfo.productFilename;
        appPath = `${appOutDir}/${appName}.app`;
        console.log('📁 运行模式: 构建后钩子模式');
        console.log(`📦 应用名称: ${appName}`);
        console.log(`📂 输出目录: ${appOutDir}`);
    }
    
    console.log(`📱 应用路径: ${appPath}`);
    
    // 检查文件大小
    const fs = require('fs');
    const path = require('path');
    const { exec } = require('child_process');
    const { promisify } = require('util');
    const execAsync = promisify(exec);
    
    try {
      const { stdout } = await execAsync(`du -sh "${appPath}"`);
      const fileSize = stdout.split('\t')[0];
      console.log(`📦 应用包大小: ${fileSize}`);
      if (fileSize.includes('G') || parseInt(fileSize) > 500) {
        console.log('⚠️  文件较大，上传可能需要较长时间，请耐心等待...');
      }
    } catch (e) {
      console.log('📦 无法获取文件大小信息');
    }
    
    // 支持两种环境变量命名风格
    const args = {
      appPath: appPath,
      appleId: argv.appleId || process.env.XC_APPLE_ID || process.env.APPLE_ID,
      appleIdPassword: argv.password || process.env.XC_APPLE_APP_SPECIFIC_PASSWORD || process.env.APPLE_APP_SPECIFIC_PASSWORD,
      teamId: argv.teamId || process.env.XC_APPLE_TEAM_ID || process.env.APPLE_TEAM_ID,
    };

    console.log(`🆔 Apple ID: ${args.appleId ? `${args.appleId.substring(0, 3)}***${args.appleId.substring(args.appleId.length - 3)}` : '未设置'}`);
    console.log(`🔑 密码: ${args.appleIdPassword ? '已设置' : '未设置'}`);
    console.log(`👥 团队 ID: ${args.teamId || '未设置'}`);
    
    // 检查是否配置了公证所需的认证信息
    if (!args.appleId || !args.appleIdPassword || !args.teamId) {
      console.log('⚠️  未配置完整的公证认证信息，跳过公证步骤');
      console.log('💡 如需公证，请设置以下环境变量:');
      console.log('   - APPLE_ID 或 XC_APPLE_ID (Apple ID)');
      console.log('   - APPLE_APP_SPECIFIC_PASSWORD 或 XC_APPLE_APP_SPECIFIC_PASSWORD (应用专用密码)');
      console.log('   - APPLE_TEAM_ID 或 XC_APPLE_TEAM_ID (团队 ID)');
      console.log('✅ 应用已签名完成，可以在本地使用');
      return;
    }
    
    console.log('⏳ 正在提交应用进行公证...');
    console.log('📝 注意：公证过程可能需要10-30分钟，大文件需要更长时间');
    console.log('🌐 如果长时间无响应，可能是网络问题或Apple服务器繁忙');
    
    // 设置进度提示
    const progressInterval = setInterval(() => {
      console.log('⏰ 公证仍在进行中，请继续等待...');
    }, 60000); // 每分钟提示一次
    
    try {
      await notarize(args);
      clearInterval(progressInterval);
      console.log('🎉 公证成功完成!');
      console.log('✅ 应用已通过 Apple 公证，可以安全分发。');
    } catch (notarizeError) {
      clearInterval(progressInterval);
      throw notarizeError;
    }
    
  } catch (error) {
    console.error('❌ 公证失败!');
    console.error('💡 错误详情:', error.message);
    
    if (error.message.includes('timeout') || error.message.includes('TIMEOUT')) {
      console.error('⏰ 公证超时 - 可能的解决方案:');
      console.error('   1. 检查网络连接是否稳定');
      console.error('   2. 稍后重试（Apple服务器可能繁忙）');
      console.error('   3. 尝试在网络较好的环境下重新运行');
    }
    
    if (error.code) {
      console.error('🔍 错误代码:', error.code);
    }
    if (error.stderr) {
      console.error('📄 标准错误输出:', error.stderr);
    }
    
    console.error('🛠️  如果问题持续，建议:');
    console.error('   - 检查Apple Developer System Status');
    console.error('   - 确认Apple ID和密码正确');
    console.error('   - 尝试使用不同的网络环境');
    
    process.exit(1);
  }
}

exports.default = notarizeApp;

if (require.main === module) {
  (async () => {
    await notarizeApp({isFromMain: true});
  })();
}
