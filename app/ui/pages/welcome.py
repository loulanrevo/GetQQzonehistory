from __future__ import annotations

import flet as ft

import app.config as cfg
from app.ui.theme import theme


class WelcomePage:
    def __init__(self, page: ft.Page, on_jump_to_login=None):
        self.page = page
        self.on_jump_to_login = on_jump_to_login
        self.countdown_text = theme.text(
            "20 秒后将自动跳转至扫码登录",
            size=12,
            color=theme.COLORS["text_muted"],
            weight=ft.FontWeight.W_400,
        )
        self.progress_bar = ft.ProgressBar(
            value=1.0,
            width=320,
            height=2,
            color=theme.COLORS["text_primary"],
            bgcolor=theme.COLORS["border_strong"],
            border_radius=ft.BorderRadius.all(theme.RADIUS["pill"]),
        )
        self.jump_btn = ft.Button(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.LOGIN_ROUNDED, size=14),
                    theme.text("立即登录", size=13, weight=ft.FontWeight.W_400),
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
                ft.Container(height=24),
                ft.Container(
                    content=ft.Column(
                        controls=[
                            _build_header(),
                            ft.Container(height=32),
                            _build_steps_section(),
                            ft.Container(height=20),
                            _build_features_section(),
                            ft.Container(height=28),
                            self._build_countdown_section(),
                            ft.Container(height=16),
                            _build_footer(),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=0,
                    ),
                    padding=ft.Padding(left=48, right=48, top=44, bottom=44),
                    width=520,
                    bgcolor=theme.COLORS["surface"],
                    border_radius=ft.BorderRadius.all(theme.RADIUS["md"]),
                    border=ft.Border.all(1, theme.COLORS["border_strong"]),
                    shadow=ft.BoxShadow(
                        spread_radius=0,
                        blur_radius=2,
                        color=theme.COLORS["shadow"],
                        offset=ft.Offset(0, 1),
                    ),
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
                                size=14,
                                color=theme.COLORS["text_muted"],
                            ),
                            self.countdown_text,
                        ],
                        spacing=6,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        alignment=ft.MainAxisAlignment.CENTER,
                    ),
                    ft.Container(height=8),
                    self.progress_bar,
                    ft.Container(height=12),
                    self.jump_btn,
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=0,
            ),
            padding=ft.Padding(left=20, right=20, top=16, bottom=16),
            border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
            bgcolor=theme.COLORS["background"],
            width=380,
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
                    ft.Icons.CLOUD_DOWNLOAD_OUTLINED,
                    size=24,
                    color=theme.COLORS["text_primary"],
                ),
                width=48,
                height=48,
                border_radius=ft.BorderRadius.all(theme.RADIUS["md"]),
                bgcolor=theme.COLORS["hover"],
                alignment=ft.Alignment.CENTER,
            ),
            ft.Container(height=16),
            theme.text(
                "QQ空间历史内容获取工具",
                size=22,
                weight=ft.FontWeight.W_500,
                color=theme.COLORS["text_primary"],
            ),
            ft.Container(height=4),
            theme.text(
                "轻松获取、管理和导出你的QQ空间历史记录",
                size=13,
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
        theme.text(
            "使用步骤",
            size=11,
            weight=ft.FontWeight.W_400,
            color=theme.COLORS["text_muted"],
        ),
        ft.Container(height=10),
    ]

    for num, text in items:
        controls.append(
            ft.Row(
                controls=[
                    ft.Container(
                        content=theme.text(
                            num,
                            size=10,
                            weight=ft.FontWeight.W_400,
                            color="#FFFFFF",
                        ),
                        width=20,
                        height=20,
                        border_radius=ft.BorderRadius.all(theme.RADIUS["xs"]),
                        bgcolor=theme.COLORS["text_primary"],
                        alignment=ft.Alignment.CENTER,
                    ),
                    theme.text(
                        text,
                        size=13,
                        color=theme.COLORS["text_secondary"],
                    ),
                ],
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )

    return ft.Container(
        content=ft.Column(controls=controls, spacing=8),
        padding=ft.Padding(left=16, right=16, top=14, bottom=14),
        border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
        bgcolor=theme.COLORS["background"],
        border=ft.Border.all(1, theme.COLORS["border_strong"]),
        width=380,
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
        theme.text(
            "功能特点",
            size=11,
            weight=ft.FontWeight.W_400,
            color=theme.COLORS["text_muted"],
        ),
        ft.Container(height=10),
    ]

    for text in items:
        controls.append(
            ft.Row(
                controls=[
                    ft.Container(
                        width=4,
                        height=4,
                        border_radius=2,
                        bgcolor=theme.COLORS["teal"],
                    ),
                    theme.text(
                        text,
                        size=13,
                        color=theme.COLORS["text_secondary"],
                    ),
                ],
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )

    return ft.Container(
        content=ft.Column(controls=controls, spacing=8),
        padding=ft.Padding(left=16, right=16, top=14, bottom=14),
        border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
        bgcolor=theme.COLORS["background"],
        border=ft.Border.all(1, theme.COLORS["border_strong"]),
        width=380,
    )


def _build_footer() -> ft.Container:
    return ft.Container(
        content=ft.Row(
            controls=[
                ft.Icon(ft.Icons.INFO_OUTLINE_ROUNDED, size=12, color=theme.COLORS["text_muted"]),
                theme.text(f"Version {cfg.VERSION}", size=11, color=theme.COLORS["text_muted"]),
            ],
            spacing=5,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        alignment=ft.Alignment.CENTER,
    )
