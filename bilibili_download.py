#!/usr/bin/env python3
"""
B站视频下载工具 - 使用API直接下载
"""

import requests
import re
import json
import os
import subprocess
import sys

def get_video_info(bvid):
    """获取视频信息"""
    url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Referer': 'https://www.bilibili.com'
    }

    response = requests.get(url, headers=headers, timeout=10)
    data = response.json()

    if data.get('code') != 0:
        return None, f"API错误: {data.get('message')}"

    return data['data'], None


def get_video_url(bvid, cid):
    """获取视频下载链接"""
    url = f"https://api.bilibili.com/x/player/playurl?bvid={bvid}&cid={cid}&qn=16&fnver=0&fnval=16&fourk=0"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Referer': 'https://www.bilibili.com'
    }

    response = requests.get(url, headers=headers, timeout=10)
    data = response.json()

    if data.get('code') != 0:
        return None, f"API错误: {data.get('message')}"

    # 获取音视频信息
    dash = data['data'].get('dash', {})
    audio_list = dash.get('audio', [])

    if audio_list:
        # 返回最高质量的音频
        audio = max(audio_list, key=lambda x: x.get('id', 0))
        return audio.get('baseUrl') or audio.get('base_url'), None

    # 如果没有dash，尝试获取flv/mp4链接
    durl = data['data'].get('durl', [])
    if durl:
        return durl[0].get('url'), None

    return None, "无法获取下载链接"


def download_file(url, output_path, referer='https://www.bilibili.com'):
    """下载文件"""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Referer': referer
    }

    response = requests.get(url, headers=headers, stream=True, timeout=60)
    total_size = int(response.headers.get('content-length', 0))

    downloaded = 0
    with open(output_path, 'wb') as f:
        for chunk in response.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
                downloaded += len(chunk)
                if total_size:
                    percent = (downloaded / total_size) * 100
                    print(f"\r[下载中] {percent:.1f}%", end='', flush=True)

    print(f"\n[完成] 已保存到 {output_path}")
    return True


def main():
    if len(sys.argv) < 2:
        print("使用方法: python3 bilibili_download.py <BV号>")
        sys.exit(1)

    bvid = sys.argv[1]
    if bvid.startswith('BV'):
        bvid = bvid[2:]

    print(f"[信息] 获取视频信息...")
    info, error = get_video_info(bvid)
    if error:
        print(f"[错误] {error}")
        sys.exit(1)

    print(f"[信息] 标题: {info['title']}")
    print(f"[信息] UP主: {info['owner']['name']}")

    cid = info.get('cid')
    if not cid and info.get('pages'):
        cid = info['pages'][0]['cid']

    if not cid:
        print("[错误] 无法获取cid")
        sys.exit(1)

    print(f"[信息] 获取下载链接...")
    video_url, error = get_video_url(bvid, cid)
    if error:
        print(f"[错误] {error}")
        sys.exit(1)

    # 创建下载目录
    download_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads")
    os.makedirs(download_dir, exist_ok=True)

    # 清理文件名
    title = re.sub(r'[\\/:*?"<>|]', '_', info['title'])
    output_path = os.path.join(download_dir, f"{title}.m4a")

    print(f"[信息] 开始下载音频...")
    download_file(video_url, output_path)

    print(f"\n[信息] 音频文件: {output_path}")
    return output_path


if __name__ == "__main__":
    main()