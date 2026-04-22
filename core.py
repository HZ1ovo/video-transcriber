"""
核心处理逻辑：下载视频音频 → 分片 → Whisper API 转录
"""
import os
import json
import math
import subprocess
import tempfile
from typing import Optional, Callable

import yt_dlp
from openai import OpenAI

# Whisper API 单文件上限 25MB，留一点余量
MAX_BYTES = 24 * 1024 * 1024


# ── 下载 ──────────────────────────────────────────────────────────────────────

def download_audio(url: str, output_dir: str,
                   on_progress: Optional[Callable[[str], None]] = None) -> str:
    """用 yt-dlp 下载音频并转换为 mp3，返回文件路径。"""

    def hook(d):
        if d["status"] == "downloading" and on_progress:
            pct = d.get("_percent_str", "").strip()
            on_progress(f"下载中 {pct}")

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(output_dir, "audio.%(ext)s"),
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "64",   # 低码率，减小文件体积
        }],
        "progress_hooks": [hook],
        "quiet": True,
        "no_warnings": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

    # 找到下载的 mp3
    for fname in os.listdir(output_dir):
        if fname.endswith(".mp3"):
            return os.path.join(output_dir, fname)

    raise FileNotFoundError("音频下载失败，未找到 mp3 文件")


# ── 分片（应对超大文件）──────────────────────────────────────────────────────

def _get_duration(path: str) -> float:
    """用 ffprobe 获取音频时长（秒）。"""
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json",
         "-show_format", path],
        capture_output=True, text=True, check=True
    )
    info = json.loads(result.stdout)
    return float(info["format"]["duration"])


def split_audio(path: str, output_dir: str) -> list[str]:
    """若文件超过限制则用 ffmpeg 切片，否则直接返回原路径列表。"""
    size = os.path.getsize(path)
    if size <= MAX_BYTES:
        return [path]

    duration = _get_duration(path)
    num_chunks = math.ceil(size / MAX_BYTES)
    chunk_dur = duration / num_chunks

    chunks = []
    for i in range(num_chunks):
        start = i * chunk_dur
        out = os.path.join(output_dir, f"chunk_{i:03d}.mp3")
        subprocess.run(
            ["ffmpeg", "-y", "-i", path,
             "-ss", str(start), "-t", str(chunk_dur),
             "-acodec", "copy", out],
            capture_output=True, check=True
        )
        chunks.append(out)

    return chunks


# ── 转录 ──────────────────────────────────────────────────────────────────────

def transcribe_chunks(chunks: list[str], client: OpenAI,
                      language: Optional[str],
                      on_progress: Optional[Callable[[str], None]] = None) -> str:
    """逐片调用 Whisper API，拼接结果。"""
    parts = []
    total = len(chunks)

    for i, chunk_path in enumerate(chunks, 1):
        if on_progress:
            label = f"（第 {i}/{total} 段）" if total > 1 else ""
            on_progress(f"正在转录{label}...")

        with open(chunk_path, "rb") as f:
            kwargs = {"model": "whisper-1", "file": f, "response_format": "text"}
            if language:
                kwargs["language"] = language
            text = client.audio.transcriptions.create(**kwargs)

        parts.append(text)

    return "\n".join(parts)


# ── 主入口 ────────────────────────────────────────────────────────────────────

def process_video(
    url: str,
    api_key: str,
    language: Optional[str] = "zh",
    base_url: Optional[str] = None,
    on_progress: Optional[Callable[[str], None]] = None,
) -> tuple[Optional[str], Optional[str]]:
    """
    完整流程：下载 → 分片 → 转录。
    返回 (文本, None) 或 (None, 错误信息)。
    """
    try:
        client_kwargs = {"api_key": api_key}
        if base_url and base_url.strip():
            client_kwargs["base_url"] = base_url.strip()
        client = OpenAI(**client_kwargs)

        with tempfile.TemporaryDirectory() as tmp:
            # 1. 下载
            if on_progress:
                on_progress("正在获取视频信息...")
            audio_path = download_audio(url, tmp, on_progress)

            # 2. 分片
            if on_progress:
                on_progress("正在处理音频...")
            chunks = split_audio(audio_path, tmp)

            # 3. 转录
            text = transcribe_chunks(chunks, client, language, on_progress)

        return text, None

    except Exception as exc:
        msg = str(exc)
        if "ffmpeg" in msg.lower() or "ffprobe" in msg.lower():
            return None, "未找到 ffmpeg，请确认已安装并加入 PATH（见 README）"
        if "authentication" in msg.lower() or "api_key" in msg.lower() or "401" in msg:
            return None, "API Key 无效，请检查后重试"
        if "unsupported url" in msg.lower():
            return None, "不支持的链接，请确认为 B站或小红书视频 URL"
        if "ffprobe" in msg.lower():
            return None, "ffprobe 未找到，请安装 ffmpeg（含 ffprobe）"
        return None, f"处理出错：{msg}"
