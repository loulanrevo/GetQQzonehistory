from __future__ import annotations

import traceback
from typing import Callable, Optional

import flet as ft
import httpx

from app.models import Message, QzoneData
from app.ui.components.image_viewer import build_image_viewer
from app.ui.theme import theme
from app.utils.logger import log


def create_pictures_page(
    page: ft.Page,
    qzone_data: QzoneData,
    on_save_image: Optional[Callable] = None,
    http_client: Optional[httpx.AsyncClient] = None,
) -> ft.Column:
    try:
        all_with_images: list[Message] = []
        seen_urls = set()
        for msg in qzone_data.messages:
            if msg.images:
                url_key = tuple(msg.images)
                if url_key not in seen_urls:
                    seen_urls.add(url_key)
                    all_with_images.append(msg)

        return build_image_viewer(page, all_with_images, on_save_image, http_client)
    except Exception as ex:
        log(f"构建照片墙页面失败: {ex}", "error")
        log(f"错误详情:\n{traceback.format_exc()}", "error")
        return theme.error_state("照片墙页面加载出错", str(ex))
