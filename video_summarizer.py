#!/usr/bin/env python3
"""
B站视频总结程序
- 输入视频链接或BV号
- 下载视频音频并使用Whisper转录
- 总结视频主要内容
"""

import requests
import re
import json
import sys
import os
import subprocess
from datetime import timedelta

# ============ 配置区域 ============
# 工具路径
YT_DLP = os.path.expanduser("~/.local/bin/yt-dlp")
FFMPEG = os.path.expanduser("~/.local/bin/ffmpeg")
WHISPER = "whisper"  # 使用Python包
CHROME_PATH = os.path.expanduser("~/.cache/ms-playwright/chromium-1140/chrome-linux64/chrome")

# 下载目录
DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads")

# Whisper模型大小: tiny, base, small, medium, large
WHISPER_MODEL = "base"  # 小视频用base即可
# =================================


def extract_bvid(url_or_bvid):
    """从URL或BV号中提取BV号"""
    if url_or_bvid.startswith('BV'):
        return url_or_bvid
    match = re.search(r'(BV[\w]+)', url_or_bvid)
    if match:
        return match.group(1)
    return None


def get_video_info(bvid):
    """获取视频信息"""
    url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Referer': 'https://www.bilibili.com'
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)
        data = response.json()

        if data.get('code') != 0:
            return None, f"API错误: {data.get('message', '未知错误')}"

        info = data['data']

        # 获取字幕列表
        subtitles = []
        subtitle_list = info.get('subtitle', {}).get('list', [])
        for sub in subtitle_list:
            subtitles.append({
                'lang': sub.get('lan_doc', '未知语言'),
                'url': 'https:' + sub.get('subtitle_url', '') if sub.get('subtitle_url') else None
            })

        return {
            'bvid': bvid,
            'aid': info.get('aid'),
            'title': info.get('title'),
            'desc': info.get('desc', ''),
            'owner': info.get('owner', {}).get('name', '未知'),
            'duration': info.get('duration', 0),
            'view': info.get('stat', {}).get('view', 0),
            'like': info.get('stat', {}).get('like', 0),
            'danmaku': info.get('stat', {}).get('danmaku', 0),
            'cid': info.get('cid'),
            'subtitles': subtitles,
        }, None

    except Exception as e:
        return None, f"请求失败: {e}"


def get_subtitle_content(subtitle_url):
    """获取字幕内容"""
    if not subtitle_url:
        return None

    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://www.bilibili.com'
        }
        response = requests.get(subtitle_url, headers=headers, timeout=10)
        data = response.json()

        subtitles = data.get('body', [])
        # 返回带时间戳的字幕
        result = []
        for s in subtitles:
            time = s.get('from', 0)
            content = s.get('content', '')
            mins, secs = divmod(int(time), 60)
            result.append(f"[{mins:02d}:{secs:02d}] {content}")

        return '\n'.join(result)

    except Exception as e:
        print(f"[警告] 获取字幕失败: {e}")
        return None


