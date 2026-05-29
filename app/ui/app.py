from __future__ import annotations

import os
import platform
import subprocess
import traceback
from typing import Optional

import flet as ft
import httpx

import app.config as cfg
from app.api.qzone import _extract_uin
from app.models import QzoneData
from app.services.data_manager import classify_messages
from app.services.incremental_downloader import IncrementalDownloader
from app.ui.pages.dashboard import create_dashboard
from app.ui.pages.friends import create_friends_page
from app.ui.pages.local_files import LocalFilesPage
from app.ui.pages.login import LoginPage
from app.ui.pages.messages import create_messages_page
from app.ui.pages.pictures import create_pictures_page
from app.ui.pages.settings import create_settings_page
from app.ui.pages.welcome import WelcomePage
from app.ui.theme import theme
from app.utils.file_utils import create_user_dir, save_image, save_video
from app.utils.image_cache import ImageCache
from app.utils.logger import log, set_ui_refs, log_section, log_step, log_error_with_trace, log_progress, log_data_stats


def _open_path(path: str):
    """跨平台打开文件/目录路径"""
    try:
        if platform.system() == "Windows":
            os.startfile(path)
        elif platform.system() == "Darwin":
            subprocess.run(["open", path], check=False)
        else:
            subprocess.run(["xdg-open", path], check=False)
    except Exception as e:
        log(f"打开路径失败: {e}", "error")


