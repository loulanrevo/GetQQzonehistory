import os

import flet as ft


class NotionTheme:
    SETTINGS_PATH = os.path.join(os.path.expanduser("~"), ".qzone_history_settings.json")

    FONT_FAMILY = "Microsoft YaHei"
    # emoji 回退字体：主字体找不到 emoji 字形时按顺序回退
    FONT_FAMILY_FALLBACKS = [
        "Segoe UI Emoji",      # Windows
        "Apple Color Emoji",   # macOS
        "Noto Color Emoji",    # Linux / Android
        "Segoe UI Symbol",     # Windows 旧符号
    ]

    # 暖色系统一风格（参考 warm-dashboard.tsx）
    # 设计原则：teal 为唯一主强调色，所有交互态（焦点/选中/激活）统一对齐 teal
    COLORS = {
        "text": "#37352f",
        "background": "#faf8f5",
        "surface": "#ffffff",
        "hover": "#f4f0ea",
        "active": "#efeae3",
        "selected": "#e8f2f1",
        # 主强调色（统一）：所有按钮、焦点、选中、进度、链接均使用 teal
        "blue": "#4a9d9a",          # 保留键名兼容旧代码，值对齐 teal
        "blue_bg": "#e8f2f1",        # 对齐 teal_bg
        "red": "#eb5757",
        "red_bg": "#fce4e4",
        "teal": "#4a9d9a",
        "teal_hover": "#3f8785",
        "teal_bg": "#e8f2f1",
        # 暖色辅助色板（用于数据可视化分类）
        "yellow": "#e8b86d",
        "yellow_bg": "#fdf6ea",
        "orange": "#c17767",
        "coral": "#c17767",
        "coral_bg": "#f7ece9",
        "sage": "#6b8e8e",
        "sage_bg": "#eef2f1",
        "gold": "#e8b86d",
        "gold_bg": "#fdf6ea",
        "pink": "#db6a8b",
        "purple": "#a083ff",
        "purple_bg": "#efedfe",
        "border": "rgba(55, 53, 47, 0.08)",
        "border_strong": "#efeae3",
        "border_focus": "#4a9d9a",
        "text_primary": "#37352f",
        "text_secondary": "#5c5a55",
        "text_muted": "#9b9a97",
        "text_placeholder": "#b4b4b0",
        "success": "#4a9d9a",
        "warning": "#d97706",
        "error": "#c17767",
        "shadow": "rgba(55, 53, 47, 0.06)",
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
        "xl": 12,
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

    def card_shadow(self):
        """卡片柔和阴影：暖色基调，低对比，仅提供轻微浮起感。"""
        return ft.BoxShadow(
            blur_radius=10,
            spread_radius=0,
            color=self.COLORS["shadow"],
            offset=ft.Offset(0, 1),
        )

    def card(self, radius: str = "md") -> dict:
        return {
            "bgcolor": self.COLORS["surface"],
            "border_radius": self.RADIUS[radius],
            "border": ft.Border.all(1, self.COLORS["border_strong"]),
            "shadow": self.card_shadow(),
        }

    def block_card(self) -> dict:
        return {
            "bgcolor": self.COLORS["surface"],
            "border_radius": self.RADIUS["md"],
            "border": ft.Border.all(1, self.COLORS["border_strong"]),
            "shadow": self.card_shadow(),
        }

    def sidebar_container(self) -> dict:
        return {
            "bgcolor": self.COLORS["surface"],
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
                    ft.ControlState.DEFAULT: self.COLORS["teal"],
                    ft.ControlState.HOVERED: "#3f8785",
                    ft.ControlState.PRESSED: "#357371",
                },
                color={ft.ControlState.DEFAULT: "#FFFFFF"},
                shape=ft.RoundedRectangleBorder(radius=self.RADIUS["md"]),
                padding=ft.Padding(left=16, right=16, top=8, bottom=8),
                elevation=0,
                animation_duration=self.TRANSITION_MS,
                text_style=ft.TextStyle(
                    size=13,
                    weight=ft.FontWeight.W_500,
                    font_family=self.FONT_FAMILY,
                    font_family_fallback=self.FONT_FAMILY_FALLBACKS,
                ),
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
                text_style=ft.TextStyle(
                    size=13,
                    weight=ft.FontWeight.W_400,
                    font_family=self.FONT_FAMILY,
                    font_family_fallback=self.FONT_FAMILY_FALLBACKS,
                ),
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
                text_style=ft.TextStyle(
                    size=13,
                    weight=ft.FontWeight.W_400,
                    font_family=self.FONT_FAMILY,
                    font_family_fallback=self.FONT_FAMILY_FALLBACKS,
                ),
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
                text_style=ft.TextStyle(
                    size=13,
                    weight=ft.FontWeight.W_400,
                    font_family=self.FONT_FAMILY,
                    font_family_fallback=self.FONT_FAMILY_FALLBACKS,
                ),
            ),
        }

    def icon_button(self) -> dict:
        """图标按钮：透明背景，悬停时浅暖灰背景，无边框无阴影。"""
        return {
            "style": ft.ButtonStyle(
                bgcolor={
                    ft.ControlState.DEFAULT: ft.Colors.TRANSPARENT,
                    ft.ControlState.HOVERED: self._hover_bg(),
                },
                shape=ft.RoundedRectangleBorder(radius=self.RADIUS["sm"]),
                padding=4,
                elevation=0,
                animation_duration=self.TRANSITION_MS,
            ),
        }

    def sidebar_item(self, is_active: bool = False) -> dict:
        """侧边栏项：无边框，激活态用 teal 软背景 + teal 文字，悬停用浅暖灰背景。"""
        if is_active:
            bgcolor = {
                ft.ControlState.DEFAULT: self.COLORS["teal_bg"],
                ft.ControlState.HOVERED: "#dfeceb",
                ft.ControlState.PRESSED: "#d4e6e5",
            }
            color = {
                ft.ControlState.DEFAULT: self.COLORS["teal"],
                ft.ControlState.HOVERED: self.COLORS["teal"],
            }
        else:
            bgcolor = {
                ft.ControlState.DEFAULT: ft.Colors.with_opacity(0.0, self.COLORS["surface"]),
                ft.ControlState.HOVERED: self._hover_bg(),
            }
            color = {
                ft.ControlState.DEFAULT: self.COLORS["text_secondary"],
                ft.ControlState.HOVERED: self.COLORS["text_primary"],
            }
        return {
            "style": ft.ButtonStyle(
                bgcolor=bgcolor,
                color=color,
                shape=ft.RoundedRectangleBorder(radius=self.RADIUS["md"]),
                padding=ft.Padding(left=10, right=10, top=7, bottom=7),
                elevation=0,
                animation_duration=self.TRANSITION_MS,
                text_style=ft.TextStyle(
                    size=13,
                    weight=ft.FontWeight.W_500 if is_active else ft.FontWeight.W_400,
                    font_family=self.FONT_FAMILY,
                    font_family_fallback=self.FONT_FAMILY_FALLBACKS,
                ),
            ),
        }

    def glass_input(self) -> dict:
        return {
            "border_radius": self.RADIUS["sm"],
            "border_color": self.COLORS["border_strong"],
            "focused_border_color": self.COLORS["teal"],
            "text_size": 14,
            "bgcolor": self.COLORS["surface"],
            "cursor_color": self.COLORS["teal"],
            "selection_color": ft.Colors.with_opacity(0.15, self.COLORS["teal"]),
            "color": self.COLORS["text_primary"],
            "hint_style": ft.TextStyle(
                size=14,
                color=self.COLORS["text_placeholder"],
                font_family=self.FONT_FAMILY,
                font_family_fallback=self.FONT_FAMILY_FALLBACKS,
            ),
            "text_style": ft.TextStyle(
                size=14,
                font_family=self.FONT_FAMILY,
                font_family_fallback=self.FONT_FAMILY_FALLBACKS,
            ),
            "label_style": ft.TextStyle(
                size=12,
                color=self.COLORS["text_muted"],
                font_family=self.FONT_FAMILY,
                font_family_fallback=self.FONT_FAMILY_FALLBACKS,
            ),
            "content_padding": ft.Padding(left=12, right=12, top=12, bottom=12),
        }

    def divider(self) -> ft.Divider:
        return ft.Divider(height=1, color=self.COLORS["border_strong"], thickness=0.5)

    def badge(self, text: str, color: str | None = None) -> ft.Container:
        c = color or self.COLORS["teal"]
        return ft.Container(
            content=self.text(text, size=11, weight=ft.FontWeight.W_400, color=c),
            padding=ft.Padding(left=6, right=6, top=2, bottom=2),
            border_radius=self.RADIUS["xs"],
            bgcolor=ft.Colors.with_opacity(0.08, c),
        )

    def callout(self, text: str, icon=None, color: str | None = None, variant: str = "default") -> ft.Container:
        c = color or self.COLORS["teal"]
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
        # 为所有主题文字样式注入 emoji 回退
        fallback_text_style = ft.TextStyle(
            font_family=self.FONT_FAMILY,
            font_family_fallback=self.FONT_FAMILY_FALLBACKS,
        )
        return ft.Theme(
            font_family=self.FONT_FAMILY,
            text_theme=ft.TextTheme(
                display_large=fallback_text_style,
                display_medium=fallback_text_style,
                display_small=fallback_text_style,
                headline_large=fallback_text_style,
                headline_medium=fallback_text_style,
                headline_small=fallback_text_style,
                title_large=fallback_text_style,
                title_medium=fallback_text_style,
                title_small=fallback_text_style,
                body_large=fallback_text_style,
                body_medium=fallback_text_style,
                body_small=fallback_text_style,
                label_large=fallback_text_style,
                label_medium=fallback_text_style,
                label_small=fallback_text_style,
            ),
            color_scheme_seed=self.COLORS["teal"],
            color_scheme=ft.ColorScheme(
                primary=self.COLORS["teal"],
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
            active_color=self.COLORS["teal"],
            active_track_color=ft.Colors.with_opacity(0.25, self.COLORS["teal"]),
            inactive_track_color=ft.Colors.with_opacity(0.12, self.COLORS["text_muted"]),
            on_change=on_change,
        )

    def text(self, value: str, size: int = 14, color: str | None = None, weight=None, **kwargs) -> ft.Text:
        return ft.Text(
            value,
            size=size,
            color=color or self.COLORS["text_primary"],
            font_family=self.FONT_FAMILY,
            font_family_fallback=self.FONT_FAMILY_FALLBACKS,
            weight=weight or ft.FontWeight.W_400,
            **kwargs
        )


theme = NotionTheme(mode="light")
theme.load_settings()
