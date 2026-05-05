from __future__ import annotations

import os
import platform
import re
from pathlib import Path
from typing import Optional

import httpx

from app.utils.logger import log


async def save_image(client: httpx.AsyncClient, url: str, file_name: str, save_path: str):
    safe_name = re.sub(r'[<>:"/\\|?*]', '_', file_name)
    try:
        resp = await client.get(url, timeout=30.0)
        if resp.status_code == 200:
            path = os.path.join(save_path, f"{safe_name}.jpg")
            with open(path, "wb") as f:
                f.write(resp.content)
            log(f"图片保存成功：{path}", "success")
    except Exception as e:
        log(f"图片保存失败：{e}", "error")


def create_user_dir(uin: str) -> Optional[str]:
    try:
        system = platform.system()
        if system == "Darwin":
            base_path = os.path.join(str(Path.home()), "Documents", "QzoneExport")
        else:
            base_path = os.getcwd()

        os.makedirs(base_path, exist_ok=True)
        user_path = os.path.join(base_path, uin)
        os.makedirs(user_path, exist_ok=True)

        if not os.access(base_path, os.W_OK):
            log(f"无法写入路径: {base_path}", "error")
            return None

        log(f"用户目录创建成功: {user_path}", "success")
        return user_path
    except Exception as e:
        log(f"创建用户目录时发生错误: {e}", "error")
        return None
