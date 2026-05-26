from __future__ import annotations

import flet as ft

from app.ui.theme import theme


def create_settings_page(page: ft.Page, on_toggle_theme) -> ft.Column:
    appearance_section = ft.Container(
        content=ft.Column(
            controls=[
                ft.Text(
                    "外观",
                    size=12,
                    weight=ft.FontWeight.W_600,
                    color=theme.COLORS["text_muted"],
                ),
                ft.Container(height=10),
                _build_settings_row(
                    icon=ft.Icons.DARK_MODE_ROUNDED,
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
                                _color_dot(theme.COLORS["text"]),
                                _color_dot(theme.COLORS["blue"]),
                                _color_dot(theme.COLORS["purple"]),
                            ],
                            spacing=6,
                        ),
                    ),
                ),
            ],
            spacing=0,
        ),
        padding=theme.SPACING["xl"],
        **theme.card(radius="lg"),
    )

    about_section = ft.Container(
        content=ft.Column(
            controls=[
                ft.Text(
                    "关于",
                    size=12,
                    weight=ft.FontWeight.W_600,
                    color=theme.COLORS["text_muted"],
                ),
                ft.Container(height=10),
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
        padding=theme.SPACING["xl"],
        **theme.card(radius="lg"),
    )

    return ft.Column(
        controls=[
            ft.Container(height=8),
            theme.page_title("设置"),
            ft.Container(height=4),
            theme.page_subtitle("自定义你的应用外观和偏好"),
            ft.Container(height=24),
            appearance_section,
            ft.Container(height=16),
            about_section,
            ft.Container(height=24),
            ft.Container(
                content=ft.Row(
                    controls=[
                        ft.Icon(ft.Icons.AUTO_AWESOME_ROUNDED, size=14, color=theme.COLORS["text_muted"]),
                        ft.Text(
                            "Notion Style Design · Inspired by Notion",
                            size=11,
                            color=theme.COLORS["text_muted"],
                        ),
                    ],
                    spacing=7,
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
                    content=ft.Icon(icon, size=18, color=theme.COLORS["text"]),
                    width=34,
                    height=34,
                    border_radius=ft.border_radius.all(theme.RADIUS["sm"]),
                    bgcolor=theme.COLORS["hover"],
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Column(
                    controls=[
                        ft.Text(title, size=14, weight=ft.FontWeight.W_500, color=theme.COLORS["text_primary"]),
                        ft.Text(subtitle, size=12, color=theme.COLORS["text_secondary"]),
                    ],
                    spacing=2,
                    expand=True,
                ),
                trailing,
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=12,
        ),
        padding=ft.Padding(top=10, bottom=10, left=4, right=4),
    )


def _color_dot(color: str) -> ft.Container:
    return ft.Container(
        width=18,
        height=18,
        border_radius=ft.border_radius.all(theme.RADIUS["pill"]),
        bgcolor=color,
        border=ft.Border.all(1, theme.COLORS["border_strong"]),
    )
