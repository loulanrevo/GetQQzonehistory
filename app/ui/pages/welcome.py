from __future__ import annotations

import flet as ft

import app.config as cfg
from app.ui.theme import theme


class WelcomePage:
    def __init__(self, page: ft.Page, on_jump_to_login=None):
        self.page = page
        self.on_jump_to_login = on_jump_to_login
        self.countdown_text = ft.Text(
            "20 秒后将自动跳转至扫码登录",
            size=13,
            color=theme.COLORS["text_secondary"],
            weight=ft.FontWeight.W_500,
        )
        self.progress_bar = ft.ProgressBar(
            value=1.0,
            width=360,
            height=4,
            color=theme.COLORS["text"],
            bgcolor=theme.COLORS["hover"],
            border_radius=ft.BorderRadius.all(theme.RADIUS["pill"]),
        )
        self.jump_btn = ft.Button(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.LOGIN_ROUNDED, size=14),
                    ft.Text("立即登录", size=13, weight=ft.FontWeight.W_500),
                ],
                spacing=6,
            ),
            on_click=self._on_jump_click,
            **theme.button_primary(),
        )
        self._cancelled = False

    def build(self) -> ft.Column:
        return ft.Column(
            controls=[
                ft.Container(height=40),
                ft.Container(
                    content=ft.Column(
                        controls=[
                            _build_header(),
                            ft.Container(height=28),
                            _build_steps_section(),
                            ft.Container(height=16),
                            _build_features_section(),
                            ft.Container(height=24),
                            self._build_countdown_section(),
                            ft.Container(height=16),
                            _build_footer(),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=0,
                    ),
                    padding=ft.Padding(left=44, right=44, top=36, bottom=36),
                    width=500,
                    bgcolor=theme.COLORS["surface"],
                    border_radius=ft.BorderRadius.all(theme.RADIUS["lg"]),
                    border=ft.Border.all(1, theme.COLORS["border_strong"]),
                ),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
        )

    def _build_countdown_section(self) -> ft.Container:
        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Icon(
                                ft.Icons.ACCESS_TIME_ROUNDED,
                                size=16,
                                color=theme.COLORS["text_secondary"],
                            ),
                            self.countdown_text,
                        ],
                        spacing=6,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        alignment=ft.MainAxisAlignment.CENTER,
                    ),
                    ft.Container(height=10),
                    self.progress_bar,
                    ft.Container(height=14),
                    self.jump_btn,
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=0,
            ),
            padding=ft.Padding(left=20, right=20, top=16, bottom=16),
            border_radius=ft.BorderRadius.all(theme.RADIUS["lg"]),
            bgcolor=theme.COLORS["background"],
            border=ft.Border.all(1, theme.COLORS["border_strong"]),
            width=400,
        )

    def _on_jump_click(self, e):
        self._cancelled = True
        if self.on_jump_to_login:
            self.on_jump_to_login()

    def update_countdown(self, remaining: float, total: float):
        if self._cancelled:
            return
        progress = max(0.0, min(1.0, remaining / total))
        self.progress_bar.value = progress
        seconds = int(remaining)
        self.countdown_text.value = f"{seconds} 秒后将自动跳转至扫码登录"
        try:
            self.page.update()
        except Exception:
            pass

    def cancel(self):
        self._cancelled = True


def create_welcome_page(page: ft.Page = None, on_jump_to_login=None) -> WelcomePage:
    return WelcomePage(page, on_jump_to_login)


def _build_header() -> ft.Column:
    return ft.Column(
        controls=[
            ft.Container(
                content=ft.Icon(
                    ft.Icons.CLOUD_DOWNLOAD_ROUNDED,
                    size=32,
                    color=theme.COLORS["text"],
                ),
                width=64,
                height=64,
                border_radius=ft.BorderRadius.all(theme.RADIUS["lg"]),
                bgcolor=theme.COLORS["hover"],
                alignment=ft.Alignment.CENTER,
            ),
            ft.Container(height=20),
            ft.Text(
                "QQ空间历史内容获取工具",
                size=24,
                weight=ft.FontWeight.W_700,
                color=theme.COLORS["text_primary"],
            ),
            ft.Container(height=6),
            ft.Text(
                "轻松获取、管理和导出你的QQ空间历史记录",
                size=14,
                color=theme.COLORS["text_secondary"],
            ),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=0,
    )


def _build_steps_section() -> ft.Container:
    items = [
        ("1", "点击左侧「获取内容」按钮开始"),
        ("2", "使用手机QQ扫描二维码登录"),
        ("3", "等待系统自动获取历史数据"),
        ("4", "查看各类列表和统计信息"),
    ]

    controls = [
        ft.Text(
            "使用步骤",
            size=13,
            weight=ft.FontWeight.W_600,
            color=theme.COLORS["text_primary"],
        ),
        ft.Container(height=12),
    ]

    for num, text in items:
        controls.append(
            ft.Row(
                controls=[
                    ft.Container(
                        content=ft.Text(
                            num,
                            size=11,
                            weight=ft.FontWeight.W_700,
                            color="#FFFFFF",
                        ),
                        width=24,
                        height=24,
                        border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                        bgcolor=theme.COLORS["text"],
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Text(
                        text,
                        size=13,
                        color=theme.COLORS["text_secondary"],
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )

    return ft.Container(
        content=ft.Column(controls=controls, spacing=10),
        padding=ft.Padding(left=20, right=20, top=18, bottom=18),
        border_radius=ft.BorderRadius.all(theme.RADIUS["lg"]),
        bgcolor=theme.COLORS["background"],
        border=ft.Border.all(1, theme.COLORS["border_strong"]),
    )


def _build_features_section() -> ft.Container:
    items = [
        "支持导出为 JSON、Excel、Markdown、HTML 格式",
        "查看说说、留言、好友互动等详细记录",
        "统计空间交互数据和好友排行榜",
        "浏览照片墙并支持图片保存功能",
        "JSON API 直接获取数据，速度更快",
    ]

    controls = [
        ft.Text(
            "功能特点",
            size=13,
            weight=ft.FontWeight.W_600,
            color=theme.COLORS["text_primary"],
        ),
        ft.Container(height=12),
    ]

    for text in items:
        controls.append(
            ft.Row(
                controls=[
                    ft.Container(
                        width=5,
                        height=5,
                        border_radius=3,
                        bgcolor=theme.COLORS["teal"],
                    ),
                    ft.Text(
                        text,
                        size=13,
                        color=theme.COLORS["text_secondary"],
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )

    return ft.Container(
        content=ft.Column(controls=controls, spacing=10),
        padding=ft.Padding(left=20, right=20, top=18, bottom=18),
        border_radius=ft.BorderRadius.all(theme.RADIUS["lg"]),
        bgcolor=theme.COLORS["background"],
        border=ft.Border.all(1, theme.COLORS["border_strong"]),
    )


def _build_footer() -> ft.Container:
    return ft.Container(
        content=ft.Row(
            controls=[
                ft.Icon(ft.Icons.INFO_OUTLINE_ROUNDED, size=13, color=theme.COLORS["text_muted"]),
                ft.Text(f"Version {cfg.VERSION}", size=11, color=theme.COLORS["text_muted"]),
            ],
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        alignment=ft.Alignment.CENTER,
    )
