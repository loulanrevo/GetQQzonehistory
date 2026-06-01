from __future__ import annotations

import flet as ft

from app.ui.theme import theme


def create_settings_page(page: ft.Page) -> ft.Column:
    appearance_section = ft.Container(
        content=ft.Column(
            controls=[
                theme.text(
                    "外观",
                    size=11,
                    weight=ft.FontWeight.W_400,
                    color=theme.COLORS["text_muted"],
                ),
                ft.Container(height=8),
                _build_settings_row(
                    icon=ft.Icons.DARK_MODE_OUTLINED,
                    title="深色模式",
                    subtitle="已关闭",
                    trailing=ft.Container(),
                ),
                theme.divider(),
                _build_settings_row(
                    icon=ft.Icons.PALETTE_OUTLINED,
                    title="主题色",
                    subtitle="Notion 风格",
                    trailing=ft.Container(
                        content=ft.Row(
                            controls=[
                                _color_dot(theme.COLORS["text_primary"]),
                                _color_dot(theme.COLORS["blue"]),
                                _color_dot(theme.COLORS["purple"]),
                            ],
                            spacing=5,
                        ),
                    ),
                ),
            ],
            spacing=0,
        ),
        padding=theme.SPACING["lg"],
        **theme.card(radius="md"),
    )

    about_section = ft.Container(
        content=ft.Column(
            controls=[
                theme.text(
                    "关于",
                    size=11,
                    weight=ft.FontWeight.W_400,
                    color=theme.COLORS["text_muted"],
                ),
                ft.Container(height=8),
                _build_settings_row(
                    icon=ft.Icons.INFO_OUTLINE_ROUNDED,
                    title="版本",
                    subtitle="v2.0.0",
                    trailing=ft.Container(),
                ),
                theme.divider(),
                _build_settings_row(
                    icon=ft.Icons.CODE_ROUNDED,
                    title="设计语言",
                    subtitle="Notion Style · 极简文档",
                    trailing=ft.Container(),
                ),
                theme.divider(),
                _build_settings_row(
                    icon=ft.Icons.PUBLIC_ROUNDED,
                    title="技术栈",
                    subtitle="Flet + Python",
                    trailing=ft.Container(),
                ),
            ],
            spacing=0,
        ),
        padding=theme.SPACING["lg"],
        **theme.card(radius="md"),
    )

    return ft.Column(
        controls=[
            ft.Container(height=4),
            theme.page_title("设置"),
            ft.Container(height=4),
            theme.page_subtitle("自定义你的应用外观和偏好"),
            ft.Container(height=20),
            appearance_section,
            ft.Container(height=12),
            about_section,
            ft.Container(height=20),
            ft.Container(
                content=ft.Row(
                    controls=[
                        ft.Icon(ft.Icons.AUTO_AWESOME_ROUNDED, size=12, color=theme.COLORS["text_muted"]),
                        theme.text(
                            "Notion Style Design · Inspired by Notion",
                            size=11,
                            color=theme.COLORS["text_muted"],
                        ),
                    ],
                    spacing=6,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                alignment=ft.Alignment.CENTER,
            ),
        ],
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=0,
    )


def _build_settings_row(
    icon: ft.IconValue,
    title: str,
    subtitle: str,
    trailing: ft.Control,
) -> ft.Container:
    return ft.Container(
        content=ft.Row(
            controls=[
                ft.Container(
                    content=ft.Icon(icon, size=16, color=theme.COLORS["text_secondary"]),
                    width=30,
                    height=30,
                    border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                    bgcolor=theme.COLORS["hover"],
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Column(
                    controls=[
                        theme.text(title, size=13, weight=ft.FontWeight.W_400, color=theme.COLORS["text_primary"]),
                        theme.text(subtitle, size=12, color=theme.COLORS["text_muted"]),
                    ],
                    spacing=1,
                    expand=True,
                ),
                trailing,
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=10,
        ),
        padding=ft.Padding(top=8, bottom=8, left=2, right=2),
    )


def _color_dot(color: str) -> ft.Container:
    return ft.Container(
        width=14,
        height=14,
        border_radius=ft.BorderRadius.all(theme.RADIUS["pill"]),
        bgcolor=color,
        border=ft.Border.all(1, theme.COLORS["border_strong"]),
    )
