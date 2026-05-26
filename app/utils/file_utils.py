from __future__ import annotations

import os
import platform
import re
from pathlib import Path
from typing import Optional

import httpx

from app.utils.logger import log


async def save_image(client: httpx.AsyncClient, url: str, file_name: str, save_path: str):
    if not url or not file_name or not save_path:
        log("保存图片参数不完整", "warning")
        return
    safe_name = re.sub(r'[<>:"/\\|?*]', '_', file_name)
    try:
        os.makedirs(save_path, exist_ok=True)
    except OSError:
        pass
    try:
        resp = await client.get(url, timeout=30.0)
        if resp.status_code == 200 and resp.content:
            ext = _guess_image_ext(url, resp.headers.get("content-type", ""))
            path = os.path.join(save_path, f"{safe_name}{ext}")
            with open(path, "wb") as f:
                f.write(resp.content)
            log(f"图片保存成功：{path}", "success")
        else:
            log(f"图片下载失败，状态码: {resp.status_code}, 内容为空: {not resp.content}", "warning")
    except Exception as e:
        log(f"图片保存失败：{e}", "error")


async def save_video(client: httpx.AsyncClient, url: str, file_name: str, save_path: str):
    if not url or not file_name or not save_path:
        log("保存视频参数不完整", "warning")
        return
    safe_name = re.sub(r'[<>:"/\\|?*]', '_', file_name)
    try:
        os.makedirs(save_path, exist_ok=True)
    except OSError:
        pass
    try:
        resp = await client.get(url, timeout=60.0, follow_redirects=True)
        if resp.status_code == 200 and resp.content:
            ext = _guess_video_ext(url, resp.headers.get("content-type", ""))
            path = os.path.join(save_path, f"{safe_name}{ext}")
            with open(path, "wb") as f:
                f.write(resp.content)
            log(f"视频保存成功：{path}", "success")
        else:
            log(f"视频下载失败，状态码: {resp.status_code}, 内容为空: {not resp.content}", "warning")
    except Exception as e:
        log(f"视频保存失败：{e}", "error")


def _guess_image_ext(url: str, content_type: str) -> str:
    url_lower = url.lower()
    for ext in (".png", ".gif", ".webp", ".bmp", ".jpg", ".jpeg"):
        if ext in url_lower:
            return ext if ext != ".jpeg" else ".jpg"
    if "png" in content_type:
        return ".png"
    if "gif" in content_type:
        return ".gif"
    if "webp" in content_type:
        return ".webp"
    return ".jpg"


def _guess_video_ext(url: str, content_type: str) -> str:
    url_lower = url.lower()
    for ext in (".mov", ".webm", ".avi", ".mkv", ".mp4"):
        if ext in url_lower:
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