class QzoneApp:
    NAV_ITEMS = [
        {"icon": ft.Icons.CLOUD_DOWNLOAD_ROUNDED, "label": "获取内容", "data": "GetContent"},
        {"icon": ft.Icons.CHAT_BUBBLE_OUTLINE_ROUNDED, "label": "说说", "data": "User"},
        {"icon": ft.Icons.FORUM_OUTLINED, "label": "留言", "data": "Leave"},
        {"icon": ft.Icons.PEOPLE_OUTLINE_ROUNDED, "label": "好友", "data": "Friends"},
        {"icon": ft.Icons.SHARE_ROUNDED, "label": "转发", "data": "Forward"},
        {"icon": ft.Icons.MORE_HORIZ_ROUNDED, "label": "其他", "data": "Other"},
        {"icon": ft.Icons.PHOTO_LIBRARY_OUTLINED, "label": "照片墙", "data": "Pictures"},
        {"icon": ft.Icons.ARTICLE_OUTLINED, "label": "Hexo转换", "data": "LocalFiles"},
    ]

    def __init__(self, page: ft.Page):
        self.page = page
        self.qzone_data = QzoneData()
        self.client = httpx.AsyncClient(timeout=30.0, follow_redirects=True)
        self.login_page: Optional[LoginPage] = None
        self.log_ref = ft.Ref[ft.Text]()
        self.active_tab_data = "GetContent"
        self.tabs = ft.Column()
        self.content_area = ft.Container()
        self.sidebar = ft.Container()
        self.user_info_section = ft.Container()
        self.cookies: dict = {}
        self.welcome_page: Optional[WelcomePage] = None

    def build(self):
        log_step("构建UI", "初始化页面配置")
        self.page.title = f"Qzone History v{cfg.VERSION}"
        self.page.bgcolor = theme.COLORS["background"]
        self.page.horizontal_alignment = ft.CrossAxisAlignment.START
        self.page.vertical_alignment = ft.MainAxisAlignment.CENTER
        self.page.padding = 0
        self.page.window.min_height = 780
        self.page.window.min_width = 1280
        self.page.theme_mode = ft.ThemeMode.LIGHT
        self.page.theme = theme.flet_theme()

        set_ui_refs(self.log_ref, self.page)

        self._build_sidebar()
        self._build_content_area()

        main_layout = ft.Row(
            controls=[
                self.sidebar,
                ft.Container(
                    content=self.content_area,
                    expand=True,
                    padding=ft.Padding(left=12, top=20, right=20, bottom=16),
                ),
            ],
            expand=True,
            spacing=0,
        )

        log_text = ft.Text(ref=self.log_ref, size=11, color=theme.COLORS["text_muted"])
        bottom_bar = ft.Container(
            content=log_text,
            padding=ft.Padding(left=32, right=32, top=8, bottom=8),
            bgcolor=theme.COLORS["background"],
            border=ft.Border(
                top=ft.BorderSide(1, theme.COLORS["border_strong"]),
                left=ft.BorderSide(0, ft.Colors.TRANSPARENT),
                right=ft.BorderSide(0, ft.Colors.TRANSPARENT),
                bottom=ft.BorderSide(0, ft.Colors.TRANSPARENT),
            ),
        )

        self.page.add(
            ft.Column(
                controls=[main_layout, bottom_bar],
                expand=True,
                spacing=0,
            )
        )
        log("[启动] 应用界面构建完成", "success")
        self.page.run_task(self._auto_show_login)

    async def _auto_show_login(self):
        total = 20.0
        interval = 0.2
        elapsed = 0.0
        while elapsed < total:
            if not self.welcome_page or self.welcome_page._cancelled:
                return
            remaining = total - elapsed
            self.welcome_page.update_countdown(remaining, total)
            await __import__('asyncio').sleep(interval)
            elapsed += interval
        if self.welcome_page and not self.welcome_page._cancelled:
            if not self.qzone_data.now_login_user:
                self.active_tab_data = "GetContent"
                self._update_nav_active_state()
                self._show_login()

    def _build_sidebar(self):
        self.user_info_section = self._build_user_info()

        nav_controls = []
        for item in self.NAV_ITEMS:
            nav_controls.append(
                ft.Button(
                    content=ft.Row(
                        [
                            ft.Icon(item["icon"], size=17),
                            ft.Text(item["label"], size=13),
                        ],
                        spacing=10,
                    ),
                    on_click=self._on_tab_click,
                    data=item["data"],
                    width=200,
                    **theme.sidebar_item(item["data"] == self.active_tab_data),
                )
            )

        self.tabs = ft.Column(
            controls=nav_controls,
            alignment=ft.MainAxisAlignment.START,
            spacing=2,
        )

        bottom_controls = ft.Column(
            controls=[
                theme.divider(),
                ft.Container(height=8),
                ft.Button(
                    content=ft.Row(
                        [
                            ft.Icon(ft.Icons.SETTINGS_ROUNDED, size=17),
                            ft.Text("设置", size=13),
                        ],
                        spacing=10,
                    ),
                    on_click=self._on_tab_click,
                    data="Settings",
                    width=200,
                    **theme.sidebar_item(False),
                ),
                ft.Button(
                    content=ft.Row(
                        [
                            ft.Icon(ft.Icons.LOGOUT_ROUNDED, size=17),
                            ft.Text("退出登录", size=13, color=theme.COLORS["error"]),
                        ],
                        spacing=10,
                    ),
                    on_click=self._on_tab_click,
                    data="Logout",
                    width=200,
                    **theme.button_danger(),
                ),
            ],
            spacing=2,
        )

        self.sidebar = ft.Container(
            content=ft.Column(
                controls=[
                    self.user_info_section,
                    ft.Container(height=16),
                    theme.divider(),
                    ft.Container(height=10),
                    ft.Container(
                        content=self.tabs,
                        expand=True,
                    ),
                    bottom_controls,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=0,
            ),
            width=236,
            bgcolor=theme.COLORS["background"],
            border=ft.Border(
                top=ft.BorderSide(0, ft.Colors.TRANSPARENT),
                left=ft.BorderSide(0, ft.Colors.TRANSPARENT),
                right=ft.BorderSide(1, theme.COLORS["border_strong"]),
                bottom=ft.BorderSide(0, ft.Colors.TRANSPARENT),
            ),
            padding=ft.Padding(top=16, bottom=16, left=14, right=14),
        )

    def _build_user_info(self) -> ft.Container:
        logo_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "logo.jpg")
        if not os.path.exists(logo_path):
            logo_path = ""

        if logo_path:
            avatar = ft.Container(
                content=ft.Image(
                        src=logo_path,
                        width=40,
                        height=40,
                        fit=ft.BoxFit.COVER,
                        border_radius=ft.BorderRadius.all(theme.RADIUS["pill"]),
                    ),
                    width=42,
                    height=42,
                    border_radius=ft.BorderRadius.all(theme.RADIUS["pill"]),
                bgcolor=theme.COLORS["surface"],
                alignment=ft.Alignment.CENTER,
                border=ft.Border.all(1, theme.COLORS["border_strong"]),
            )
        else:
            avatar = ft.Container(
                content=ft.Icon(
                    ft.Icons.PERSON_OUTLINE_ROUNDED,
                    size=22,
                    color=theme.COLORS["text_muted"],
                ),
                width=42,
                height=42,
                border_radius=ft.BorderRadius.all(theme.RADIUS["pill"]),
                bgcolor=theme.COLORS["hover"],
                alignment=ft.Alignment.CENTER,
                border=ft.Border.all(1, theme.COLORS["border_strong"]),
            )

        return ft.Container(
            content=ft.Row(
                controls=[
                    avatar,
                    ft.Column(
                        controls=[
                            ft.Text(
                                "未登录",
                                size=14,
                                weight=ft.FontWeight.W_600,
                                color=theme.COLORS["text_primary"],
                            ),
                            ft.Text(
                                "QQ空间历史获取",
                                size=11,
                                color=theme.COLORS["text_muted"],
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=2,
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding(top=4, bottom=4, left=4, right=4),
        )

    def _build_content_area(self):
        self.welcome_page = WelcomePage(
            self.page,
            on_jump_to_login=self._on_jump_to_login,
        )
        self.content_area = ft.Container(
            content=self.welcome_page.build(),
            expand=True,
            bgcolor=theme.COLORS["background"],
            padding=ft.Padding(left=32, top=28, right=32, bottom=28),
        )

    def _on_jump_to_login(self):
        if self.welcome_page:
            self.welcome_page.cancel()
        self.active_tab_data = "GetContent"
        self._update_nav_active_state()
        self._show_login()

    def _rebuild(self, new_mode: str | None = None):
        self.page.controls.clear()
        self.page.theme_mode = ft.ThemeMode.LIGHT
        self.page.bgcolor = theme.COLORS["background"]
        self.page.theme = theme.flet_theme()
        self.build()
        self.page.update()

    def _update_user_info(self):
        user = self.qzone_data.now_login_user
        if user and self.user_info_section:
            row = self.user_info_section.content
            if isinstance(row, ft.Row):
                avatar_container = row.controls[0]
                info_col = row.controls[1]
                if isinstance(avatar_container, ft.Container):
                    avatar_container.content = ft.Image(
                        src=user.avatar_url,
                        width=40,
                        height=40,
                        fit=ft.BoxFit.COVER,
                        border_radius=ft.BorderRadius.all(theme.RADIUS["pill"]),
                    )
                if isinstance(info_col, ft.Column) and len(info_col.controls) >= 2:
                    info_col.controls[0] = ft.Text(
                        user.username,
                        size=14,
                        weight=ft.FontWeight.W_600,
                        color=theme.COLORS["text_primary"],
                    )
                    info_col.controls[1] = ft.Text(
                        f"QQ: {user.uin}",
                        size=11,
                        color=theme.COLORS["text_muted"],
                    )
                self.user_info_section.update()

    def _on_tab_click(self, e):
        data = e.control.data
        if data == "Logout":
            self._logout()
            return
        if data == "Settings":
            self._show_settings()
            return

        self.active_tab_data = data
        self._update_nav_active_state()

        if data == "GetContent":
            self._show_login()
            return

        if not self.qzone_data.now_login_user:
            log("请先登录后再查看此页面", "warning")
            self.content_area.content = theme.empty_state(
                ft.Icon(ft.Icons.LOGIN_ROUNDED),
                "请先登录",
                "点击左侧「获取内容」进行登录",
            )
            self.content_area.update()
            return

        if data == "User":
            self._show_messages("说说列表", self.qzone_data.user_says)
        elif data == "Leave":
            self._show_messages("留言列表", self.qzone_data.leaves)
        elif data == "Friends":
            self._show_friends()
        elif data == "Forward":
            self._show_messages("转发列表", self.qzone_data.forwards)
        elif data == "Other":
            self._show_messages("其他列表", self.qzone_data.others)
        elif data == "Pictures":
            self._show_pictures()
        elif data == "LocalFiles":
            self._show_local_files()

    def _update_nav_active_state(self):
        for i, item in enumerate(self.NAV_ITEMS):
            btn = self.tabs.controls[i]
            if isinstance(btn, ft.Button):
                btn.style = theme.sidebar_item(item["data"] == self.active_tab_data)["style"]
        self.tabs.update()

    def _show_login(self):
        self.login_page = LoginPage(
            self.page, self.client, self.qzone_data, on_login_success=self._on_login_success
        )
        self.content_area.content = self.login_page.build()
        self.content_area.update()
        self.page.run_task(self.login_page.load_qr)

    async def _on_login_success(self, cookies):
        log_section("登录成功 - 开始获取数据")
        try:
            self.cookies = cookies
            log_step("数据获取", "开始获取QQ空间数据")
            if self.login_page:
                self.login_page.show_progress("正在初始化增量同步...")

            login_uin = _extract_uin(cookies)

            # 确保用户目录存在
            if self.qzone_data.now_login_user:
                self.qzone_data.save_path = create_user_dir(self.qzone_data.now_login_user.uin)
                if self.qzone_data.save_path:
                    ImageCache.set_user_cache_dir(self.qzone_data.save_path)

            # 初始化增量下载器
            downloader = None
            if self.qzone_data.save_path:
                downloader = IncrementalDownloader(self.qzone_data.save_path, login_uin)
                stats = downloader.get_stats()
                if stats.get("data_file", {}).get("exists"):
                    log(f"[增量] 检测到本地缓存，上次同步: {stats.get('last_sync_time', '未知')}", "info")
                else:
                    log("[增量] 首次运行，将执行全量同步", "info")

            if self.login_page:
                self.login_page.show_progress("正在获取说说数据...")

            log_data_stats(login_uin=login_uin, 数据类型="说说")
            if downloader:
                user_says = await downloader.sync_messages(self.client, cookies, login_uin)
            else:
                from app.api.qzone import fetch_all_messages
                user_says = await fetch_all_messages(self.client, cookies, login_uin)
            log_data_stats(说说数量=len(user_says))
            if self.login_page:
                self.login_page.update_progress(0.3, "正在获取留言数据...")

            log_step("数据获取", "开始获取留言板数据")
            if downloader:
                leaves = await downloader.sync_board_messages(self.client, cookies)
            else:
                from app.api.qzone import fetch_all_board_messages
                leaves = await fetch_all_board_messages(self.client, cookies)
            log_data_stats(留言数量=len(leaves))
            if self.login_page:
                self.login_page.update_progress(0.5, "正在获取好友数据...")

            log_step("数据获取", "开始获取好友列表")
            if downloader:
                friends = await downloader.sync_friends(self.client, cookies)
            else:
                from app.api.qzone import fetch_friends
                friends = await fetch_friends(self.client, cookies)
            log_data_stats(好友数量=len(friends))
            if self.login_page:
                self.login_page.update_progress(0.7, "正在处理数据...")

            self.qzone_data.messages = user_says + leaves
            self.qzone_data.friends = friends

            # 保存完整数据到本地
            if downloader:
                downloader.save_full_data(self.qzone_data)
                log("[增量] 数据已持久化到本地", "info")

            if self.qzone_data.save_path:
                log_step("文件系统", f"用户目录: {self.qzone_data.save_path}")
            self._update_user_info()

            log_step("数据处理", "开始分类消息")
            classify_messages(self.qzone_data)
            if self.login_page:
                self.login_page.update_progress(0.9, "正在生成仪表盘...")

            self.content_area.content = create_dashboard(
                self.qzone_data,
                on_open_dir=self._open_user_dir,
                on_download_details=self._show_detail_download_page,
            )
            self.content_area.update()
            log("[完成] 数据获取与处理全部完成", "success")
        except Exception as ex:
            log_error_with_trace(f"获取数据失败: {ex}", ex)

    def _show_messages(self, title: str, messages: list):
        self.content_area.content = create_messages_page(
            self.qzone_data,
            messages,
            title,
            on_save_image=self._save_image,
            on_save_video=self._save_video,
            http_client=self.client,
        )
        self.content_area.update()

    def _show_friends(self):
        self.content_area.content = create_friends_page(
            self.qzone_data.friends,
            qzone_data=self.qzone_data,
            on_save_image=self._save_image,
        )
        self.content_area.update()

    def _show_pictures(self):
        self.content_area.content = create_pictures_page(
            self.page,
            self.qzone_data,
            on_save_image=self._save_image,
            http_client=self.client,
        )
        self.content_area.update()

    def _show_local_files(self):
        page = LocalFilesPage(self.page, self.qzone_data, self.client, on_refresh=self._show_local_files)
        self.content_area.content = page.build()
        self.content_area.update()

    def _show_settings(self):
        self.content_area.content = create_settings_page(self.page)
        self.content_area.update()

    def _show_detail_download_page(self, e=None):
        from app.ui.pages.detail_download import create_detail_download_page
        self.content_area.content = create_detail_download_page(
            self.page,
            self.qzone_data,
            self.client,
            self.cookies,
        )
        self.content_area.update()

    def _logout(self):
        log_section("退出登录")
        self.qzone_data = QzoneData()
        self.cookies = {}
        self.active_tab_data = "GetContent"
        self._rebuild()
        log("[完成] 已退出登录并清理数据", "info")

    def _open_user_dir(self, e):
        if self.qzone_data.save_path and os.path.exists(self.qzone_data.save_path):
            _open_path(self.qzone_data.save_path)

    def _save_image(self, url: str, time_str: str):
        if not self.qzone_data.save_path:
            log("[错误] 未设置保存路径，无法保存图片", "error")
            return
        try:
            log_step("文件保存", f"开始保存图片 | 时间: {time_str}")
            self.page.run_task(save_image, self.client, url, time_str, self.qzone_data.save_path)
            log("[文件] 图片保存任务已提交", "info")
        except Exception as ex:
            log_error_with_trace(f"保存图片失败: {ex}", ex)

    def _save_video(self, url: str, filename: str):
        if not self.qzone_data.save_path:
            log("[错误] 未设置保存路径，无法保存视频", "error")
            return
        try:
            log_step("文件保存", f"开始保存视频 | 文件名: {filename}")
            self.page.run_task(save_video, self.client, url, filename, self.qzone_data.save_path)
            log("[文件] 视频保存任务已提交", "info")
        except Exception as ex:
            log_error_with_trace(f"保存视频失败: {ex}", ex)
