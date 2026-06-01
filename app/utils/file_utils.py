from __future__ import annotations

import hashlib
import os
import platform
import re
import subprocess
from pathlib import Path
from typing import Optional

import httpx

from app.utils.logger import log


def _unique_path(path: str) -> str:
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    counter = 1
    while True:
        new_path = f"{base}_{counter}{ext}"
        if not os.path.exists(new_path):
            return new_path
        counter += 1


def _get_file_hash(content: bytes) -> str:
    """计算文件内容的MD5哈希，用于增量下载去重。"""
    return hashlib.md5(content).hexdigest()


async def save_image(
    client: httpx.AsyncClient,
    url: str,
    file_name: str,
    save_path: str,
    sub_folder: str = "images",
    skip_existing: bool = True,
) -> Optional[str]:
    """保存图片到用户数据目录，支持增量下载。

    Args:
        client: HTTP客户端
        url: 图片URL
        file_name: 文件名（不含扩展名）
        save_path: 用户数据根目录
        sub_folder: 子文件夹名称（默认 images）
        skip_existing: 是否跳过已存在的文件（增量下载）

    Returns:
        保存的文件路径，失败返回 None
    """
    if not url or not file_name or not save_path:
        log("保存图片参数不完整", "warning")
        return None

    safe_name = re.sub(r'[<>:"\/\\|?*]', '_', file_name)
    target_dir = os.path.join(save_path, sub_folder)

    try:
        os.makedirs(target_dir, exist_ok=True)
    except OSError:
        pass

    try:
        headers = {
            "referer": "https://user.qzone.qq.com/",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        }
        resp = await client.get(url, headers=headers, timeout=30.0, follow_redirects=True)
        if resp.status_code != 200 or not resp.content:
            log(f"图片下载失败，状态码: {resp.status_code}, 内容为空: {not resp.content}", "warning")
            return None

        ext = _guess_image_ext(url, resp.headers.get("content-type", ""))
        base_path = os.path.join(target_dir, f"{safe_name}{ext}")

        # 增量下载：检查文件是否已存在
        if skip_existing and os.path.exists(base_path):
            existing_size = os.path.getsize(base_path)
            if existing_size == len(resp.content):
                log(f"图片已存在，跳过下载：{base_path}", "info")
                return base_path

        final_path = _unique_path(base_path)
        with open(final_path, "wb") as f:
            f.write(resp.content)
        log(f"图片保存成功：{final_path}", "success")
        return final_path

    except Exception as e:
        log(f"图片保存失败：{e}", "error")
        return None


async def save_video(
    client: httpx.AsyncClient,
    url: str,
    file_name: str,
    save_path: str,
    sub_folder: str = "videos",
    skip_existing: bool = True,
) -> Optional[str]:
    """保存视频到用户数据目录，支持增量下载。

    Args:
        client: HTTP客户端
        url: 视频URL
        file_name: 文件名（不含扩展名）
        save_path: 用户数据根目录
        sub_folder: 子文件夹名称（默认 videos）
        skip_existing: 是否跳过已存在的文件（增量下载）

    Returns:
        保存的文件路径，失败返回 None
    """
    if not url or not file_name or not save_path:
        log("保存视频参数不完整", "warning")
        return None

    safe_name = re.sub(r'[<>:"/\\|?*]', '_', file_name)
    target_dir = os.path.join(save_path, sub_folder)

    try:
        os.makedirs(target_dir, exist_ok=True)
    except OSError:
        pass

    try:
        headers = {
            "referer": "https://user.qzone.qq.com/",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        }
        resp = await client.get(url, headers=headers, timeout=60.0, follow_redirects=True)
        if resp.status_code != 200 or not resp.content:
            log(f"视频下载失败，状态码: {resp.status_code}, 内容为空: {not resp.content}", "warning")
            return None

        ext = _guess_video_ext(url, resp.headers.get("content-type", ""))
        base_path = os.path.join(target_dir, f"{safe_name}{ext}")

        # 增量下载：检查文件是否已存在
        if skip_existing and os.path.exists(base_path):
            existing_size = os.path.getsize(base_path)
            if existing_size == len(resp.content):
                log(f"视频已存在，跳过下载：{base_path}", "info")
                return base_path

        final_path = _unique_path(base_path)
        with open(final_path, "wb") as f:
            f.write(resp.content)
        log(f"视频保存成功：{final_path}", "success")
        return final_path

    except Exception as e:
        log(f"视频保存失败：{e}", "error")
        return None


def _guess_image_ext(url: str, content_type: str) -> str:
    try:
        from urllib.parse import urlparse
        path_part = urlparse(url).path.lower()
    except Exception:
        path_part = url.lower()
    for ext in (".png", ".gif", ".webp", ".bmp", ".jpg", ".jpeg"):
        if path_part.endswith(ext):
            return ext if ext != ".jpeg" else ".jpg"
    if "png" in content_type:
        return ".png"
    if "gif" in content_type:
        return ".gif"
    if "webp" in content_type:
        return ".webp"
    return ".jpg"


def _guess_video_ext(url: str, content_type: str) -> str:
    try:
        from urllib.parse import urlparse
        path_part = urlparse(url).path.lower()
    except Exception:
        path_part = url.lower()
    for ext in (".mov", ".webm", ".avi", ".mkv", ".mp4"):
        if path_part.endswith(ext):
            return ext
    if "mov" in content_type:
        return ".mov"
    if "webm" in content_type:
        return ".webm"
    return ".mp4"


def create_user_dir(uin: str) -> Optional[str]:
    try:
        system = platform.system()
        if system == "Darwin":
            base_path = os.path.join(str(Path.home()), "Documents", "QzoneExport")
        elif system == "Windows":
            base_path = os.path.join(str(Path.home()), "Documents", "QzoneExport")
        else:
            base_path = os.path.join(str(Path.home()), "QzoneExport")

        os.makedirs(base_path, exist_ok=True)

        if not os.access(base_path, os.W_OK):
            log(f"无法写入路径: {base_path}", "error")
            return None

        user_path = os.path.join(base_path, uin)
        os.makedirs(user_path, exist_ok=True)

        log(f"用户目录创建成功: {user_path}", "success")
        return user_path
    except Exception as e:
        log(f"创建用户目录时发生错误: {e}", "error")
        return None


def open_path(path: str):
    """跨平台打开文件/目录路径"""
    try:
        if platform.system() == "Windows":
            os.startfile(path)
        elif platform.system() == "Darwin":
            subprocess.run(["open", path], check=False)
        else:
            subprocess.run(["xdg-open", path], check=False)
    except Exception as e:
        log(f"打开路径失败: {e}", "error")
