import os

import flet as ft


class NotionTheme:
    SETTINGS_PATH = os.path.join(os.path.expanduser("~"), ".qzone_history_settings.json")

    FONT_FAMILY = "'Microsoft YaHei', 'Segoe UI Emoji', '微软雅黑', sans-serif"

    COLORS = {
        "text": "#37352f",
        "background": "#f7f6f3",
        "surface": "#ffffff",
        "hover": "#f1f1ef",
        "active": "#e8e7e3",
        "selected": "#e9e9e7",
        "blue": "#2eaadc",
        "blue_bg": "#e3f2fa",
        "red": "#eb5757",
        "red_bg": "#fce4e4",
        "teal": "#0f7b6c",
        "teal_bg": "#e2f3f0",
        "yellow": "#dfab01",
        "yellow_bg": "#fef9ec",
        "orange": "#c25d1c",
        "pink": "#db6a8b",
        "purple": "#a083ff",
        "purple_bg": "#efedfe",
        "border": "rgba(55, 53, 47, 0.09)",
        "border_strong": "#e3e2e0",
        "border_focus": "#2eaadc",
        "text_primary": "#37352f",
        "text_secondary": "#787774",
        "text_muted": "#9b9a97",
        "text_placeholder": "#b4b4b0",
        "success": "#0f7b6c",
        "warning": "#d97706",
        "error": "#eb5757",
        "shadow": "rgba(55, 53, 47, 0.08)",
        "overlay": "rgba(55, 53, 47, 0.04)",
    }

    TYPOGRAPHY = {
        "h1": {"size": 30, "weight": ft.FontWeight.W_500},
        "h2": {"size": 24, "weight": ft.FontWeight.W_500},
        "h3": {"size": 20, "weight": ft.FontWeight.W_500},
        "body": {"size": 15, "weight": ft.FontWeight.W_400},
        "body_medium": {"size": 14, "weight": ft.FontWeight.W_400},
        "small": {"size": 13, "weight": ft.FontWeight.W_400},
        "caption": {"size": 12, "weight": ft.FontWeight.W_400},
        "label": {"size": 11, "weight": ft.FontWeight.W_400},
        "overline": {"size": 10, "weight": ft.FontWeight.W_400},
    }

    RADIUS = {
        "none": 0,
        "xs": 3,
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
        "xxxxl": 48,
    }

    TRANSITION_MS = 150

    def __init__(self, mode: str = "light"):
        self.mode = mode

    def switch_mode(self, mode: str):
        self.mode = mode

    def save_settings(self):
        pass

    def load_settings(self):
        pass

    def _hover_bg(self):
        return self.COLORS["hover"]

    def _active_bg(self):
        return self.COLORS["active"]

    def card(self, radius: str = "md") -> dict:
        return {
            "bgcolor": self.COLORS["surface"],
            "border_radius": self.RADIUS[radius],
            "border": ft.Border.all(1, self.COLORS["border_strong"]),
            "shadow": ft.BoxShadow(
                spread_radius=0,
                blur_radius=1,
                color=self.COLORS["shadow"],
                offset=ft.Offset(0, 1),
            ),
        }

    def block_card(self) -> dict:
        return {
            "bgcolor": self.COLORS["surface"],
            "border_radius": self.RADIUS["md"],
            "border": ft.Border.all(1, self.COLORS["border_strong"]),
            "shadow": ft.BoxShadow(
                spread_radius=0,
                blur_radius=1,
                color=self.COLORS["shadow"],
                offset=ft.Offset(0, 1),
            ),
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
            "padding": ft.Padding(top=12, bottom=12, left=10, right=10),
        }

    def content_area(self) -> dict:
        return {
            "bgcolor": self.COLORS["background"],
            "border_radius": 0,
            "padding": ft.Padding(left=40, top=32, right=40, bottom=32),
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
                padding=ft.Padding(left=16, right=16, top=8, bottom=8),
                elevation=0,
                animation_duration=self.TRANSITION_MS,
                text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_400),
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
                padding=ft.Padding(left=16, right=16, top=8, bottom=8),
                elevation=0,
                animation_duration=self.TRANSITION_MS,
                text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_400),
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
                padding=ft.Padding(left=10, right=10, top=6, bottom=6),
                elevation=0,
                animation_duration=self.TRANSITION_MS,
                text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_400),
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
                padding=ft.Padding(left=10, right=10, top=6, bottom=6),
                elevation=0,
                animation_duration=self.TRANSITION_MS,
                text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_400),
            ),
        }

    def icon_button(self) -> dict:
        return {
            "style": ft.ButtonStyle(
                bgcolor={
                    ft.ControlState.DEFAULT: ft.Colors.with_opacity(0.0, self.COLORS["surface"]),
                    ft.ControlState.HOVERED: self._hover_bg(),
                },
                shape=ft.RoundedRectangleBorder(radius=self.RADIUS["sm"]),
                padding=8,
                elevation=0,
                animation_duration=self.TRANSITION_MS,
            ),
        }

    def sidebar_item(self, is_active: bool = False) -> dict:
        if is_active:
            return {
                "style": ft.ButtonStyle(
                    bgcolor={
                        ft.ControlState.DEFAULT: self.COLORS["selected"],
                        ft.ControlState.HOVERED: self._active_bg(),
                    },
                    color={ft.ControlState.DEFAULT: self.COLORS["text_primary"]},
                    shape=ft.RoundedRectangleBorder(radius=self.RADIUS["sm"]),
                    padding=ft.Padding(left=10, right=10, top=7, bottom=7),
                    elevation=0,
                    animation_duration=self.TRANSITION_MS,
                    text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_400),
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
                shape=ft.RoundedRectangleBorder(radius=self.RADIUS["sm"]),
                padding=ft.Padding(left=10, right=10, top=7, bottom=7),
                elevation=0,
                animation_duration=self.TRANSITION_MS,
                text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_400),
            ),
        }

    def glass_input(self) -> dict:
        return {
            "border_radius": self.RADIUS["sm"],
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
            "content_padding": ft.Padding(left=12, right=12, top=12, bottom=12),
        }

    def divider(self) -> ft.Divider:
        return ft.Divider(height=1, color=self.COLORS["border_strong"], thickness=0.5)

    def badge(self, text: str, color: str | None = None) -> ft.Container:
        c = color or self.COLORS["blue"]
        return ft.Container(
            content=self.text(text, size=11, weight=ft.FontWeight.W_400, color=c),
            padding=ft.Padding(left=6, right=6, top=2, bottom=2),
            border_radius=self.RADIUS["xs"],
            bgcolor=ft.Colors.with_opacity(0.08, c),
        )

    def callout(self, text: str, icon=None, color: str | None = None, variant: str = "default") -> ft.Container:
        c = color or self.COLORS["blue"]
        bg_map = {
            "default": ft.Colors.with_opacity(0.04, c),
            "light": self.COLORS["background"],
        }
        controls: list[ft.Control] = []
        if icon:
            controls.append(ft.Icon(icon, size=16, color=c))
        controls.append(self.text(text, size=13, weight=ft.FontWeight.W_400, color=self.COLORS["text_primary"], selectable=True))
        return ft.Container(
            content=ft.Row(
                controls=controls,
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding(left=12, right=12, top=10, bottom=10),
            border_radius=self.RADIUS["sm"],
            border=ft.Border.all(1, ft.Colors.with_opacity(0.12, c)) if variant == "light" else ft.Border.all(0, ft.Colors.TRANSPARENT),
            bgcolor=bg_map.get(variant, bg_map["default"]),
        )

    def page_title(self, text: str) -> ft.Text:
        return self.text(text, size=28, weight=ft.FontWeight.W_500, color=self.COLORS["text_primary"])

    def page_subtitle(self, text: str) -> ft.Text:
        return self.text(text, size=14, color=self.COLORS["text_secondary"], weight=ft.FontWeight.W_400)

    def section_title(self, text: str) -> ft.Text:
        return self.text(text, size=13, weight=ft.FontWeight.W_400, color=self.COLORS["text_muted"])

    def empty_state(self, icon, title: str, subtitle: str = "") -> ft.Column:
        controls = [
            ft.Container(height=32),
            ft.Container(
                content=ft.Icon(icon, size=28, color=self.COLORS["text_muted"]),
                width=56,
                height=56,
                border_radius=self.RADIUS["md"],
                bgcolor=self.COLORS["hover"],
                alignment=ft.Alignment.CENTER,
            ),
            ft.Container(height=12),
            self.text(title, size=15, weight=ft.FontWeight.W_400, color=self.COLORS["text_primary"]),
        ]
        if subtitle:
            controls.extend([
                ft.Container(height=4),
                self.text(subtitle, size=13, color=self.COLORS["text_secondary"], weight=ft.FontWeight.W_400, text_align=ft.TextAlign.CENTER),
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
                ft.Container(height=32),
                ft.Container(
                    content=ft.Icon(ft.Icons.ERROR_OUTLINE_ROUNDED, size=24, color=self.COLORS["error"]),
                    width=48,
                    height=48,
                    border_radius=self.RADIUS["md"],
                    bgcolor=self.COLORS["red_bg"],
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Container(height=12),
                self.text(title, size=15, weight=ft.FontWeight.W_400, color=self.COLORS["text_primary"]),
                ft.Container(height=6),
                ft.Container(
                    content=self.text(error_msg, size=12, color=self.COLORS["error"], selectable=True),
                    padding=self.SPACING["md"],
                    border_radius=self.RADIUS["sm"],
                    bgcolor=self.COLORS["red_bg"],
                ),
                ft.Container(height=8),
                self.text("请查看日志文件获取详细信息", size=12, color=self.COLORS["text_secondary"]),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
        )

    def flet_theme(self) -> ft.Theme:
        return ft.Theme(
            font_family=self.FONT_FAMILY,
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
                thumb_color=ft.Colors.with_opacity(0.2, "#9b9a97"),
                thumb_visibility=False,
                radius=self.RADIUS["pill"],
                thickness=4,
            ),
        )

    def ios_style_switch(self, value: bool, on_change) -> ft.Switch:
        return ft.Switch(
            value=value,
            active_color=self.COLORS["blue"],
            active_track_color=ft.Colors.with_opacity(0.25, self.COLORS["blue"]),
            inactive_track_color=ft.Colors.with_opacity(0.12, self.COLORS["text_muted"]),
            on_change=on_change,
        )

    def text(self, value: str, size: int = 14, color: str | None = None, weight=None, **kwargs) -> ft.Text:
        return ft.Text(
            value,
            size=size,
            color=color or self.COLORS["text_primary"],
            font_family=self.FONT_FAMILY,
            weight=weight or ft.FontWeight.W_400,
            **kwargs
        )


theme = NotionTheme(mode="light")
theme.load_settings()
