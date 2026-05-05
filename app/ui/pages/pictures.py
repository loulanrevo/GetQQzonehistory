from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from app.models import QzoneData
from app.ui.components.image_viewer import build_image_viewer


def create_pictures_page(
    page: ft.Page,
    qzone_data: QzoneData,
    on_save_image: Optional[Callable] = None,
) -> ft.GridView:
    return build_image_viewer(page, qzone_data.messages, on_save_image)
