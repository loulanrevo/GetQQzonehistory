from __future__ import annotations

import asyncio

import flet as ft
import httpx

from app.models import Message, QzoneData
from app.ui.theme import theme
from app.utils.clipboard import copy_to_clipboard
from app.utils.image_cache import ImageCache


def build_image_viewer(page: ft.Page, messages: list[Message], on_save_image=None, http_client: httpx.AsyncClient | None = None) -> ft.Column:
    return PaginatedImageGrid(page, messages, on_save_image, http_client)


class PaginatedImageGrid(ft.Column):
    def __init__(
        self,
        page: ft.Page,
        messages: list[Message],
        on_save_image=None,
        http_client: httpx.AsyncClient | None = None,
        items_per_page: int = 48,
    ):
        super().__init__()
        self._page = page
        self.on_save_image = on_save_image
        self.http_client = http_client
        self.items_per_page = items_per_page
        self.current_page = 1

        seen_urls = set()
        total_image_count = 0
        self.image_items: list[tuple[Message, str]] = []
        for msg in messages:
            if not msg.images:
                continue
            url_key = tuple(msg.images)
            if url_key in seen_urls:
                continue
            seen_urls.add(url_key)
            for img_url in msg.images:
                if img_url and (img_url.startswith("http://") or img_url.startswith("https://")):
                    self.image_items.append((msg, img_url))
                    total_image_count += 1

        self.total_images = total_image_count
        self.total_pages = max((self.total_images - 1) // self.items_per_page + 1, 1)

        self.grid = ft.GridView(
            expand=1,
            runs_count=4,
            max_extent=240,
            child_aspect_ratio=1.0,
            spacing=8,
            run_spacing=8,
        )

        self.page_info = theme.text(value="", size=12, color=theme.COLORS["text_muted"])

        self.pagination = ft.Container(
            content=ft.Row(
                controls=[
                    ft.IconButton(
                        icon=ft.Icons.CHEVRON_LEFT_ROUNDED,
                        on_click=self._prev_page,
                        icon_size=18,
                        icon_color=theme.COLORS["text_primary"],
                        **theme.icon_button(),
                    ),
                    self.page_info,
                    ft.IconButton(
                        icon=ft.Icons.CHEVRON_RIGHT_ROUNDED,
                        on_click=self._next_page,
                        icon_size=18,
                        icon_color=theme.COLORS["text_primary"],
                        **theme.icon_button(),
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding(top=8, bottom=4, left=0, right=0),
        )

        header = ft.Container(
            content=ft.Row(
                controls=[
                    theme.page_title("照片墙"),
                    ft.Container(expand=True),
                    ft.Container(
                        content=theme.text(f"共 {self.total_images} 张", size=12, color=theme.COLORS["text_secondary"], weight=ft.FontWeight.W_400),
                        padding=ft.Padding(left=8, right=8, top=4, bottom=4),
                        border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                        bgcolor=theme.COLORS["background"],
                        border=ft.Border.all(1, theme.COLORS["border_strong"]),
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

        self.controls = [header, self.grid, self.pagination]
        self.expand = True

        if http_client:
            ImageCache.set_client(http_client)

    def did_mount(self):
        self._load_page()

    def _prev_page(self, _):
        if self.current_page > 1:
            self.current_page -= 1
            self._load_page()

    def _next_page(self, _):
        if self.current_page < self.total_pages:
            self.current_page += 1
            self._load_page()

    def _load_page(self):
        self.grid.controls.clear()

        start = (self.current_page - 1) * self.items_per_page
        end = start + self.items_per_page
        page_items = self.image_items[start:end]

        pending_loads: list[tuple[str, ft.Image, ft.Container]] = []

        for msg, img_url in page_items:
            def _show_img(e, url=img_url):
                full_img = ft.Image(src=url, height=520, fit=ft.BoxFit.FIT_HEIGHT)
                dlg = ft.AlertDialog(
                    modal=False,
                    title=theme.text("查看大图"),
                    content=full_img,
                )
                self._page.show_dialog(dlg)
                if self.http_client:
                    async def _load_full_image(image_url=url, widget=full_img):
                        try:
                            data_uri = await ImageCache.get_image_data_uri(image_url)
                            if data_uri != image_url and widget.page:
                                widget.src = data_uri
                                widget.update()
                        except Exception:
                            pass
                    self._page.run_task(_load_full_image)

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
                                self.on_save_image(url, str(t) if t else "unknown") if self.on_save_image else None
                            ),
                        ),
                        ft.PopupMenuItem(content=theme.text("查看大图", size=13), on_click=_show_img),
                    ],
                    tooltip="图片操作",
                ),
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            )
            self.grid.controls.append(img_card)

            if self.http_client:
                pending_loads.append((img_url, img_widget, status_badge))

        if not self.grid.controls:
            self.grid.controls.append(
                ft.Container(
                    content=theme.empty_state(
                        ft.Icon(ft.Icons.PHOTO_LIBRARY_OUTLINED),
                        "暂无图片",
                    ),
                    alignment=ft.Alignment.CENTER,
                    padding=40,
                )
            )

        self.page_info.value = f"{self.current_page} / {self.total_pages}"
        self.update()

        if self.http_client and pending_loads:
            self._page.run_task(self._load_images, pending_loads)

    async def _load_images(self, pending_loads: list[tuple[str, ft.Image, ft.Container]]):
        async def _load_one(url: str, widget: ft.Image, badge: ft.Container):
            try:
                data_uri = await ImageCache.get_image_data_uri(url)
                if data_uri != url and widget.page:
                    widget.src = data_uri
                    widget.update()
                elif data_uri == url and badge.page:
                    badge.content.value = "下载失败"
                    badge.bgcolor = theme.COLORS["error"]
                    badge.visible = True
                    badge.update()
            except Exception:
                pass

        await asyncio.gather(*[_load_one(url, w, b) for url, w, b in pending_loads])
