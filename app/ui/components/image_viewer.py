from __future__ import annotations

import subprocess
import sys

import flet as ft

from app.models import Message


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


def build_image_viewer(page: ft.Page, messages: list[Message], on_save_image=None) -> ft.GridView:
    grid = ft.GridView(
        expand=1,
        runs_count=5,
        max_extent=300,
        child_aspect_ratio=1.0,
        spacing=5,
        run_spacing=5,
    )

    for msg in messages:
        for img_url in msg.images:
            if "http" not in img_url:
                continue

            def _show_img(e, url=img_url):
                dlg = ft.AlertDialog(
                    modal=False,
                    title=ft.Text("查看大图"),
                    content=ft.Image(src=url, height=500, fit=ft.BoxFit.FIT_HEIGHT),
                )
                page.show_dialog(dlg)

            menu = ft.PopupMenuButton(
                content=ft.Image(src=img_url, fit=ft.BoxFit.FIT_WIDTH, height=300, width=300, border_radius=10),
                items=[
                    ft.PopupMenuItem(content=ft.Text("复制链接"), on_click=lambda e, url=img_url: _copy_to_clipboard(url)),
                    ft.PopupMenuItem(
                        content=ft.Text("保存图片"),
                        on_click=lambda e, url=img_url, t=msg.time: (
                            on_save_image(url, str(t)) if on_save_image else None
                        ),
                    ),
                    ft.PopupMenuItem(content=ft.Text("查看大图"), on_click=_show_img),
                ],
                tooltip="图片操作",
            )
            grid.controls.append(menu)

    if not grid.controls:
        grid.controls.append(ft.Text("暂无图片"))
    return grid
