from __future__ import annotations

import os
import platform
import subprocess
import traceback
from datetime import datetime

import flet as ft

from app.models import Message, QzoneData
from app.services.exporter import ExportService
from app.ui.theme import theme
from app.utils.logger import log


def _open_path(path: str):
    """跨平台打开文件/目录路径"""
    try:
        if platform.system() == "Windows":
            os.startfile(path)
        elif platform.system() == "Darwin":
            subprocess.run(["open", path], check=False)
        else:
            subprocess.run(["xdg-open", path], check=False)
    except Exception as e:
        log(f"打开路径失败: {e}", "error")


class LocalFilesPage:
    def __init__(self, page: ft.Page, qzone_data: QzoneData, http_client=None, on_refresh=None):
        self.page = page
        self.qzone_data = qzone_data
        self.http_client = http_client
        self.on_refresh = on_refresh
        self.save_path = qzone_data.save_path or ""
        self.selected_indices: set[int] = set()
        self.select_all_checked = False
        self.hexo_download_assets = False
        self._message_list_controls: list = []
        self._status_text: ft.Text | None = None
        self._progress_bar: ft.ProgressBar | None = None

    def build(self) -> ft.Column:
        self._status_text = ft.Text(value="", size=12, color=theme.COLORS["blue"])
        self._progress_bar = ft.ProgressBar(visible=False, width=400, color=theme.COLORS["blue"])

        controls: list[ft.Control] = [
            ft.Text(value="导出与Hexo转换", size=22, weight=ft.FontWeight.W_700, color=theme.COLORS["text_primary"]),
            ft.Container(height=4),
            ft.Text(value="选择说说转换为Hexo博客格式，或管理已导出的文件", size=13, color=theme.COLORS["text_secondary"]),
            ft.Container(height=12),
            ft.Container(
                content=self._status_text,
                visible=False,
                padding=ft.Padding(left=12, right=12, top=8, bottom=8),
                border_radius=ft.border_radius.all(theme.RADIUS["md"]),
                bgcolor=ft.Colors.with_opacity(0.08, theme.COLORS["blue"]),
            ),
            self._progress_bar,
            ft.Container(height=8),
        ]

        if self.qzone_data.user_says:
            controls.append(self._build_hexo_section())
            controls.append(ft.Container(height=12))

        controls.append(self._build_files_section())

        return ft.Column(
            controls=controls,
            expand=True,
            scroll=ft.ScrollMode.AUTO,
        )

    def _build_hexo_section(self) -> ft.Container:
        messages = self.qzone_data.user_says
        self._message_list_controls = []

        for idx, msg in enumerate(messages):
            try:
                time_str = msg.time.strftime("%Y-%m-%d %H:%M") if isinstance(msg.time, datetime) else str(msg.time or "")
            except Exception:
                time_str = ""
            content_preview = (msg.content or "")[:80].replace("\n", " ")
            if len(msg.content or "") > 80:
                content_preview += "..."
            img_count = len(msg.images) if msg.images else 0
            comment_count = len(msg.comments) if msg.comments else 0
            detail_parts = [time_str] if time_str else []
            if img_count:
                detail_parts.append(f"{img_count}图")
            if comment_count:
                detail_parts.append(f"{comment_count}评")
            detail_str = " · ".join(detail_parts) if detail_parts else ""

            is_selected = idx in self.selected_indices

            checkbox = ft.Checkbox(
                value=is_selected,
                on_change=lambda e, i=idx: self._toggle_select(i, e),
                fill_color=theme.COLORS["blue"],
                check_color=theme.COLORS["surface"],
                tristate=False,
                disabled=False,
            )

            content_row = ft.Row(
                controls=[  # type: ignore[arg-type]
                    checkbox,
                    ft.Column(
                        controls=[  # type: ignore[arg-type]
                            ft.Text(value=content_preview, size=13, color=theme.COLORS["text_primary"], weight=ft.FontWeight.W_400, expand=True, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                            ft.Text(value=detail_str, size=11, color=theme.COLORS["text_muted"]),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                ],
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )

            card_bgcolor = ft.Colors.with_opacity(0.08, theme.COLORS["blue"]) if is_selected else theme.COLORS["background"]
            border_color = theme.COLORS["blue"] if is_selected else theme.COLORS["border_strong"]

            card = ft.Container(
                content=content_row,
                padding=ft.Padding(left=12, right=12, top=8, bottom=8),
                border_radius=ft.border_radius.all(theme.RADIUS["md"]),
                bgcolor=card_bgcolor,
                border=ft.Border.all(1, border_color),
                animate=ft.Animation(duration=200, curve=ft.AnimationCurve.EASE_OUT),
                on_click=lambda e, i=idx: self._on_card_tap(i),
            )
            self._message_list_controls.append((idx, checkbox, card))

        self._select_all_cb = ft.Checkbox(
            label="全选",
            value=False,
            on_change=self._toggle_select_all,
            fill_color=theme.COLORS["blue"],
            check_color=theme.COLORS["surface"],
            label_style=ft.TextStyle(size=13, color=theme.COLORS["text_primary"]),
            disabled=False,
        )

        self._selected_count_text = ft.Text(
            value=f"已选 {len(self.selected_indices)}/{len(messages)} 条",
            size=12, color=theme.COLORS["text_secondary"],
        )

        self._hexo_download_cb = ft.Checkbox(
            label="下载图片/视频到本地",
            value=False,
            on_change=self._toggle_download_assets,
            fill_color=theme.COLORS["blue"],
            check_color=theme.COLORS["surface"],
            label_style=ft.TextStyle(size=12, color=theme.COLORS["text_secondary"]),
            disabled=False,
        )

        header_row = ft.Row(
            controls=[  # type: ignore[arg-type]
                self._select_all_cb,
                self._selected_count_text,
                ft.Container(expand=True),
                self._hexo_download_cb,
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        action_row = ft.Row(
            controls=[  # type: ignore[arg-type]
                ft.Button(
                    content=ft.Row(
                        [ft.Icon(icon=ft.Icons.SWAP_HORIZ_ROUNDED, size=15), ft.Text(value="转Hexo (仅链接)", size=12)],
                        spacing=6,
                    ),
                    on_click=self._convert_hexo_link,
                    **theme.button_secondary(),
                ),
                ft.Button(
                    content=ft.Row(
                        [ft.Icon(icon=ft.Icons.CLOUD_DOWNLOAD_ROUNDED, size=15), ft.Text(value="转Hexo (下载资源)", size=12)],
                        spacing=6,
                    ),
                    on_click=lambda e: self.page.run_task(self._convert_hexo_full, e),
                    **theme.button_primary(),
                ),
            ],
            spacing=8,
        )

        msg_cards: list[ft.Control] = [card for _, _, card in self._message_list_controls]

        hexo_dir = self._find_hexo_dir()
        if hexo_dir:
            existing_info = ft.Container(
                content=ft.Row(
                    controls=[  # type: ignore[arg-type]
                        ft.Icon(icon=ft.Icons.FOLDER_SPECIAL_ROUNDED, size=14, color=theme.COLORS["teal"]),
                        ft.Text(value=f"已有Hexo输出: {hexo_dir}", size=12, color=theme.COLORS["teal"]),
                        ft.TextButton(content=ft.Text("打开"), on_click=lambda _e: _open_path(hexo_dir), style=ft.ButtonStyle(padding=0)),
                    ],
                    spacing=6,
                ),
                padding=ft.Padding(left=12, right=12, top=6, bottom=6),
                border_radius=ft.border_radius.all(theme.RADIUS["sm"]),
                bgcolor=ft.Colors.with_opacity(0.08, theme.COLORS["teal"]),
            )
            msg_cards.insert(0, existing_info)

        return ft.Container(
            content=ft.Column(
                controls=[  # type: ignore[arg-type]
                    ft.Row(
                        controls=[  # type: ignore[arg-type]
                            ft.Icon(icon=ft.Icons.ARTICLE_OUTLINED, size=18, color=theme.COLORS["blue"]),
                            ft.Text(value="选择说说转Hexo", size=15, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                        ],
                        spacing=8,
                    ),
                    ft.Container(height=4),
                    header_row,
                    ft.Container(height=4),
                    action_row,
                    ft.Container(height=8),
                    *msg_cards,
                ],
                spacing=4,
            ),
            padding=theme.SPACING["lg"],
            **theme.card(radius="lg"),
        )

    def _build_files_section(self) -> ft.Container:
        file_controls: list[ft.Control] = []
        if self.save_path and os.path.exists(self.save_path):
            files = []
            for f in os.listdir(self.save_path):
                fp = os.path.join(self.save_path, f)
                if os.path.isfile(fp):
                    ext = os.path.splitext(f)[1].lower()
                    if ext in (".html", ".md", ".json", ".xlsx"):
                        size_kb = os.path.getsize(fp) / 1024
                        files.append((f, ext, size_kb, fp))

            if files:
                for fname, ext, size_kb, fp in files:
                    icon_map = {
                        ".html": ft.Icons.LANGUAGE_ROUNDED,
                        ".md": ft.Icons.DESCRIPTION_ROUNDED,
                        ".json": ft.Icons.DATA_OBJECT_ROUNDED,
                        ".xlsx": ft.Icons.TABLE_CHART_ROUNDED,
                    }
                    icon = icon_map.get(ext, ft.Icons.INSERT_DRIVE_FILE_ROUNDED)
                    file_controls.append(
                        ft.Container(
                            content=ft.Row(
                                controls=[  # type: ignore[arg-type]
                                    ft.Icon(icon=icon, size=16, color=theme.COLORS["blue"]),
                                    ft.Text(value=fname, size=13, color=theme.COLORS["text_primary"], expand=True, overflow=ft.TextOverflow.ELLIPSIS),
                                    ft.Text(value=f"{size_kb:.1f}KB", size=11, color=theme.COLORS["text_muted"]),
                                    ft.IconButton(
                                        icon=ft.Icons.OPEN_IN_NEW_ROUNDED,
                                        icon_size=14,
                                        icon_color=theme.COLORS["text_secondary"],
                                        on_click=lambda _e, p=fp: _open_path(p),
                                        tooltip="打开文件",
                                        style=ft.ButtonStyle(padding=4, elevation=0),
                                    ),
                                ],
                                spacing=8,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            padding=ft.Padding(left=12, right=8, top=8, bottom=8),
                            border_radius=ft.border_radius.all(theme.RADIUS["sm"]),
                            bgcolor=theme.COLORS["background"],
                        )
                    )
            else:
                file_controls.append(
                    ft.Container(
                        content=ft.Text(value="下载目录中暂无导出文件", size=13, color=theme.COLORS["text_secondary"]),
                        padding=12,
                    )
                )
        else:
            file_controls.append(
                ft.Container(
                    content=ft.Text(value="尚未设置下载目录，请先获取数据", size=13, color=theme.COLORS["text_secondary"]),
                    padding=12,
                )
            )

        dir_actions: list[ft.Control] = []
        if self.save_path and os.path.exists(self.save_path):
            dir_actions.append(
                ft.Button(
                    content=ft.Row([ft.Icon(icon=ft.Icons.FOLDER_ROUNDED, size=15), ft.Text(value="打开下载目录", size=12)], spacing=6),
                    on_click=lambda _e: _open_path(self.save_path),
                    **theme.button_secondary(),
                )
            )
        hexo_dir = self._find_hexo_dir()
        if hexo_dir:
            dir_actions.append(
                ft.Button(
                    content=ft.Row([ft.Icon(icon=ft.Icons.FOLDER_SPECIAL_ROUNDED, size=15), ft.Text(value="打开Hexo目录", size=12)], spacing=6),
                    on_click=lambda _e: _open_path(hexo_dir),
                    **theme.button_secondary(),
                )
            )

        return ft.Container(
            content=ft.Column(
                controls=[  # type: ignore[arg-type]
                    ft.Row(
                        controls=[  # type: ignore[arg-type]
                            ft.Icon(icon=ft.Icons.FOLDER_OPEN_ROUNDED, size=18, color=theme.COLORS["blue"]),
                            ft.Text(value="已导出文件", size=15, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                        ],
                        spacing=8,
                    ),
                    ft.Container(height=4),
                    *dir_actions,
                    ft.Container(height=8),
                    *file_controls,
                ],
                spacing=4,
            ),
            padding=theme.SPACING["lg"],
            **theme.card(radius="lg"),
        )

    def _find_hexo_dir(self) -> str:
        if not self.save_path:
            return ""
        for name in ("hexo_blog", "hexo_posts"):
            d = os.path.join(self.save_path, name)
            if os.path.exists(d):
                return d
        return ""

    def _toggle_select(self, idx: int, e):
        if e.data == "true":
            self.selected_indices.add(idx)
        else:
            self.selected_indices.discard(idx)
        self._update_selection_ui()

    def _on_card_tap(self, idx: int):
        if idx in self.selected_indices:
            self.selected_indices.discard(idx)
        else:
            self.selected_indices.add(idx)
        self._update_selection_ui()

    def _toggle_select_all(self, e):
        messages = self.qzone_data.user_says
        if e.data == "true":
            self.selected_indices = set(range(len(messages)))
        else:
            self.selected_indices.clear()
        self._update_selection_ui()

    def _toggle_download_assets(self, e):
        self.hexo_download_assets = e.data == "true"

    def _update_selection_ui(self):
        messages = self.qzone_data.user_says
        self._selected_count_text.value = f"已选 {len(self.selected_indices)}/{len(messages)} 条"
        for idx, checkbox, card in self._message_list_controls:
            is_selected = idx in self.selected_indices
            checkbox.value = is_selected
            card.bgcolor = ft.Colors.with_opacity(0.08, theme.COLORS["blue"]) if is_selected else theme.COLORS["background"]
            card.border = ft.Border.all(1, theme.COLORS["blue"] if is_selected else theme.COLORS["border_strong"])
        self._select_all_cb.value = len(self.selected_indices) == len(messages) and len(messages) > 0
        self.page.update()

    def _get_selected_messages(self) -> list[Message]:
        messages = self.qzone_data.user_says
        return [messages[i] for i in sorted(self.selected_indices) if i < len(messages)]

    def _update_status(self, message: str, show_progress: bool = False):
        try:
            if self._status_text:
                self._status_text.value = message
                self._status_text.visible = bool(message)
            if self._progress_bar:
                self._progress_bar.visible = show_progress
            self.page.update()
        except Exception:
            pass

    def _convert_hexo_link(self, _e):
        selected = self._get_selected_messages()
        if not selected:
            self._update_status("⚠️ 请先选择要转换的说说")
            log("请先选择要转换的说说", "warning")
            return
        self._update_status(f"🔄 正在转换 {len(selected)} 条说说为Hexo格式（仅链接）...")
        log(f"开始转换 {len(selected)} 条说说为Hexo格式（仅链接）...", "info")
        try:
            ExportService.export_hexo_markdown(self.qzone_data, selected)
            self._update_status(f"✅ Hexo转换完成！共 {len(selected)} 篇")
            log(f"Hexo转换完成！共 {len(selected)} 篇", "success")
            self._refresh_page()
        except Exception as ex:
            self._update_status(f"❌ Hexo转换失败: {ex}")
            log(f"Hexo转换失败: {ex}", "error")

    async def _convert_hexo_full(self, _e):
        selected = self._get_selected_messages()
        if not selected:
            self._update_status("⚠️ 请先选择要转换的说说")
            log("请先选择要转换的说说", "warning")
            return
        self._update_status(f"🔄 正在转换 {len(selected)} 条说说为Hexo博客（下载图片/视频）...", show_progress=True)
        log(f"开始转换 {len(selected)} 条说说为Hexo博客（下载图片/视频）...", "info")
        try:
            await ExportService.export_hexo_markdown_full(
                self.qzone_data,
                selected,
                self.http_client,
                True,
            )
            self._update_status(f"✅ Hexo博客导出完成！共 {len(selected)} 篇（含下载资源）")
            log(f"Hexo博客导出完成！共 {len(selected)} 篇", "success")
            self._refresh_page()
        except Exception as ex:
            self._update_status(f"❌ Hexo转换失败: {ex}")
            log(f"Hexo转换失败: {ex}", "error")
            log(f"错误详情:\n{traceback.format_exc()}", "error")

    def _refresh_page(self):
        if self.on_refresh:
            self.on_refresh()
        else:
            log("刷新页面失败: 未设置刷新回调", "warning")
