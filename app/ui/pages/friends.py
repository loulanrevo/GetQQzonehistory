from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from app.models import QzoneData
from app.ui.components.paginated_list import PaginatedList


def create_friends_page(
    qzone_data: QzoneData,
    on_save_image: Optional[Callable] = None,
) -> PaginatedList:
    return PaginatedList(
        data=qzone_data.friends,
        qzone_data=qzone_data,
        items_per_page=8,
        title="好友列表",
        on_save_image=on_save_image,
    )
