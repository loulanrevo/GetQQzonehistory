from __future__ import annotations

import flet as ft

from app.models import Message, QzoneData
from app.ui.theme import theme
from app.utils.clipboard import copy_to_clipboard


def build_image_viewer(page: ft.Page, messages: list[Message], on_save_image=None) -> ft.Column:
    all_with_images: list[Message] = []
    seen_urls = set()
    for msg in messages:
        if msg.images:
            url_key = tuple(msg.images)
            if url_key not in seen_urls:
                seen_urls.add(url_key)
                all_with_images.append(msg)

    header = ft.Container(
        content=ft.Row(
            controls=[
                theme.page_title("照片墙"),
                ft.Container(expand=True),
                ft.Container(
                    content=ft.Text(f"共 {len(all_with_images)} 张", size=12, color=theme.COLORS["text_secondary"], weight=ft.FontWeight.W_500),
                    padding=ft.Padding(left=10, right=10, top=6, bottom=6),
                    border_radius=ft.border_radius.all(theme.RADIUS["sm"]),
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
        spacing=10,
        run_spacing=10,
    )

    for msg in all_with_images:
        for img_url in msg.images:
            if "http" not in img_url:
                continue

            def _show_img(e, url=img_url):
                dlg = ft.AlertDialog(
                    modal=False,
                    title=ft.Text("查看大图"),
                    content=ft.Image(src=url, height=520, fit=ft.BoxFit.FIT_HEIGHT),
                )
                page.show_dialog(dlg)

            img_card = ft.Container(
                content=ft.PopupMenuButton(
                    content=ft.Stack(
                        controls=[
                            ft.Container(
                                content=ft.Image(src=img_url, fit=ft.BoxFit.COVER, width=220, height=220, border_radius=ft.border_radius.all(theme.RADIUS["sm"])),
                                border_radius=ft.border_radius.all(theme.RADIUS["lg"]),
                                border=ft.Border.all(1, theme.COLORS["border_strong"]),
                                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                            ),
                            ft.Container(
                                bgcolor=ft.Colors.with_opacity(0.35, "#000000"),
                                border_radius=0,
                                alignment=ft.Alignment.BOTTOM_CENTER,
                                padding=ft.Padding(left=8, right=8, top=6, bottom=6),
                                content=ft.Row(
                                    controls=[
                                        ft.Icon(ft.Icons.ZOOM_IN_ROUNDED, size=14, color="#FFFFFF"),
                                        ft.Icon(ft.Icons.DOWNLOAD_ROUNDED, size=14, color="#FFFFFF"),
                                        ft.Icon(ft.Icons.CONTENT_COPY_ROUNDED, size=14, color="#FFFFFF"),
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
                        ft.PopupMenuItem(content=ft.Text("复制链接", size=13), on_click=lambda e, url=img_url: copy_to_clipboard(url)),
                        ft.PopupMenuItem(
                            content=ft.Text("保存图片", size=13),
                            on_click=lambda e, url=img_url, t=msg.time: (
                                on_save_image(url, str(t) if t else "unknown") if on_save_image else None
                            ),
                        ),
                        ft.PopupMenuItem(content=ft.Text("查看大图", size=13), on_click=_show_img),
                    ],
                    tooltip="图片操作",
                ),
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            )
            grid.controls.append(img_card)

    if not grid.controls:
        grid.controls.append(
            ft.Container(
                content=theme.empty_state(
                    ft.Icons.PHOTO_LIBRARY_OUTLINED,
                    "暂无图片",
                ),
                alignment=ft.Alignment.CENTER,
                padding=40,
            )
        )

    return ft.Column(controls=[header, grid], expand=True)
