from __future__ import annotations

import subprocess
import sys
from typing import Callable, Optional

import flet as ft

from app.models import Message, QzoneData, User
from app.services.exporter import ExportService
from app.ui.theme import theme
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

        self.content_area = ft.Column(spacing=12, expand=True, scroll=ft.ScrollMode.AUTO)
        self.page_info = ft.Text(size=13, color=theme.COLORS["text_secondary"])
        self.page_input = ft.TextField(
            label="跳转",
            width=80,
            height=36,
            text_size=13,
            text_align=ft.TextAlign.CENTER,
            border_radius=theme.BORDER_RADIUS["small"],
        )

        export_items = [
            ft.PopupMenuItem(content=ft.Text("导出 JSON", size=14), on_click=self._export_json),
            ft.PopupMenuItem(content=ft.Text("导出 Excel", size=14), on_click=self._export_excel),
            ft.PopupMenuItem(content=ft.Text("导出 Markdown", size=14), on_click=self._export_markdown),
        ]
        if self.data and isinstance(self.data[0], Message):
            export_items.append(ft.PopupMenuItem(content=ft.Text("导出 HTML", size=14), on_click=self._export_html))
            export_items.append(ft.PopupMenuItem(content=ft.Text("导出 Hexo", size=14), on_click=self._export_hexo))

        export_control = ft.PopupMenuButton(
            icon=ft.Icons.FILE_UPLOAD_OUTLINED,
            items=export_items,
            tooltip="导出数据",
            icon_size=20,
        )

        header = ft.Container(
            content=ft.Row(
                controls=[
                    ft.Text(self.title, size=22, weight=ft.FontWeight.W_700, color=theme.COLORS["text_primary"]),
                    ft.Container(expand=True),
                    export_control,
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

        pagination = ft.Container(
            content=ft.Row(
                [
                    ft.IconButton(
                        icon=ft.Icons.CHEVRON_LEFT,
                        on_click=self._prev_page,
                        icon_size=20,
                        style=ft.ButtonStyle(
                            shape=ft.RoundedRectangleBorder(radius=theme.BORDER_RADIUS["small"]),
                            padding=8,
                        ),
                    ),
                    self.page_info,
                    ft.IconButton(
                        icon=ft.Icons.CHEVRON_RIGHT,
                        on_click=self._next_page,
                        icon_size=20,
                        style=ft.ButtonStyle(
                            shape=ft.RoundedRectangleBorder(radius=theme.BORDER_RADIUS["small"]),
                            padding=8,
                        ),
                    ),
                    ft.Container(width=16),
                    self.page_input,
                    ft.ElevatedButton(
                        content=ft.Text("跳转", size=13),
                        on_click=self._jump_to_page,
                        style=ft.ButtonStyle(
                            bgcolor={},
                            shape=ft.RoundedRectangleBorder(radius=theme.BORDER_RADIUS["small"]),
                            side=ft.BorderSide(1, theme.COLORS["primary"]),
                            padding=ft.Padding(left=12, right=12, top=6, bottom=6),
                        ),
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding(top=16, bottom=8, left=0, right=0),
        )

        self.controls = [
            header,
            ft.Container(content=self.content_area, expand=True),
            pagination,
        ]
        self.expand = True

    def did_mount(self):
        self._update_page()

    def _jump_to_page(self, _e):
        try:
            target = int(self.page_input.value)
            if 1 <= target <= self.total_pages:
                self.current_page = target
                self._update_page()
            else:
                log("请输入有效的页码", "error")
        except ValueError:
            log("请输入有效的页码", "error")

    def _prev_page(self, _e):
        if self.current_page > 1:
            self.current_page -= 1
            self._update_page()

    def _next_page(self, e):
        if self.current_page < self.total_pages:
            self.current_page += 1
            self._update_page()

    def _update_page(self):
        self._load_page_data()
        self.page_info.value = f"{self.current_page} / {self.total_pages}"
        self.update()

    def _load_page_data(self):
        start = (self.current_page - 1) * self.items_per_page
        end = start + self.items_per_page
        page_data = self.data[start:end]

        self.content_area.controls.clear()
        if not page_data:
            self.content_area.controls.append(
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Icon(ft.Icons.INBOX_OUTLINED, size=48, color=theme.COLORS["text_tertiary"]),
                            ft.Text("暂无数据", size=16, color=theme.COLORS["text_tertiary"]),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
                    ),
                    alignment=ft.Alignment.CENTER,
                    padding=48,
                )
            )
            return

        for item in page_data:
            if isinstance(item, User):
                self.content_area.controls.append(self._build_user_card(item))
            elif isinstance(item, Message):
                self.content_area.controls.append(self._build_message_card(item))

    def _build_user_card(self, user: User) -> ft.Container:
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Container(
                        content=ft.Image(src=user.avatar_url, fit=ft.BoxFit.COVER, border_radius=theme.BORDER_RADIUS["full"]),
                        width=56,
                        height=56,
                        border_radius=theme.BORDER_RADIUS["full"],
                        bgcolor=theme.COLORS["divider"],
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Column(
                        controls=[
                            ft.Text(user.username, size=17, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                            ft.Text(f"QQ: {user.uin}", size=14, color=theme.COLORS["text_secondary"]),
                            ft.Text(user.link, size=13, color=theme.COLORS["primary"]),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=4,
                        expand=True,
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=16,
            ),
            padding=theme.SPACING["lg"],
            border_radius=theme.BORDER_RADIUS["large"],
            bgcolor=theme.COLORS["surface"],
            shadow=theme.SHADOW["light"],
        )

    def _build_message_card(self, msg: Message) -> ft.Container:
        avatar_col = []
        if msg.user:
            avatar_col.append(
                ft.Container(
                    content=ft.Image(src=msg.user.avatar_url, fit=ft.BoxFit.COVER, border_radius=theme.BORDER_RADIUS["full"]),
                    width=48,
                    height=48,
                    border_radius=theme.BORDER_RADIUS["full"],
                    bgcolor=theme.COLORS["divider"],
                    alignment=ft.Alignment.CENTER,
                )
            )

        col_controls = [
            ft.Row(
                controls=[
                    ft.Text(msg.user.username if msg.user else "未知", size=16, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                    ft.Icon(ft.Icons.ACCESS_TIME_FILLED, size=14, color=theme.COLORS["text_tertiary"]),
                    ft.Text(f"{msg.time}", size=13, color=theme.COLORS["text_tertiary"]),
                ],
                spacing=8,
            ),
            ft.Text(msg.content or "", size=15, color=theme.COLORS["text_primary"]),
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
                    content=ft.Image(src=first_img, fit=ft.BoxFit.FIT_WIDTH, height=240, width=240, border_radius=theme.BORDER_RADIUS["large"]),
                    items=[
                        ft.PopupMenuItem(content=ft.Text("复制链接", size=14), on_click=lambda _e, url=first_img: _copy_to_clipboard(url)),
                        ft.PopupMenuItem(
                            content=ft.Text("保存图片", size=14),
                            on_click=lambda _e, url=first_img, t=msg.time: (
                                self.on_save_image(url, str(t)) if self.on_save_image else None
                            ),
                        ),
                        ft.PopupMenuItem(content=ft.Text("查看大图", size=14), on_click=_show_img),
                    ],
                    tooltip="图片操作",
                )
                col_controls.append(img_menu)

        for c in msg.comments:
            if c.content:
                col_controls.append(
                    ft.Container(
                        content=ft.Row(
                            controls=[
                                ft.Icon(ft.Icons.REPLY, size=14, color=theme.COLORS["primary"]),
                                ft.Text(c.display_text(), size=13, color=theme.COLORS["primary"]),
                            ],
                            spacing=6,
                        ),
                        margin=ft.Margin(top=8, left=0, right=0, bottom=0),
                    )
                )

        main_content = ft.Column(controls=col_controls, spacing=10, expand=True)

        row_controls: list[ft.Control] = [*avatar_col, main_content] if avatar_col else [main_content]

        return ft.Container(
            content=ft.Row(controls=row_controls, vertical_alignment=ft.CrossAxisAlignment.START, spacing=16),
            padding=theme.SPACING["lg"],
            border_radius=theme.BORDER_RADIUS["large"],
            bgcolor=theme.COLORS["surface"],
            shadow=theme.SHADOW["light"],
        )

    def _export_json(self, _e):
        ExportService.export_json(self.qzone_data, self.data, self.title)

    def _export_excel(self, _e):
        ExportService.export_excel(self.qzone_data, self.data, self.title)

    def _export_markdown(self, _e):
        ExportService.export_markdown(self.qzone_data, self.data, self.title)

    def _export_html(self, _e):
        ExportService.export_html(self.qzone_data, self.data, self.title)

    def _export_hexo(self, _e):
        ExportService.export_hexo_markdown(self.qzone_data, self.data)
