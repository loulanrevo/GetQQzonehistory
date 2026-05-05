from __future__ import annotations

import flet as ft

import app.config as cfg


def create_welcome_page() -> ft.Column:
    return ft.Column(
        controls=[
            ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Text("QQ空间历史内容获取工具", size=28, weight="bold", color=ft.Colors.BLUE_400),
                        ft.Divider(height=20),
                        ft.Text("使用步骤", size=20, weight="bold"),
                        ft.Column(
                            controls=[
                                ft.Text("1. 点击左侧「获取内容」按钮", size=16),
                                ft.Text("2. 使用手机QQ扫描二维码登录", size=16),
                                ft.Text("3. 等待系统自动获取QQ空间历史数据", size=16),
                                ft.Text("4. 获取完成后可查看各类列表和统计信息", size=16),
                            ],
                            spacing=10,
                        ),
                        ft.Divider(height=20),
                        ft.Text("功能特点", size=20, weight="bold"),
                        ft.Column(
                            controls=[
                                ft.Text("• 支持导出为 JSON、Excel、Markdown、HTML 格式", size=14, color=ft.Colors.GREY_600),
                                ft.Text("• 查看说说、留言、好友互动等详细记录", size=14, color=ft.Colors.GREY_600),
                                ft.Text("• 统计空间交互数据和好友排行榜", size=14, color=ft.Colors.GREY_600),
                                ft.Text("• 浏览照片墙并支持图片保存功能", size=14, color=ft.Colors.GREY_600),
                                ft.Text("• JSON API 直接获取数据，速度更快", size=14, color=ft.Colors.GREY_600),
                            ],
                            spacing=8,
                        ),
                        ft.Divider(height=30),
                        ft.Text(f"当前版本: v{cfg.VERSION}", size=12, color=ft.Colors.GREY_500),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=15,
                ),
                padding=40,
                alignment=ft.Alignment.CENTER,
                border_radius=15,
                bgcolor=ft.Colors.with_opacity(0.05, ft.Colors.BLUE_100),
            ),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        expand=True,
    )
