from __future__ import annotations

import flet as ft
import httpx

from app.models import Message, QzoneData
from app.ui.theme import theme
from app.utils.clipboard import copy_to_clipboard
from app.utils.image_cache import ImageCache


def build_image_viewer(page: ft.Page, messages: list[Message], on_save_image=None, http_client: httpx.AsyncClient | None = None) -> ft.Column:
    all_with_images: list[Message] = []
    seen_urls = set()
    total_image_count = 0
    for msg in messages:
        if msg.images:
            url_key = tuple(msg.images)
            if url_key not in seen_urls:
                seen_urls.add(url_key)
                all_with_images.append(msg)
                total_image_count += len(msg.images)

    header = ft.Container(
        content=ft.Row(
            controls=[
                theme.page_title("照片墙"),
                ft.Container(expand=True),
                ft.Container(
                    content=theme.text(f"共 {total_image_count} 张", size=12, color=theme.COLORS["text_secondary"], weight=ft.FontWeight.W_400),
                    padding=ft.Padding(left=8, right=8, top=4, bottom=4),
                    border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                    bgcolor=theme.COLORS["background"],
                    border=ft.Border.all(1, theme.COLORS["border_strong"]),
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    grid = ft.GridView(
        expand=1,
        runs_count=4,
        max_extent=240,
        child_aspect_ratio=1.0,
        spacing=8,
        run_spacing=8,
    )

    if http_client:
        ImageCache.set_client(http_client)

    for msg in all_with_images:
        for img_url in msg.images:
            if not img_url or not (img_url.startswith("http://") or img_url.startswith("https://")):
                continue

            def _show_img(e, url=img_url):
                dlg = ft.AlertDialog(
                    modal=False,
                    title=theme.text("查看大图"),
                    content=ft.Image(src=url, height=520, fit=ft.BoxFit.FIT_HEIGHT),
                )
                page.show_dialog(dlg)

            status_badge = ft.Container(
                content=theme.text("", size=10, color="#FFFFFF", weight=ft.FontWeight.W_400),
                bgcolor=ft.Colors.TRANSPARENT,
                border_radius=ft.BorderRadius.all(theme.RADIUS["xs"]),
                padding=ft.Padding(left=4, right=4, top=2, bottom=2),
                visible=False,
                alignment=ft.Alignment.TOP_RIGHT,
            )

            img_widget = ft.Image(
                src=img_url,
                fit=ft.BoxFit.COVER,
                width=220,
                height=220,
                border_radius=ft.BorderRadius.all(theme.RADIUS["xs"]),
                error_content=ft.Stack(
                    controls=[
                        ft.Container(
                            content=ft.Icon(ft.Icons.BROKEN_IMAGE_ROUNDED, size=48, color=theme.COLORS["text_muted"]),
                            width=220,
                            height=220,
                            alignment=ft.Alignment.CENTER,
                            bgcolor=theme.COLORS["surface"],
                            border_radius=ft.BorderRadius.all(theme.RADIUS["xs"]),
                        ),
                        ft.Container(
                            content=theme.text("显示失败", size=10, color="#FFFFFF", weight=ft.FontWeight.W_400),
                            bgcolor=theme.COLORS["warning"],
                            border_radius=ft.BorderRadius.all(theme.RADIUS["xs"]),
                            padding=ft.Padding(left=5, right=5, top=3, bottom=3),
                            alignment=ft.Alignment.TOP_RIGHT,
                            margin=ft.Margin(top=6, right=6, left=0, bottom=0),
                        ),
                    ],
                    width=220,
                    height=220,
                ),
            )

            img_card = ft.Container(
                content=ft.PopupMenuButton(
                    content=ft.Stack(
                        controls=[
                            ft.Container(
                                content=img_widget,
                                border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                                border=ft.Border.all(1, theme.COLORS["border_strong"]),
                                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                            ),
                            ft.Container(
                                content=status_badge,
                                alignment=ft.Alignment.TOP_RIGHT,
                                padding=ft.Padding(top=6, right=6, left=0, bottom=0),
                            ),
                            ft.Container(
                                bgcolor=ft.Colors.with_opacity(0.3, "#000000"),
                                border_radius=0,
                                alignment=ft.Alignment.BOTTOM_CENTER,
                                padding=ft.Padding(left=8, right=8, top=6, bottom=6),
                                content=ft.Row(
                                    controls=[
                                        ft.Icon(ft.Icons.ZOOM_IN_ROUNDED, size=12, color="#FFFFFF"),
                                        ft.Icon(ft.Icons.DOWNLOAD_ROUNDED, size=12, color="#FFFFFF"),
                                        ft.Icon(ft.Icons.CONTENT_COPY_ROUNDED, size=12, color="#FFFFFF"),
                                    ],
                                    spacing=10,
                                    alignment=ft.MainAxisAlignment.CENTER,
                                ),
                                bottom=8,
                                left=26,
                                right=26,
                            ),
                        ],
                        width=220,
                        height=220,
                    ),
                    items=[
                        ft.PopupMenuItem(content=theme.text("复制链接", size=13), on_click=lambda e, url=img_url: copy_to_clipboard(url)),
                        ft.PopupMenuItem(
                            content=theme.text("保存图片", size=13),
                            on_click=lambda e, url=img_url, t=msg.time: (
                                on_save_image(url, str(t) if t else "unknown") if on_save_image else None
                            ),
                        ),
                        ft.PopupMenuItem(content=theme.text("查看大图", size=13), on_click=_show_img),
                    ],
                    tooltip="图片操作",
                ),
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            )
            grid.controls.append(img_card)

            if http_client:
                async def _load_cached_image(url=img_url, widget=img_widget, badge=status_badge):
                    try:
                        result = await ImageCache.get_image_path(url)
                        if result.is_cached and widget.page:
                            widget.src = result.path
                            widget.update()
                        elif not result.download_success and badge.page:
                            badge.content.value = "下载失败"
                            badge.bgcolor = theme.COLORS["error"]
                            badge.visible = True
                            badge.update()
                    except Exception:
                        pass
                page.run_task(_load_cached_image, img_url, img_widget, status_badge)

    if not grid.controls:
        grid.controls.append(
            ft.Container(
                content=theme.empty_state(
                    ft.Icon(ft.Icons.PHOTO_LIBRARY_OUTLINED),
                    "暂无图片",
                ),
                alignment=ft.Alignment.CENTER,
                padding=40,
            )
        )

    return ft.Column(controls=[header, grid], expand=True)
