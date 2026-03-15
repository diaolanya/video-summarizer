#!/usr/bin/env python3
"""
B站视频下载 - 使用Selenium无头浏览器绕过反爬
"""

import os
import sys
import time
import subprocess
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# 配置
CHROMEDRIVER = os.path.expanduser("~/.local/bin/chromedriver")
CHROME_BINARY = os.path.expanduser("~/.cache/ms-playwright/chromium-1140/chrome-linux64/chrome")
DOWNLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads")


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
        subtitles = []
        subtitle_list = info.get('subtitle', {}).get('list', [])
        for sub in subtitle_list:
            subtitles.append({
                'lang': sub.get('lan_doc', '未知语言'),
                'url': 'https:' + sub.get('subtitle_url', '') if sub.get('subtitle_url') else None
            })

        return {
            'bvid': bvid,
            'title': info.get('title'),
            'owner': info.get('owner', {}).get('name', '未知'),
            'duration': info.get('duration', 0),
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


def create_browser():
    """创建无头浏览器"""
    options = Options()
    options.binary_location = CHROME_BINARY
    options.add_argument('--headless=new')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-gpu')
    options.add_argument('--disable-setuid-sandbox')
    options.add_argument('--remote-debugging-port=9222')
    options.add_argument('--disable-software-rasterizer')
    options.add_argument('--disable-extensions')
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_experimental_option('excludeSwitches', ['enable-automation'])
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

    service = Service(executable_path=CHROMEDRIVER)
    driver = webdriver.Chrome(service=service, options=options)

    # 隐藏webdriver特征
    driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
        'source': '''
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined})
        '''
    })

    return driver


def download_with_browser(bvid, output_dir):
    """使用浏览器下载音频"""
    os.makedirs(output_dir, exist_ok=True)
    url = f"https://www.bilibili.com/video/{bvid}"

    print(f"[信息] 启动无头浏览器...")
    driver = None
    try:
        driver = create_browser()
        print(f"[信息] 访问视频页面: {url}")
        driver.get(url)

        # 等待页面加载
        time.sleep(3)

        # 获取cookies
        cookies = {c['name']: c['value'] for c in driver.get_cookies()}

        # 尝试获取视频标题
        try:
            title_elem = driver.find_element(By.TAG_NAME, 'h1')
            title = title_elem.text if title_elem else bvid
        except:
            title = bvid

        print(f"[信息] 视频标题: {title}")

        # 使用yt-dlp配合cookies下载
        import tempfile
        import json

        # 创建Netscape格式的cookies文件
        cookie_file = os.path.join(output_dir, 'cookies.txt')
        with open(cookie_file, 'w') as f:
            for name, value in cookies.items():
                f.write(f".bilibili.com\tTRUE\t/\tFALSE\t0\t{name}\t{value}\n")

        print(f"[信息] 已保存cookies，尝试下载...")

        # 使用yt-dlp配合cookies下载
        output_template = os.path.join(output_dir, f"{bvid}.%(ext)s")
        yt_dlp = os.path.expanduser("~/.local/bin/yt-dlp")

        cmd = [
            yt_dlp,
            '-x',
            '--audio-format', 'mp3',
            '--audio-quality', '0',
            '-o', output_template,
            '--no-playlist',
            '--no-check-certificate',
            '--cookies', cookie_file,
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

    except Exception as e:
        print(f"[错误] 浏览器下载失败: {e}")
        return None
    finally:
        if driver:
            driver.quit()


def transcribe_audio(audio_file, model_size="base"):
    """使用Whisper转录音频"""
    print(f"[信息] 正在使用Whisper转录 (模型: {model_size})...")

    ffmpeg = os.path.expanduser("~/.local/bin/ffmpeg")
    env = os.environ.copy()
    env['PATH'] = os.path.dirname(ffmpeg) + ':' + env.get('PATH', '')

    cmd = [
        sys.executable, '-m', 'whisper',
        audio_file,
        '--model', model_size,
        '--language', 'zh',
        '--output_format', 'txt',
        '--output_dir', os.path.dirname(audio_file),
        '--no_progress_hints'
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=600)
        if result.returncode != 0:
            print(f"[错误] 转录失败: {result.stderr}")
            return None

        txt_file = audio_file.replace('.mp3', '.txt')
        if os.path.exists(txt_file):
            with open(txt_file, 'r', encoding='utf-8') as f:
                return f.read()
        return None
    except Exception as e:
        print(f"[错误] 转录异常: {e}")
        return None


def format_duration(seconds):
    if seconds < 60:
        return f"{seconds}秒"
    elif seconds < 3600:
        return f"{seconds // 60}分{seconds % 60}秒"
    else:
        h = seconds // 3600
        m = (seconds % 3600) // 60
        s = seconds % 60
        return f"{h}小时{m}分{s}秒"


def summarize_content(title, transcript):
    """总结视频内容"""
    print("\n" + "=" * 60)
    print("📺 B站视频总结")
    print("=" * 60)
    print(f"\n📌 标题: {title}")

    if transcript:
        print("\n" + "-" * 60)
        print("🎤 语音内容转录:")
        print("-" * 60)
        print(transcript[:2000] if len(transcript) > 2000 else transcript)

        print("\n" + "-" * 60)
        print("📋 内容总结:")
        print("-" * 60)

        import re
        lines = transcript.strip().split('\n')
        key_points = []
        for line in lines[:20]:
            line = line.strip()
            if line and len(line) > 10:
                clean = re.sub(r'\[\d{2}:\d{2}\]\s*', '', line)
                if clean:
                    key_points.append(f"• {clean}")

        if key_points:
            print("\n主要内容:")
            for p in key_points[:10]:
                print(p)

    print("\n" + "=" * 60)


def main():
    if len(sys.argv) < 2:
        print("使用方法:")
        print("  python3 bilibili_selenium.py <视频链接或BV号>")
        print("  python3 bilibili_selenium.py --file <本地视频文件>")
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
        transcript = transcribe_audio(video_file, "base")
        if not transcript:
            print("[错误] 音频转录失败")
            sys.exit(1)

        print(f"[信息] 转录完成 ({len(transcript)} 字)")
        summarize_content(os.path.basename(video_file), transcript)
        return

    url_or_bvid = sys.argv[1]

    # 提取BV号
    import re
    if url_or_bvid.startswith('BV'):
        bvid = url_or_bvid
    else:
        match = re.search(r'(BV[\w]+)', url_or_bvid)
        if match:
            bvid = match.group(1)
        else:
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
    if info['subtitles']:
        print(f"[信息] 发现 {len(info['subtitles'])} 个字幕，正在获取...")
        first_subtitle = info['subtitles'][0]
        transcript = get_subtitle_content(first_subtitle['url'])
        if transcript:
            print(f"[信息] 已获取字幕内容 ({len(transcript)} 字)")
    else:
        print("[信息] 该视频没有字幕，使用无头浏览器下载...")

        # 使用浏览器下载
        audio_file = download_with_browser(bvid, DOWNLOAD_DIR)
        if not audio_file:
            print("[错误] 音频下载失败")
            sys.exit(1)

        print(f"[信息] 音频已保存: {audio_file}")

        # 转录音频
        transcript = transcribe_audio(audio_file, "base")
        if not transcript:
            print("[错误] 音频转录失败")
            sys.exit(1)

        print(f"[信息] 转录完成 ({len(transcript)} 字)")

    # 总结视频
    summarize_content(info['title'], transcript)


if __name__ == "__main__":
    main()