from __future__ import annotations

import traceback
from typing import Callable, Optional

import flet as ft
import httpx

from app.models import QzoneData
from app.ui.components.paginated_list import PaginatedList
from app.ui.theme import theme
from app.utils.logger import log


def create_messages_page(
    qzone_data: QzoneData,
    messages: list,
    title: str,
    items_per_page: int = 5,
    on_save_image: Optional[Callable] = None,
    on_save_video: Optional[Callable] = None,
    http_client: Optional[httpx.AsyncClient] = None,
) -> PaginatedList:
    try:
        return PaginatedList(
            data=messages,
            qzone_data=qzone_data,
            items_per_page=items_per_page,
            title=title,
            on_save_image=on_save_image,
            on_save_video=on_save_video,
            http_client=http_client,
        )
    except Exception as ex:
        log(f"构建「{title}」页面失败: {ex}", "error")
        log(f"错误详情:\n{traceback.format_exc()}", "error")
        return theme.error_state("页面加载出错", str(ex))
