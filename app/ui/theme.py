import os

import flet as ft


class NotionTheme:
    """Notion Style Design System — 精确对齐 Notion 设计语言"""

    SETTINGS_PATH = os.path.join(os.path.expanduser("~"), ".qzone_history_settings.json")

    COLORS = {
        "text": "#37352f",
        "background": "#f7f6f3",
        "surface": "#ffffff",
        "hover": "#efedea",
        "active": "#e3e1db",
        "blue": "#2eaadc",
        "red": "#eb5757",
        "teal": "#0f7b6c",
        "yellow": "#dfab01",
        "orange": "#c25d1c",
        "pink": "#db6a8b",
        "purple": "#a083ff",
        "border": "rgba(55, 53, 47, 0.09)",
        "border_strong": "#e3e2e0",
        "text_primary": "#37352f",
        "text_secondary": "#787774",
        "text_muted": "#9b9a97",
        "text_placeholder": "#9b9a97",
        "success": "#0f7b6c",
        "warning": "#d97706",
        "error": "#eb5757",
    }

    TYPOGRAPHY = {
        "h1": {"size": 30, "weight": ft.FontWeight.W_700},
        "h2": {"size": 24, "weight": ft.FontWeight.W_600},
        "h3": {"size": 20, "weight": ft.FontWeight.W_600},
        "body": {"size": 15, "weight": ft.FontWeight.W_400},
        "small": {"size": 13, "weight": ft.FontWeight.W_400},
        "caption": {"size": 12, "weight": ft.FontWeight.W_400},
        "label": {"size": 11, "weight": ft.FontWeight.W_500},
    }

    RADIUS = {
        "none": 0,
        "sm": 4,
        "md": 6,
        "lg": 8,
        "pill": 100,
    }

    SPACING = {
        "xxs": 2,
        "xs": 4,
        "sm": 8,
        "md": 12,
        "lg": 16,
        "xl": 20,
        "xxl": 24,
        "xxxl": 32,
    }

    TRANSITION_MS = 150

    def __init__(self, mode: str = "light"):
        self.mode = mode

    def switch_mode(self, mode: str):
        pass

    def save_settings(self):
        pass

    def load_settings(self):
        pass

    def _hover_bg(self):
        return self.COLORS["hover"]

    def _active_bg(self):
        return self.COLORS["active"]

    def card(self, radius: str = "lg") -> dict:
        return {
            "bgcolor": self.COLORS["surface"],
            "border_radius": self.RADIUS[radius],
            "border": ft.Border.all(1, self.COLORS["border_strong"]),
        }

    def block_card(self) -> dict:
        return {
            "bgcolor": self.COLORS["surface"],
            "border_radius": self.RADIUS["lg"],
            "border": ft.Border.all(1, self.COLORS["border_strong"]),
        }

    def sidebar_container(self) -> dict:
        return {
            "bgcolor": self.COLORS["background"],
            "border_radius": 0,
            "border": ft.Border(
                top=ft.BorderSide(0, ft.Colors.TRANSPARENT),
                left=ft.BorderSide(0, ft.Colors.TRANSPARENT),
                right=ft.BorderSide(1, self.COLORS["border_strong"]),
                bottom=ft.BorderSide(0, ft.Colors.TRANSPARENT),
            ),
            "padding": ft.Padding(top=16, bottom=16, left=14, right=14),
        }

    def content_area(self) -> dict:
        return {
            "bgcolor": self.COLORS["background"],
            "border_radius": 0,
            "padding": ft.Padding(left=32, top=28, right=32, bottom=28),
        }

    def button_primary(self) -> dict:
        return {
            "style": ft.ButtonStyle(
                bgcolor={
                    ft.ControlState.DEFAULT: self.COLORS["text"],
                    ft.ControlState.HOVERED: "#2d2b27",
                    ft.ControlState.PRESSED: "#1f1e1b",
                },
                color={ft.ControlState.DEFAULT: "#FFFFFF"},
                shape=ft.RoundedRectangleBorder(radius=self.RADIUS["md"]),
                padding=ft.Padding(left=20, right=20, top=10, bottom=10),
                elevation=0,
                animation_duration=self.TRANSITION_MS,
                text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_500),
            ),
        }

    def button_secondary(self) -> dict:
        return {
            "style": ft.ButtonStyle(
                bgcolor={
                    ft.ControlState.DEFAULT: self.COLORS["surface"],
                    ft.ControlState.HOVERED: self._hover_bg(),
                    ft.ControlState.PRESSED: self._active_bg(),
                },
                color={
                    ft.ControlState.DEFAULT: self.COLORS["text_primary"],
                    ft.ControlState.HOVERED: self.COLORS["text_primary"],
                },
                shape=ft.RoundedRectangleBorder(radius=self.RADIUS["md"]),
                padding=ft.Padding(left=20, right=20, top=10, bottom=10),
                elevation=0,
                animation_duration=self.TRANSITION_MS,
                text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_500),
                side=ft.BorderSide(1, self.COLORS["border_strong"]),
            ),
        }

    def button_ghost(self) -> dict:
        return {
            "style": ft.ButtonStyle(
                bgcolor={
                    ft.ControlState.DEFAULT: ft.Colors.with_opacity(0.0, self.COLORS["surface"]),
                    ft.ControlState.HOVERED: self._hover_bg(),
                },
                color={
                    ft.ControlState.DEFAULT: self.COLORS["text_secondary"],
                    ft.ControlState.HOVERED: self.COLORS["text_primary"],
                },
                shape=ft.RoundedRectangleBorder(radius=self.RADIUS["md"]),
                padding=ft.Padding(left=12, right=12, top=8, bottom=8),
                elevation=0,
                animation_duration=self.TRANSITION_MS,
                text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_500),
            ),
        }

    def button_danger(self) -> dict:
        return {
            "style": ft.ButtonStyle(
                bgcolor={
                    ft.ControlState.DEFAULT: ft.Colors.with_opacity(0.0, self.COLORS["surface"]),
                    ft.ControlState.HOVERED: ft.Colors.with_opacity(0.06, self.COLORS["red"]),
                },
                color={ft.ControlState.DEFAULT: self.COLORS["red"]},
                shape=ft.RoundedRectangleBorder(radius=self.RADIUS["md"]),
                padding=ft.Padding(left=12, right=12, top=8, bottom=8),
                elevation=0,
                animation_duration=self.TRANSITION_MS,
                text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_500),
            ),
        }

    def icon_button(self) -> dict:
        return {
            "style": ft.ButtonStyle(
                bgcolor={
                    ft.ControlState.DEFAULT: ft.Colors.with_opacity(0.0, self.COLORS["surface"]),
                    ft.ControlState.HOVERED: self._hover_bg(),
                },
                shape=ft.RoundedRectangleBorder(radius=self.RADIUS["md"]),
                padding=10,
                elevation=0,
                animation_duration=self.TRANSITION_MS,
            ),
        }

    def sidebar_item(self, is_active: bool = False) -> dict:
        if is_active:
            return {
                "style": ft.ButtonStyle(
                    bgcolor={
                        ft.ControlState.DEFAULT: self._hover_bg(),
                        ft.ControlState.HOVERED: self._active_bg(),
                    },
                    color={ft.ControlState.DEFAULT: self.COLORS["text_primary"]},
                    shape=ft.RoundedRectangleBorder(radius=self.RADIUS["md"]),
                    padding=ft.Padding(left=12, right=12, top=9, bottom=9),
                    elevation=0,
                    animation_duration=self.TRANSITION_MS,
                    text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_500),
                ),
            }
        return {
            "style": ft.ButtonStyle(
                bgcolor={
                    ft.ControlState.DEFAULT: ft.Colors.with_opacity(0.0, self.COLORS["surface"]),
                    ft.ControlState.HOVERED: self._hover_bg(),
                },
                color={
                    ft.ControlState.DEFAULT: self.COLORS["text_secondary"],
                    ft.ControlState.HOVERED: self.COLORS["text_primary"],
                },
                shape=ft.RoundedRectangleBorder(radius=self.RADIUS["md"]),
                padding=ft.Padding(left=12, right=12, top=9, bottom=9),
                elevation=0,
                animation_duration=self.TRANSITION_MS,
                text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_400),
            ),
        }

    def glass_input(self) -> dict:
        return {
            "border_radius": self.RADIUS["md"],
            "border_color": self.COLORS["border_strong"],
            "focused_border_color": self.COLORS["blue"],
            "text_size": 14,
            "bgcolor": self.COLORS["surface"],
            "cursor_color": self.COLORS["blue"],
            "selection_color": ft.Colors.with_opacity(0.15, self.COLORS["blue"]),
            "color": self.COLORS["text_primary"],
            "hint_style": ft.TextStyle(size=14, color=self.COLORS["text_placeholder"]),
            "text_style": ft.TextStyle(size=14),
            "label_style": ft.TextStyle(size=12, color=self.COLORS["text_muted"]),
            "content_padding": ft.Padding(left=14, right=14, top=14, bottom=14),
        }

    def divider(self) -> ft.Divider:
        return ft.Divider(height=1, color=self.COLORS["border_strong"])

    def badge(self, text: str, color: str = None) -> ft.Container:
        c = color or self.COLORS["blue"]
        return ft.Container(
            content=ft.Text(text, size=11, weight=ft.FontWeight.W_500, color=c),
            padding=ft.Padding(left=8, right=8, top=3, bottom=3),
            border_radius=self.RADIUS["sm"],
            bgcolor=ft.Colors.with_opacity(0.10, c),
        )

    def callout(self, text: str, icon=None, color: str = None, variant: str = "default") -> ft.Container:
        c = color or self.COLORS["blue"]
        bg_map = {
            "default": ft.Colors.with_opacity(0.06, c),
            "light": self.COLORS["background"],
        }
        controls: list[ft.Control] = []
        if icon:
            controls.append(ft.Icon(icon, size=18, color=c))
        controls.append(ft.Text(text, size=14, weight=ft.FontWeight.W_400, color=self.COLORS["text_primary"], selectable=True))
        return ft.Container(
            content=ft.Row(
                controls=controls,
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding(left=16, right=16, top=12, bottom=12),
            border_radius=self.RADIUS["lg"],
            border=ft.Border.all(1, ft.Colors.with_opacity(0.15, c)) if variant == "light" else ft.Border.all(0, ft.Colors.TRANSPARENT),
            bgcolor=bg_map.get(variant, bg_map["default"]),
        )

    def page_title(self, text: str) -> ft.Text:
        return ft.Text(text, size=26, weight=ft.FontWeight.W_700, color=self.COLORS["text_primary"])

    def page_subtitle(self, text: str) -> ft.Text:
        return ft.Text(text, size=14, color=self.COLORS["text_secondary"], weight=ft.FontWeight.W_400)

    def section_title(self, text: str) -> ft.Text:
        return ft.Text(text, size=15, weight=ft.FontWeight.W_600, color=self.COLORS["text_primary"])

    def empty_state(self, icon, title: str, subtitle: str = "") -> ft.Column:
        controls = [
            ft.Container(height=48),
            ft.Container(
                content=ft.Icon(icon, size=36, color=self.COLORS["text_muted"]),
                width=72,
                height=72,
                border_radius=self.RADIUS["lg"],
                bgcolor=self.COLORS["hover"],
                alignment=ft.Alignment.CENTER,
            ),
            ft.Container(height=16),
            ft.Text(title, size=16, weight=ft.FontWeight.W_600, color=self.COLORS["text_primary"]),
        ]
        if subtitle:
            controls.extend([
                ft.Container(height=6),
                ft.Text(subtitle, size=13, color=self.COLORS["text_secondary"], weight=ft.FontWeight.W_400),
            ])
        return ft.Column(
            controls=controls,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
        )

    def error_state(self, title: str, error_msg: str) -> ft.Column:
        return ft.Column(
            controls=[
                ft.Container(height=48),
                ft.Container(
                    content=ft.Icon(ft.Icons.ERROR_OUTLINE_ROUNDED, size=32, color=self.COLORS["text_muted"]),
                    width=64,
                    height=64,
                    border_radius=self.RADIUS["lg"],
                    bgcolor=self.COLORS["hover"],
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Container(height=16),
                ft.Text(title, size=17, weight=ft.FontWeight.W_600, color=self.COLORS["text_primary"]),
                ft.Container(height=8),
                ft.Container(
                    content=ft.Text(error_msg, size=13, color=self.COLORS["error"], selectable=True),
                    padding=self.SPACING["md"],
                    border_radius=self.RADIUS["lg"],
                    bgcolor=self.COLORS["background"],
                ),
                ft.Container(height=12),
                ft.Text("请查看日志文件获取详细信息", size=13, color=self.COLORS["text_secondary"]),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
        )

    def flet_theme(self) -> ft.Theme:
        return ft.Theme(
            font_family="-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Microsoft YaHei', sans-serif",
            color_scheme_seed=self.COLORS["text"],
            color_scheme=ft.ColorScheme(
                primary=self.COLORS["text"],
                on_primary="#FFFFFF",
                secondary=self.COLORS["text_muted"],
                surface=self.COLORS["surface"],
                on_surface=self.COLORS["text_primary"],
                error=self.COLORS["error"],
                surface_container_highest=self.COLORS["background"],
            ),
            scrollbar_theme=ft.ScrollbarTheme(
                thumb_color=ft.Colors.with_opacity(0.25, "#9b9a97"),
                thumb_visibility=False,
                radius=self.RADIUS["pill"],
                thickness=5,
            ),
        )

    def ios_style_switch(self, value: bool, on_change) -> ft.Switch:
        return ft.Switch(
            value=value,
            active_color=self.COLORS["blue"],
            active_track_color=ft.Colors.with_opacity(0.25, self.COLORS["blue"]),
            inactive_track_color=ft.Colors.with_opacity(0.15, self.COLORS["text_muted"]),
            on_change=on_change,
        )


theme = NotionTheme(mode="light")
theme.load_settings()
