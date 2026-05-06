from __future__ import annotations

import subprocess
import sys

import flet as ft

from app.models import Message
from app.ui.theme import theme


def _copy_to_clipboard(text: str):
    try:
        if sys.platform == "win32":
            subprocess.run(["clip"], input=text.encode("utf-16"), check=True)
        elif sys.platform == "darwin":
            subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)
        else:
            subprocess.run(["xclip", "-selection", "clipboard"], input=text.encode("utf-8"), check=True)
    except Exception:
        pass


def build_image_viewer(page: ft.Page, messages: list[Message], on_save_image=None) -> ft.Column:
    all_with_images: list[Message] = []
    seen_urls = set()
    for msg in messages:
        if msg.images:
            url_key = tuple(msg.images)
            if url_key not in seen_urls:
                seen_urls.add(url_key)
                all_with_images.append(msg)

    if not all_with_images:
        for msg in messages:
            if msg.images:
                url_key = tuple(msg.images)
                if url_key not in seen_urls:
                    seen_urls.add(url_key)
                    all_with_images.append(msg)

    header = ft.Container(
        content=ft.Row(
            controls=[
                ft.Text("照片墙", size=22, weight=ft.FontWeight.W_700, color=theme.COLORS["text_primary"]),
                ft.Container(expand=True),
                ft.Text(f"共 {len(all_with_images)} 张图片", size=14, color=theme.COLORS["text_secondary"]),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    grid = ft.GridView(
        expand=1,
        runs_count=4,
        max_extent=280,
        child_aspect_ratio=1.0,
        spacing=16,
        run_spacing=16,
    )

    for msg in all_with_images:
        for img_url in msg.images:
            if "http" not in img_url:
                continue

            def _show_img(_e, url=img_url):
                dlg = ft.AlertDialog(
                    modal=False,
                    title=ft.Text("查看大图"),
                    content=ft.Image(src=url, height=500, fit=ft.BoxFit.FIT_HEIGHT),
                )
                page.show_dialog(dlg)

            img_card = ft.Container(
                content=ft.PopupMenuButton(
                    content=ft.Stack(
                        controls=[
                            ft.Image(src=img_url, fit=ft.BoxFit.COVER, width=260, height=260, border_radius=theme.BORDER_RADIUS["large"]),
                            ft.Container(
                                bgcolor=ft.Colors.with_opacity(0.6, "#000000"),
                                border_radius=theme.BORDER_RADIUS["large"],
                                alignment=ft.Alignment.BOTTOM_CENTER,
                                padding=12,
                                content=ft.Row(
                                    controls=[
                                        ft.Icon(ft.Icons.ZOOM_IN, size=18, color="#FFFFFF"),
                                        ft.Icon(ft.Icons.DOWNLOAD, size=18, color="#FFFFFF"),
                                        ft.Icon(ft.Icons.CONTENT_COPY, size=18, color="#FFFFFF"),
                                    ],
                                    spacing=16,
                                    alignment=ft.MainAxisAlignment.CENTER,
                                ),
                            ),
                        ],
                        width=260,
                        height=260,
                    ),
                    items=[
                        ft.PopupMenuItem(content=ft.Text("复制链接", size=14), on_click=lambda _e, url=img_url: _copy_to_clipboard(url)),
                        ft.PopupMenuItem(
                            content=ft.Text("保存图片", size=14),
                            on_click=lambda _e, url=img_url, t=msg.time: (
                                on_save_image(url, str(t)) if on_save_image else None
                            ),
                        ),
                        ft.PopupMenuItem(content=ft.Text("查看大图", size=14), on_click=_show_img),
                    ],
                    tooltip="图片操作",
                ),
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            )
            grid.controls.append(img_card)

    if not grid.controls:
        grid.controls.append(
            ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Icon(ft.Icons.PHOTO_LIBRARY_OUTLINED, size=64, color=theme.COLORS["text_tertiary"]),
                        ft.Text("暂无图片", size=18, color=theme.COLORS["text_tertiary"]),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=16,
                ),
                alignment=ft.Alignment.CENTER,
                padding=48,
            )
        )

    return ft.Column(controls=[header, grid], expand=True)
