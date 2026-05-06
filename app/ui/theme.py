from __future__ import annotations

import flet as ft


class Theme:
    COLORS = {
        "background": "#F2F2F7",
        "surface": "#FFFFFF",
        "primary": "#007AFF",
        "primary_light": "#5AC8FA",
        "secondary": "#5856D6",
        "success": "#34C759",
        "warning": "#FF9500",
        "error": "#FF3B30",
        "text_primary": "#1C1C1E",
        "text_secondary": "#8E8E93",
        "text_tertiary": "#AEAEB2",
        "border": "#C6C6C8",
        "divider": "#E5E5EA",
        "sidebar_bg": "#FFFFFF",
        "card_shadow": "#00000014",
    }

    BORDER_RADIUS = {
        "small": 8,
        "medium": 12,
        "large": 16,
        "xlarge": 20,
        "full": 100,
    }

    SPACING = {
        "xs": 4,
        "sm": 8,
        "md": 16,
        "lg": 24,
        "xl": 32,
        "xxl": 48,
    }

    SHADOW = {
        "light": ft.BoxShadow(
            spread_radius=0,
            blur_radius=10,
            color=ft.Colors.with_opacity(0.05, "#000000"),
            offset=ft.Offset(0, 2),
        ),
        "medium": ft.BoxShadow(
            spread_radius=0,
            blur_radius=20,
            color=ft.Colors.with_opacity(0.08, "#000000"),
            offset=ft.Offset(0, 4),
        ),
        "heavy": ft.BoxShadow(
            spread_radius=0,
            blur_radius=30,
            color=ft.Colors.with_opacity(0.12, "#000000"),
            offset=ft.Offset(0, 8),
        ),
    }

    @staticmethod
    def get_card_style() -> dict:
        return {
            "bgcolor": Theme.COLORS["surface"],
            "border_radius": Theme.BORDER_RADIUS["large"],
            "padding": Theme.SPACING["lg"],
            "shadow": Theme.SHADOW["light"],
        }

    @staticmethod
    def get_primary_button_style() -> dict:
        return {
            "bgcolor": Theme.COLORS["primary"],
            "color": Theme.COLORS["surface"],
            "style": ft.ButtonStyle(
                bgcolor={ft.ControlState.HOVERED: Theme.COLORS["primary_light"]},
                shape=ft.RoundedRectangleBorder(radius=Theme.BORDER_RADIUS["medium"]),
                padding=ft.Padding(left=20, right=20, top=12, bottom=12),
            ),
        }

    @staticmethod
    def get_secondary_button_style() -> dict:
        return {
            "bgcolor": Theme.COLORS["surface"],
            "color": Theme.COLORS["primary"],
            "style": ft.ButtonStyle(
                side=ft.BorderSide(1, Theme.COLORS["primary"]),
                shape=ft.RoundedRectangleBorder(radius=Theme.BORDER_RADIUS["medium"]),
                padding=ft.Padding(left=20, right=20, top=12, bottom=12),
            ),
        }

    @staticmethod
    def get_text_button_style() -> dict:
        return {
            "style": ft.ButtonStyle(
                color={ft.ControlState.DEFAULT: Theme.COLORS["primary"]},
                shape=ft.RoundedRectangleBorder(radius=Theme.BORDER_RADIUS["medium"]),
                padding=ft.Padding(left=16, right=16, top=8, bottom=8),
            ),
        }

    @staticmethod
    def get_sidebar_item_style(is_active: bool = False) -> dict:
        base = {
            "style": ft.ButtonStyle(
                bgcolor={
                    ft.ControlState.HOVERED: ft.Colors.with_opacity(0.05, Theme.COLORS["primary"]),
                    ft.ControlState.DEFAULT: (
                        ft.Colors.with_opacity(0.1, Theme.COLORS["primary"]) if is_active else None
                    ),
                },
                shape=ft.RoundedRectangleBorder(radius=Theme.BORDER_RADIUS["medium"]),
                padding=ft.Padding(left=16, right=16, top=12, bottom=12),
                text_style=ft.TextStyle(
                    size=14,
                    weight=ft.FontWeight.W_500 if is_active else ft.FontWeight.W_400,
                    color=(
                        Theme.COLORS["primary"]
                        if is_active
                        else Theme.COLORS["text_primary"]
                    ),
                ),
            ),
        }
        return base


theme = Theme()
