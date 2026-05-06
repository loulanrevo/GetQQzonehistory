from __future__ import annotations

import flet as ft

import app.config as cfg
from app.ui.theme import theme


def create_welcome_page() -> ft.Column:
    return ft.Column(
        controls=[
            ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Icon(ft.Icons.CLOUD_DOWNLOAD_OUTLINED, size=64, color=theme.COLORS["primary"]),
                        ft.Text("QQ空间历史内容获取工具", size=28, weight=ft.FontWeight.W_700, color=theme.COLORS["text_primary"]),
                        ft.Text("轻松获取、管理和导出你的QQ空间历史记录", size=16, color=theme.COLORS["text_secondary"]),
                        ft.Divider(height=32, color=theme.COLORS["divider"]),
                        _build_section_card("使用步骤", [
                            ("1", "点击左侧「获取内容」按钮开始"),
                            ("2", "使用手机QQ扫描二维码登录"),
                            ("3", "等待系统自动获取历史数据"),
                            ("4", "查看各类列表和统计信息"),
                        ]),
                        ft.Container(height=24),
                        _build_section_card("功能特点", [
                            (None, "支持导出为 JSON、Excel、Markdown、HTML 格式"),
                            (None, "查看说说、留言、好友互动等详细记录"),
                            (None, "统计空间交互数据和好友排行榜"),
                            (None, "浏览照片墙并支持图片保存功能"),
                            (None, "JSON API 直接获取数据，速度更快"),
                        ], show_numbers=False),
                        ft.Container(height=32),
                        ft.Text(f"Version {cfg.VERSION}", size=13, color=theme.COLORS["text_tertiary"], weight=ft.FontWeight.W_500),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=12,
                ),
                padding=ft.Padding(left=48, right=48, top=40, bottom=40),
                alignment=ft.Alignment.CENTER,
                border_radius=theme.BORDER_RADIUS["xlarge"],
                bgcolor=theme.COLORS["surface"],
                shadow=theme.SHADOW["medium"],
            ),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        expand=True,
    )


def _build_section_card(title: str, items: list, show_numbers: bool = True) -> ft.Container:
    controls: list[ft.Control] = [ft.Text(title, size=18, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"])]

    for num, text in items:
        if show_numbers:
            row = ft.Row(
                controls=[
                    ft.Container(
                        content=ft.Text(num, size=14, weight=ft.FontWeight.W_600, color=theme.COLORS["primary"]),
                        width=28,
                        height=28,
                        border_radius=theme.BORDER_RADIUS["full"],
                        bgcolor=ft.Colors.with_opacity(0.1, theme.COLORS["primary"]),
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Text(text, size=15, color=theme.COLORS["text_primary"]),
                ],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        else:
            row = ft.Row(
                controls=[
                    ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINED, size=20, color=theme.COLORS["success"]),
                    ft.Text(text, size=15, color=theme.COLORS["text_primary"]),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        controls.append(row)

    return ft.Container(
        content=ft.Column(controls=controls, spacing=14),
        padding=theme.SPACING["lg"],
        border_radius=theme.BORDER_RADIUS["large"],
        bgcolor=ft.Colors.with_opacity(0.5, theme.COLORS["background"]),
    )
