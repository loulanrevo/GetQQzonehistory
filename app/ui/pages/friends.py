from __future__ import annotations

import traceback
from typing import Callable, Optional

import flet as ft

from app.models import QzoneData
from app.ui.components.paginated_list import PaginatedList
from app.ui.theme import theme
from app.utils.logger import log


def create_friends_page(
    friends: list,
    qzone_data: QzoneData = None,
    on_save_image: Optional[Callable] = None,
) -> PaginatedList:
    try:
        return PaginatedList(
            data=friends,
            qzone_data=qzone_data or QzoneData(),
            items_per_page=8,
            title="好友列表",
            on_save_image=on_save_image,
        )
    except Exception as ex:
        log(f"构建好友列表页面失败: {ex}", "error")
        log(f"错误详情:\n{traceback.format_exc()}", "error")
        return theme.error_state("好友列表加载出错", str(ex))
