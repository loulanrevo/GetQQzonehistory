from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from app.models import Message, QzoneData
from app.ui.components.image_viewer import build_image_viewer


def create_pictures_page(
    page: ft.Page,
    qzone_data: QzoneData,
    on_save_image: Optional[Callable] = None,
) -> ft.Column:
    all_with_images: list[Message] = []
    seen_urls = set()
    for msg in qzone_data.messages:
        if msg.images:
            url_key = tuple(msg.images)
            if url_key not in seen_urls:
                seen_urls.add(url_key)
                all_with_images.append(msg)

    if not all_with_images:
        for msg in qzone_data.user_says + qzone_data.leaves + qzone_data.forward + qzone_data.other:
            if msg.images:
                url_key = tuple(msg.images)
                if url_key not in seen_urls:
                    seen_urls.add(url_key)
                    all_with_images.append(msg)

    return build_image_viewer(page, all_with_images, on_save_image)
