# 安装 Command Line Tools 指南

## 当前错误

```
Error: No developer tools installed.
Install the Command Line Tools:
  xcode-select --install

Error: 'git' must be installed and in your PATH!
```

## 问题说明

你的 macOS 系统缺少 Command Line Tools（命令行工具），这是安装 Homebrew 包（如 FFmpeg）所必需的。

## 解决方案

### 方法一：使用 GUI 安装（推荐）

在终端中运行以下命令：

```bash
xcode-select --install
```

这会弹出一个对话框，按照以下步骤操作：

1. **点击"安装"按钮**
2. **等待下载完成**（可能需要几分钟到十几分钟，取决于网络速度）
3. **安装完成后，按照提示重启终端**

### 方法二：从 Apple 开发者网站下载

如果方法一不工作，可以：

1. 访问 https://developer.apple.com/download/all/
2. 登录 Apple ID（如果没有，需要注册）
3. 搜索 "Command Line Tools"
4. 下载适合你 macOS 版本的安装包
5. 运行安装包

## 安装完成后的验证

安装完成后，在终端中验证：

```bash
# 检查 git（Command Line Tools 的一部分）
git --version

# 检查 xcode-select 路径
xcode-select -p
```

如果显示版本信息，说明安装成功。

## 安装完成后继续安装 FFmpeg

Command Line Tools 安装完成后，继续安装 FFmpeg：

```bash
brew install ffmpeg
```

## ⚠️ 注意事项

1. **需要网络连接** - 下载 Command Line Tools 需要网络
2. **可能需要一些时间** - 下载和安装可能需要 10-30 分钟
3. **可能需要重启终端** - 安装完成后可能需要关闭并重新打开终端
4. **需要管理员权限** - 安装过程中可能会要求输入密码

## ✅ 完整流程

1. ✅ 安装 Command Line Tools ← **当前步骤**
2. ⏳ 安装 FFmpeg: `brew install ffmpeg`
3. ⏳ 重启后端服务
4. ⏳ 测试音频合并功能
