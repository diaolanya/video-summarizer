# B站视频总结程序

自动下载B站视频并使用Whisper语音识别转录，生成视频内容总结。

## 功能特点

- 支持B站视频链接或BV号
- 自动获取视频字幕（如果视频有字幕）
- 使用Playwright无头浏览器绕过B站反爬机制
- OpenAI Whisper语音识别转录
- 生成视频内容总结
- 支持本地视频文件处理

## 环境要求

- Python 3.10+
- Linux系统（已测试Ubuntu/Debian）
- 网络连接

## 安装步骤

### 1. 安装Python依赖

```bash
pip install requests openai-whisper playwright -i https://mirrors.aliyun.com/pypi/simple/ --user --break-system-packages
```

### 2. 安装系统依赖

```bash
sudo apt-get update
sudo apt-get install -y libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2t64 libpango-1.0-0 libcairo2
```

### 3. 安装yt-dlp（视频下载工具）

```bash
curl -L https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp -o ~/.local/bin/yt-dlp
chmod +x ~/.local/bin/yt-dlp
```

### 4. 安装ffmpeg（音频处理工具）

```bash
curl -L "https://cdn.npmmirror.com/binaries/ffmpeg/master/latest/linux64/ffmpeg.tar.xz" -o /tmp/ffmpeg.tar.xz
tar -xf /tmp/ffmpeg.tar.xz -C /tmp
cp /tmp/ffmpeg-master-latest-linux64-gpl/bin/ffmpeg ~/.local/bin/
cp /tmp/ffmpeg-master-latest-linux64-gpl/bin/ffprobe ~/.local/bin/
chmod +x ~/.local/bin/ffmpeg ~/.local/bin/ffprobe
```

### 5. 下载Chrome浏览器（用于绕过反爬）

```bash
mkdir -p ~/.cache/ms-playwright/chromium-1140
curl -L "https://cdn.npmmirror.com/binaries/chrome-for-testing/114.0.5735.90/linux64/chrome-linux64.zip" -o /tmp/chromium.zip
python3 -c "import zipfile; zipfile.ZipFile('/tmp/chromium.zip').extractall('/tmp/')"
mv /tmp/chrome-linux64 ~/.cache/ms-playwright/chromium-1140/
chmod +x ~/.cache/ms-playwright/chromium-1140/chrome-linux64/chrome
```

## 使用方法

### 基本用法

```bash
# 进入程序目录
cd /home/diaolan/claude/video-summarizer

# 运行程序
python3 video_summarizer.py <视频链接或BV号>
```

### 支持的输入格式

```bash
# BV号
python3 video_summarizer.py BV1mVwszqERJ

# 完整链接
python3 video_summarizer.py https://www.bilibili.com/video/BV1mVwszqERJ

# 短链接
python3 video_summarizer.py https://b23.tv/BV1mVwszqERJ

# 本地视频文件
python3 video_summarizer.py --file /path/to/video.mp4
```

### 长视频处理

对于较长的视频（如20分钟以上），建议在后台运行：

```bash
# 使用nohup在后台运行
nohup python3 video_summarizer.py BV号 > output.log 2>&1 &

# 查看进度
tail -f output.log

# 查看进程状态
ps aux | grep whisper
```

## 输出说明

### 输出文件

程序会在 `downloads/` 目录下生成以下文件：

| 文件         | 说明                  |
| ------------ | --------------------- |
| `{BV号}.mp3` | 下载的音频文件        |
| `{BV号}.txt` | Whisper转录的文本结果 |

### 控制台输出

程序会输出：

- 视频标题、UP主、时长
- 字幕获取状态
- 音频下载进度
- 语音转录结果
- 内容总结

## 配置选项

编辑 `video_summarizer.py` 文件顶部的配置区域：

```python
# Whisper模型大小: tiny, base, small, medium, large
WHISPER_MODEL = "base"
```

### Whisper模型选择

| 模型   | 大小 | 速度 | 准确度 | 适用场景          |
| ------ | ---- | ---- | ------ | ----------------- |
| tiny   | 最小 | 最快 | 较低   | 快速预览          |
| base   | 小   | 快   | 中等   | 短视频（<10分钟） |
| small  | 中   | 中等 | 较好   | 中等视频          |
| medium | 大   | 慢   | 好     | 长视频            |
| large  | 最大 | 最慢 | 最好   | 需要高准确度      |

## 工作原理

```
1. 获取视频信息
   ↓
2. 检查是否有字幕
   ├── 有字幕 → 直接获取字幕内容
   └── 无字幕 → 继续下载
       ↓
3. Playwright启动无头浏览器
   ↓
4. 访问视频页面获取cookies
   ↓
5. yt-dlp使用cookies下载音频
   ↓
6. Whisper语音识别转录
   ↓
7. 输出总结
```

## 常见问题

### Q: 提示"HTTP 412"错误

这是B站反爬机制。本程序使用Playwright无头浏览器获取cookies来绕过此限制。请确保已正确安装Chrome浏览器。

### Q: 转录时间过长

28分钟的视频在CPU上使用base模型大约需要20-30分钟。可以：

- 使用更小的模型（tiny）
- 使用有字幕的视频
- 确保系统资源充足

### Q: ffmpeg not found

确保ffmpeg已安装并在PATH中：

```bash
export PATH="$HOME/.local/bin:$PATH"
```

### Q: 转录质量不佳

- 尝试使用更大的模型（small或medium）
- 对于混合语言视频，Whisper会自动识别
- 背景音乐或噪音会影响转录质量

## 文件结构

```
video-summarizer/
├── video_summarizer.py    # 主程序
├── bilibili_playwright.py # Playwright版本（备用）
├── bilibili_selenium.py   # Selenium版本（备用）
├── README.md              # 本文档
└── downloads/             # 下载文件目录
    ├── BVxxx.mp3          # 音频文件
    └── BVxxx.txt          # 转录结果
```

## 更新日志

- 2026-03-15: 初始版本，支持B站视频下载和Whisper转录
- 使用Playwright绕过B站反爬机制
- 支持有字幕视频直接获取字幕
