from __future__ import annotations

import subprocess
import sys
from typing import Callable, Optional

import flet as ft

from app.models import Message, QzoneData, User
from app.services.exporter import ExportService
from app.utils.logger import log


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


class PaginatedList(ft.Column):
    def __init__(
        self,
        data: list,
        qzone_data: QzoneData,
        items_per_page: int = 5,
        title: str = "列表",
        on_save_image: Optional[Callable] = None,
    ):
        super().__init__()
        self.data = data
        self.qzone_data = qzone_data
        self.items_per_page = items_per_page
        self.title = title
        self.current_page = 1
        self.total_pages = max((len(data) - 1) // items_per_page + 1, 1)
        self.on_save_image = on_save_image

        self.content_area = ft.Column(spacing=10, expand=True, scroll=ft.ScrollMode.AUTO)
        self.page_info = ft.Text()
        self.page_input = ft.TextField(label="跳转页数", width=120)

        self.prev_button = ft.Button("<", on_click=self._prev_page)
        self.next_button = ft.Button(">", on_click=self._next_page)
        self.jump_button = ft.Button("跳转", on_click=self._jump_to_page)

        export_items = [
            ft.PopupMenuItem(content=ft.Text("导出JSON"), on_click=self._export_json),
            ft.PopupMenuItem(content=ft.Text("导出Excel"), on_click=self._export_excel),
            ft.PopupMenuItem(content=ft.Text("导出Markdown"), on_click=self._export_markdown),
        ]
        if self.data and isinstance(self.data[0], Message):
            export_items.append(ft.PopupMenuItem(content=ft.Text("导出HTML"), on_click=self._export_html))
            export_items.append(ft.PopupMenuItem(content=ft.Text("导出Hexo"), on_click=self._export_hexo))

        export_control = ft.PopupMenuButton(
            icon=ft.Icons.SEND_AND_ARCHIVE,
            items=export_items,
            tooltip="导出",
        )

        self.controls = [
            ft.Row(
                controls=[
                    ft.Text(self.title, size=20, weight="bold"),
                    ft.Row(controls=[ft.Text("导出"), export_control]),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Container(
                content=self.content_area,
                expand=True,
                padding=ft.Padding.all(10),
                alignment=ft.Alignment.CENTER,
            ),
            ft.Container(
                content=ft.Row(
                    [self.prev_button, self.page_info, self.next_button, self.page_input, self.jump_button],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=10,
                ),
                alignment=ft.Alignment.CENTER,
            ),
        ]
        self.expand = True

    def did_mount(self):
        self._update_page()

    def _jump_to_page(self, e):
        try:
            target = int(self.page_input.value)
            if 1 <= target <= self.total_pages:
                self.current_page = target
                self._update_page()
            else:
                log("请输入有效的页码", "error")
        except ValueError:
            log("请输入有效的页码", "error")

    def _prev_page(self, e):
        if self.current_page > 1:
            self.current_page -= 1
            self._update_page()

    def _next_page(self, e):
        if self.current_page < self.total_pages:
            self.current_page += 1
            self._update_page()

    def _update_page(self):
        self._load_page_data()
        self.page_info.value = f"第 {self.current_page} / {self.total_pages} 页"
        self.prev_button.disabled = self.current_page == 1
        self.next_button.disabled = self.current_page == self.total_pages
        self.update()

    def _load_page_data(self):
        start = (self.current_page - 1) * self.items_per_page
        end = start + self.items_per_page
        page_data = self.data[start:end]

        self.content_area.controls.clear()
        if not page_data:
            self.content_area.controls.append(ft.Text("没有更多数据"))
            return

        for item in page_data:
            if isinstance(item, User):
                self.content_area.controls.append(self._build_user_card(item))
            elif isinstance(item, Message):
                self.content_area.controls.append(self._build_message_card(item))

    def _build_user_card(self, user: User) -> ft.Card:
        return ft.Card(
            content=ft.Row(
                controls=[
                    ft.Image(src=user.avatar_url, fit=ft.BoxFit.COVER, border_radius=100),
                    ft.Column(
                        controls=[
                            ft.Text(user.username, size=18, weight="bold"),
                            ft.Text(f"QQ: {user.uin}", size=14),
                            ft.Text(user.link, size=12, color=ft.Colors.BLUE_500),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=4,
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=10,
                expand=True,
            ),
            expand=True,
        )

    def _build_message_card(self, msg: Message) -> ft.Card:
        controls = []

        if msg.user:
            controls.append(ft.Image(src=msg.user.avatar_url, fit=ft.BoxFit.COVER, border_radius=100))

        col_controls = [
            ft.Text(msg.user.username if msg.user else "未知", size=18, weight="bold"),
            ft.Text(f"{msg.time}", size=14),
            ft.Text(msg.content or "", size=16, width=600, max_lines=10),
        ]

        if msg.images:
            first_img = msg.images[0]
            if first_img and "http" in first_img:

                def _show_img(e, url=first_img):
                    dlg = ft.AlertDialog(
                        modal=False,
                        title=ft.Text("查看大图"),
                        content=ft.Image(src=url, height=500, fit=ft.BoxFit.FIT_HEIGHT),
                    )
                    self.page.show_dialog(dlg)

                img_menu = ft.PopupMenuButton(
                    content=ft.Image(src=first_img, fit=ft.BoxFit.FIT_WIDTH, height=300, width=300, border_radius=10),
                    items=[
                        ft.PopupMenuItem(content=ft.Text("复制链接"), on_click=lambda e, url=first_img: _copy_to_clipboard(url)),
                        ft.PopupMenuItem(
                            content=ft.Text("保存图片"),
                            on_click=lambda e, url=first_img, t=msg.time: (
                                self.on_save_image(url, str(t)) if self.on_save_image else None
                            ),
                        ),
                        ft.PopupMenuItem(content=ft.Text("查看大图"), on_click=_show_img),
                    ],
                    tooltip="图片操作",
                )
                col_controls.append(img_menu)

        for c in msg.comments:
            if c.content:
                col_controls.append(ft.Text(c.content, size=12, color=ft.Colors.BLUE_700, width=600))

        controls.append(ft.Column(controls=col_controls, alignment=ft.MainAxisAlignment.CENTER, spacing=4))

        return ft.Card(
            content=ft.Row(controls=controls, alignment=ft.MainAxisAlignment.CENTER, spacing=10),
            expand=True,
        )

    def _export_json(self, e):
        ExportService.export_json(self.qzone_data, self.data, self.title)

    def _export_excel(self, e):
        ExportService.export_excel(self.qzone_data, self.data, self.title)

    def _export_markdown(self, e):
        ExportService.export_markdown(self.qzone_data, self.data, self.title)

    def _export_html(self, e):
        ExportService.export_html(self.qzone_data, self.data, self.title)

    def _export_hexo(self, e):
        ExportService.export_hexo_markdown(self.qzone_data, self.data)
