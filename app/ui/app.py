from __future__ import annotations

import asyncio
import os
from typing import Optional

import flet as ft
import httpx

import app.config as cfg
from app.api.auth import get_user_info
from app.api.qzone import fetch_all_board_messages, fetch_all_messages, fetch_friends
from app.models import QzoneData
from app.services.data_manager import classify_messages
from app.ui.pages.dashboard import create_dashboard
from app.ui.pages.friends import create_friends_page
from app.ui.pages.local_files import LocalFilesPage
from app.ui.pages.login import LoginPage
from app.ui.pages.messages import create_messages_page
from app.ui.pages.pictures import create_pictures_page
from app.ui.pages.welcome import create_welcome_page
from app.utils.file_utils import create_user_dir, save_image
from app.utils.logger import log, set_ui_refs


class QzoneApp:
    def __init__(self, page: ft.Page):
        self.page = page
        self.qzone_data = QzoneData()
        self.client = httpx.AsyncClient(timeout=30.0, follow_redirects=True)
        self.login_page: Optional[LoginPage] = None
        self.log_ref = ft.Ref[ft.Text]()
        self.content_area = ft.Container(expand=True, padding=20, border_radius=10, col=10)
        self.tabs: ft.Column = None

    def build(self):
        self.page.title = f"QQ空间历史内容获取 v{cfg.VERSION}"
        self.page.horizontal_alignment = ft.CrossAxisAlignment.START
        self.page.vertical_alignment = ft.MainAxisAlignment.CENTER
        self.page.padding = ft.Padding.only(left=20, top=20, right=20, bottom=5)
        self.page.window.min_height = 700
        self.page.window.min_width = 1200
        self.page.theme = ft.Theme(font_family="Microsoft YaHei")

        set_ui_refs(self.log_ref, self.page)

        logo_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "logo.jpg")
        if not os.path.exists(logo_path):
            logo_path = ""

        user_info = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Image(src=logo_path, width=80, height=80, border_radius=100) if logo_path else ft.Icon(ft.Icons.PERSON, size=80),
                    ft.Text("未登录", size=20, weight="bold"),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            width=200,
            padding=20,
        )

        self.tabs = ft.Column(
            controls=[
                ft.Button("获取内容", on_click=self._on_tab_click, data="GetContent", width=self.page.width),
                ft.Button("说说列表", on_click=self._on_tab_click, data="User", width=self.page.width, disabled=True),
                ft.Button("留言列表", on_click=self._on_tab_click, data="Leave", width=self.page.width, disabled=True),
                ft.Button("好友列表", on_click=self._on_tab_click, data="Friends", width=self.page.width, disabled=True),
                ft.Button("转发列表", on_click=self._on_tab_click, data="Forward", width=self.page.width, disabled=True),
                ft.Button("其他列表", on_click=self._on_tab_click, data="Other", width=self.page.width, disabled=True),
                ft.Button("照片墙", on_click=self._on_tab_click, data="Pictures", width=self.page.width, disabled=True),
                ft.Button("本地文件", on_click=self._on_tab_click, data="LocalFiles", width=self.page.width),
                ft.Button("退出登录", on_click=self._on_tab_click, data="Logout", width=self.page.width),
            ],
            alignment="center",
            spacing=10,
        )

        left_panel = ft.Container(
            content=ft.Column(
                controls=[user_info, self.tabs],
                spacing=20,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                scroll=ft.ScrollMode.HIDDEN,
            ),
            alignment=ft.Alignment.CENTER,
            col=2,
            border_radius=10,
            padding=10,
        )

        self.content_area.content = create_welcome_page()

        main_layout = ft.ResponsiveRow(
            controls=[left_panel, self.content_area],
            expand=True,
            alignment="start",
        )

        log_text = ft.Text(ref=self.log_ref, size=12, color="blue")
        self.page.add(main_layout)
        self.page.add(log_text)
        log("应用启动完成", "success")

    def _update_user_info(self):
        user = self.qzone_data.now_login_user
        if user and self.tabs:
            left_col = self.tabs.parent
            if left_col and left_col.controls:
                user_container = left_col.controls[0]
                if hasattr(user_container, "content") and hasattr(user_container.content, "controls"):
                    controls = user_container.content.controls
                    if len(controls) >= 2:
                        if isinstance(controls[0], ft.Image):
                            controls[0].src = user.avatar_url
                        elif isinstance(controls[0], ft.Icon):
                            controls[0] = ft.Image(src=user.avatar_url, width=80, height=80, border_radius=100)
                        controls[1].value = user.username

    def _unlock_tabs(self):
        if self.tabs:
            for tab in self.tabs.controls:
                tab.disabled = False

    def _on_tab_click(self, e):
        tab_data = e.control.data

        if tab_data == "Logout":
            self._logout()
            return

        if tab_data == "LocalFiles":
            lf = LocalFilesPage(self.page, self.qzone_data.save_path or "")
            self.content_area.content = lf.build()
            self.page.update()
            return

        if not self.page.session.store.contains_key("user_cookies"):
            log("请先登录", "error")
            self._show_login_page()
            return

        if tab_data == "GetContent":
            if self.qzone_data.messages:
                self._show_dashboard()
            else:
                self._show_login_page()
        elif tab_data == "User":
            if not self.qzone_data.user_says:
                log("暂无说说数据，请先获取内容", "error")
                return
            self.content_area.content = create_messages_page(
                self.qzone_data, self.qzone_data.user_says, "说说列表",
                on_save_image=self._on_save_image,
            )
        elif tab_data == "Leave":
            if not self.qzone_data.leaves:
                log("暂无留言数据，请先获取内容", "error")
                return
            self.content_area.content = create_messages_page(
                self.qzone_data, self.qzone_data.leaves, "留言列表",
                on_save_image=self._on_save_image,
            )
        elif tab_data == "Friends":
            if not self.qzone_data.friends:
                log("暂无好友数据，请先获取内容", "error")
                return
            self.content_area.content = create_friends_page(
                self.qzone_data, on_save_image=self._on_save_image,
            )
        elif tab_data == "Forward":
            if not self.qzone_data.forward:
                log("暂无转发数据，请先获取内容", "error")
                return
            self.content_area.content = create_messages_page(
                self.qzone_data, self.qzone_data.forward, "转发列表",
                on_save_image=self._on_save_image,
            )
        elif tab_data == "Other":
            if not self.qzone_data.other:
                log("暂无其他数据，请先获取内容", "error")
                return
            self.content_area.content = create_messages_page(
                self.qzone_data, self.qzone_data.other, "其他列表",
                on_save_image=self._on_save_image,
            )
        elif tab_data == "Pictures":
            if not self.qzone_data.messages:
                log("暂无图片数据，请先获取内容", "error")
                return
            self.content_area.content = create_pictures_page(
                self.page, self.qzone_data, on_save_image=self._on_save_image,
            )

        self.page.update()

    def _show_login_page(self):
        self.login_page = LoginPage(
            self.page, self.client, self.qzone_data, self._on_login_success
        )
        self.content_area.content = self.login_page.build()
        self.page.update()
        self.page.run_task(self.login_page.load_qr)

    def _show_dashboard(self):
        self.content_area.content = create_dashboard(
            self.qzone_data, on_open_dir=self._open_save_dir
        )
        self.page.update()

    async def _on_login_success(self, cookies: dict):
        user = self.qzone_data.now_login_user
        if not user:
            return

        self._update_user_info()

        save_path = create_user_dir(user.uin)
        if save_path:
            self.qzone_data.save_path = save_path
            from app.utils.logger import setup_logger
            setup_logger(save_path)

        self.login_page.show_progress("正在获取QQ空间数据...")

        async def progress_callback(total: int, pos: int, page_count: int):
            self.login_page.update_progress(
                min(pos / max(pos + cfg.PAGE_SIZE * 5, 1), 0.95),
                f"正在获取数据... 已获取 {total} 条记录",
            )

        try:
            messages = await fetch_all_messages(
                self.client, cookies, user.uin, progress_callback
            )
            self.qzone_data.messages = messages

            board_messages = await fetch_all_board_messages(
                self.client, cookies,
            )
            self.qzone_data.messages.extend(board_messages)

            friends = await fetch_friends(self.client, cookies)
            if friends:
                self.qzone_data.friends = friends

            classify_messages(self.qzone_data)
            self._unlock_tabs()
            self._show_dashboard()
            log(f"获取完成！共 {len(self.qzone_data.messages)} 条记录", "success")
        except Exception as e:
            log(f"获取数据时发生错误: {e}", "error")

    def _logout(self):
        self.page.session.store.clear()
        self.qzone_data.reset()
        self._update_user_info()
        for tab in self.tabs.controls:
            if tab.data not in ("GetContent", "Logout", "LocalFiles"):
                tab.disabled = True
        self.content_area.content = create_welcome_page()
        self.page.update()
        log("已退出登录")

    def _on_save_image(self, url: str, file_name: str):
        if self.qzone_data.save_path:
            self.page.run_task(save_image, self.client, url, file_name, self.qzone_data.save_path)

    def _open_save_dir(self, e=None):
        target = self.qzone_data.save_path or os.getcwd()
        if os.path.exists(target):
            os.startfile(target)
