from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from app.models import QzoneData
from app.ui.components.paginated_list import PaginatedList


def create_messages_page(
    qzone_data: QzoneData,
    messages: list,
    title: str,
    items_per_page: int = 5,
    on_save_image: Optional[Callable] = None,
) -> PaginatedList:
    return PaginatedList(
        data=messages,
        qzone_data=qzone_data,
        items_per_page=items_per_page,
        title=title,
        on_save_image=on_save_image,
    )