def download_audio(bvid, output_dir):
    """下载视频音频 - 使用Playwright获取cookies后下载"""
    os.makedirs(output_dir, exist_ok=True)
    url = f"https://www.bilibili.com/video/{bvid}"

    print(f"[信息] 使用Playwright获取cookies...")

    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                executable_path=CHROME_PATH,
                args=['--no-sandbox', '--disable-dev-shm-usage']
            )
            context = browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            )
            page = context.new_page()
            page.goto(url, wait_until='networkidle', timeout=60000)

            # 获取cookies
            cookies = {c['name']: c['value'] for c in context.cookies()}
            browser.close()

        # 保存cookies到文件
        cookie_file = os.path.join(output_dir, 'cookies.txt')
        with open(cookie_file, 'w') as f:
            f.write("# Netscape HTTP Cookie File\n")
            for name, value in cookies.items():
                f.write(f".bilibili.com\tTRUE\t/\tFALSE\t0\t{name}\t{value}\n")

        print(f"[信息] 正在下载音频...")

        output_template = os.path.join(output_dir, f"{bvid}.%(ext)s")

        cmd = [
            YT_DLP,
            '-x',  # 只下载音频
            '--audio-format', 'mp3',
            '--audio-quality', '0',  # 最佳质量
            '-o', output_template,
            '--no-playlist',
            '--no-check-certificate',
            '--cookies', cookie_file,
            '--ffmpeg-location', os.path.dirname(FFMPEG),
            '--user-agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            '--referer', 'https://www.bilibili.com',
            url
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        # 清理cookies文件
        if os.path.exists(cookie_file):
            os.remove(cookie_file)

        if result.returncode != 0:
            print(f"[错误] 下载失败: {result.stderr}")
            return None

        # 查找下载的文件
        for f in os.listdir(output_dir):
            if f.startswith(bvid) and f.endswith('.mp3'):
                return os.path.join(output_dir, f)

        return None

    except ImportError:
        print("[警告] Playwright未安装，尝试直接下载...")
        # 回退到直接下载
        output_template = os.path.join(output_dir, f"{bvid}.%(ext)s")
        cmd = [
            YT_DLP,
            '-x',
            '--audio-format', 'mp3',
            '--audio-quality', '0',
            '-o', output_template,
            '--no-playlist',
            '--no-check-certificate',
            '--user-agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            '--referer', 'https://www.bilibili.com',
            url
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if result.returncode != 0:
                print(f"[错误] 下载失败: {result.stderr}")
                return None

            for f in os.listdir(output_dir):
                if f.startswith(bvid) and f.endswith('.mp3'):
                    return os.path.join(output_dir, f)
            return None
        except Exception as e:
            print(f"[错误] 下载异常: {e}")
            return None

    except Exception as e:
        print(f"[错误] 下载异常: {e}")
        return None


def transcribe_audio(audio_file, model_size="base"):
    """使用Whisper转录音频"""
    print(f"[信息] 正在使用Whisper转录 (模型: {model_size})...")

    # 设置PATH以包含ffmpeg
    env = os.environ.copy()
    env['PATH'] = os.path.dirname(FFMPEG) + ':' + env.get('PATH', '')
    env['PATH'] = os.path.dirname(YT_DLP) + ':' + env['PATH']

    cmd = [
        sys.executable, '-m', 'whisper',
        audio_file,
        '--model', model_size,
        '--language', 'zh',  # 中文
        '--output_format', 'txt',
        '--output_dir', os.path.dirname(audio_file)
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=600)
        if result.returncode != 0:
            print(f"[错误] 转录失败: {result.stderr}")
            return None

        # 读取转录结果
        txt_file = audio_file.replace('.mp3', '.txt')
        if os.path.exists(txt_file):
            with open(txt_file, 'r', encoding='utf-8') as f:
                return f.read()

        return None

    except Exception as e:
        print(f"[错误] 转录异常: {e}")
        return None


def format_duration(seconds):
    """格式化时长"""
    if seconds < 60:
        return f"{seconds}秒"
    elif seconds < 3600:
        return f"{seconds // 60}分{seconds % 60}秒"
    else:
        h = seconds // 3600
        m = (seconds % 3600) // 60
        s = seconds % 60
        return f"{h}小时{m}分{s}秒"


def format_number(num):
    """格式化数字"""
    if num >= 100000000:
        return f"{num / 100000000:.1f}亿"
    elif num >= 10000:
        return f"{num / 10000:.1f}万"
    return str(num)


def summarize_content(title, desc, transcript):
    """总结视频内容"""
    print("\n" + "=" * 60)
    print("📺 B站视频总结")
    print("=" * 60)

    print(f"\n📌 标题: {title}")

    # 如果有转录内容，显示关键内容
    if transcript:
        print("\n" + "-" * 60)
        print("🎤 语音内容转录:")
        print("-" * 60)
        print(transcript[:2000] if len(transcript) > 2000 else transcript)

        print("\n" + "-" * 60)
        print("📋 内容总结:")
        print("-" * 60)

        # 简单总结（后续可以接入LLM做更好的总结）
        lines = transcript.strip().split('\n')
        key_points = []
        for line in lines[:20]:  # 取前20行关键内容
            line = line.strip()
            if line and len(line) > 10:
                # 移除时间戳
                clean = re.sub(r'\[\d{2}:\d{2}\]\s*', '', line)
                if clean:
                    key_points.append(f"• {clean}")

        if key_points:
            print("\n主要内容:")
            for p in key_points[:10]:
                print(p)

    if desc:
        desc_clean = re.sub(r'<[^>]+>', '', desc)
        desc_clean = re.sub(r'\n+', ' ', desc_clean).strip()
        if desc_clean and len(desc_clean) > 20:
            print(f"\n📝 视频简介: {desc_clean[:300]}")

    print("\n" + "=" * 60)


def main():
    """主函数"""
    if len(sys.argv) < 2:
        print("使用方法:")
        print("  从B站链接: python3 video_summarizer.py <视频链接或BV号>")
        print("  从本地文件: python3 video_summarizer.py --file <视频文件路径>")
        print("")
        print("示例:")
        print("  python3 video_summarizer.py BV1mVwszqERJ")
        print("  python3 video_summarizer.py https://www.bilibili.com/video/BV1mVwszqERJ")
        print("  python3 video_summarizer.py --file /path/to/video.mp4")
        sys.exit(1)

    # 处理本地文件
    if sys.argv[1] == '--file':
        if len(sys.argv) < 3:
            print("[错误] 请指定视频文件路径")
            sys.exit(1)

        video_file = sys.argv[2]
        if not os.path.exists(video_file):
            print(f"[错误] 文件不存在: {video_file}")
            sys.exit(1)

        print(f"[信息] 处理本地视频: {video_file}")

        # 转录音频
        transcript = transcribe_audio(video_file, WHISPER_MODEL)
        if not transcript:
            print("[错误] 音频转录失败")
            sys.exit(1)

        print(f"[信息] 转录完成 ({len(transcript)} 字)")

        # 总结
        summarize_content(os.path.basename(video_file), "", transcript)
        return

    url_or_bvid = sys.argv[1]
    force_download = '--download' in sys.argv

    # 提取BV号
    bvid = extract_bvid(url_or_bvid)
    if not bvid:
        print(f"[错误] 无法识别的视频链接或BV号: {url_or_bvid}")
        sys.exit(1)

    print(f"[信息] 正在获取视频信息: {bvid}")

    # 获取视频信息
    info, error = get_video_info(bvid)
    if error:
        print(f"[错误] {error}")
        sys.exit(1)

    print(f"[信息] 视频标题: {info['title']}")
    print(f"[信息] UP主: {info['owner']}")
    print(f"[信息] 时长: {format_duration(info['duration'])}")

    transcript = None

    # 检查是否有字幕
    if info['subtitles'] and not force_download:
        print(f"[信息] 发现 {len(info['subtitles'])} 个字幕，正在获取...")
        first_subtitle = info['subtitles'][0]
        transcript = get_subtitle_content(first_subtitle['url'])
        if transcript:
            print(f"[信息] 已获取字幕内容 ({len(transcript)} 字)")
    else:
        print("[信息] 该视频没有字幕，将下载音频并使用Whisper转录...")

        # 下载音频
        audio_file = download_audio(bvid, DOWNLOAD_DIR)
        if not audio_file:
            print("[错误] 音频下载失败")
            sys.exit(1)

        print(f"[信息] 音频已保存: {audio_file}")

        # 转录音频
        transcript = transcribe_audio(audio_file, WHISPER_MODEL)
        if not transcript:
            print("[错误] 音频转录失败")
            sys.exit(1)

        print(f"[信息] 转录完成 ({len(transcript)} 字)")

    # 总结视频
    summarize_content(info['title'], info['desc'], transcript)


if __name__ == "__main__":
    main()