from __future__ import annotations

import json
import os
import re
from datetime import datetime

import flet as ft

from app.ui.theme import theme
from app.utils.logger import log


class LocalFilesPage:
    def __init__(self, page: ft.Page, save_path: str = ""):
        self.page = page
        self.save_path = save_path
        self.selected_file_path = None
        self.file_picker = ft.FilePicker()
        self.page.services.append(self.file_picker)

        self.selected_file_info = ft.Text("未选择文件", size=14, color=theme.COLORS["text_secondary"])
        self.file_content_area = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)
        self.convert_status = ft.Text("", size=14, color=theme.COLORS["success"])

    def build(self) -> ft.Column:
        return ft.Column(
            [
                ft.Text("本地文件管理", size=22, weight=ft.FontWeight.W_700, color=theme.COLORS["text_primary"]),
                ft.Container(height=8),
                _build_action_group("文件操作", [
                    {"icon": ft.Icons.FOLDER_OPEN, "label": "选择文件", "on_click": self._pick_file},
                    {"icon": ft.Icons.OPEN_IN_NEW, "label": "系统打开", "on_click": self._open_external},
                    {"icon": ft.Icons.FOLDER, "label": "下载目录", "on_click": self._open_dir},
                ]),
                ft.Container(height=12),
                _build_action_group("格式转换", [
                    {"icon": ft.Icons.SWAP_HORIZ, "label": "转Hexo格式", "on_click": self._convert_hexo},
                    {"icon": ft.Icons.FOLDER_SPECIAL, "label": "Hexo目录", "on_click": self._open_hexo_dir},
                ]),
                ft.Container(height=16),
                ft.Container(
                    content=self.selected_file_info,
                    padding=theme.SPACING["md"],
                    border_radius=theme.BORDER_RADIUS["medium"],
                    bgcolor=ft.Colors.with_opacity(0.5, theme.COLORS["background"]),
                ),
                ft.Container(height=8),
                self.convert_status,
                ft.Container(
                    content=self.file_content_area,
                    expand=True,
                    border_radius=theme.BORDER_RADIUS["large"],
                    bgcolor=theme.COLORS["surface"],
                    shadow=theme.SHADOW["light"],
                    padding=theme.SPACING["lg"],
                ),
            ],
            expand=True,
            scroll=ft.ScrollMode.AUTO,
        )

    async def _pick_file(self, e):
        result = await self.file_picker.pick_files(
            dialog_title="选择文件",
            allowed_extensions=["json", "xlsx", "xls", "md", "html"],
            allow_multiple=False,
        )
        if result:
            fp = result[0].path
            self.selected_file_path = fp
            self.selected_file_info.value = fp
            self._display_file_content(fp)
        else:
            self.selected_file_info.value = "未选择文件"
        self.page.update()

    def _display_file_content(self, file_path: str):
        self.file_content_area.controls.clear()
        try:
            ext = os.path.splitext(file_path)[1].lower()

            if ext == ".json":
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.file_content_area.controls.append(
                    ft.Text(f"JSON 文件 · 共 {len(data)} 条记录", size=16, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"])
                )
                for i, item in enumerate(data[:20]):
                    preview = json.dumps(item, ensure_ascii=False, indent=2)[:500]
                    self.file_content_area.controls.append(
                        ft.ExpansionTile(
                            title=ft.Text(f"记录 {i + 1}", size=14, weight=ft.FontWeight.W_500),
                            subtitle=ft.Text(preview[:100] + "...", size=12, color=theme.COLORS["text_secondary"]),
                            controls=[ft.Text(preview, size=12, color=theme.COLORS["text_primary"])],
                        )
                    )
                if len(data) > 20:
                    self.file_content_area.controls.append(
                        ft.Text(f"...还有 {len(data) - 20} 条记录", color=theme.COLORS["text_tertiary"], size=13)
                    )

            elif ext in [".xlsx", ".xls"]:
                from openpyxl import load_workbook

                wb = load_workbook(file_path, read_only=True)
                ws = wb.active
                rows = list(ws.iter_rows(max_row=21, values_only=True))
                headers = rows[0] if rows else []
                self.file_content_area.controls.append(
                    ft.Text(f"Excel 文件 · 共 {ws.max_row - 1} 行数据", size=16, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"])
                )
                self.file_content_area.controls.append(
                    ft.DataTable(
                        columns=[ft.DataColumn(ft.Text(str(h), size=13)) for h in headers[:6]],
                        rows=[
                            ft.DataRow(cells=[ft.DataCell(ft.Text(str(v or ""), size=13)) for v in row[:6]])
                            for row in rows[1:21]
                        ],
                        border=ft.Border.all(1, theme.COLORS["divider"]),
                        border_radius=theme.BORDER_RADIUS["medium"],
                    )
                )
                wb.close()

            elif ext == ".md":
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                self.file_content_area.controls.append(
                    ft.Markdown(value=content, selectable=True, expand=True)
                )

            elif ext == ".html":
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                self.file_content_area.controls.append(ft.Text(content[:5000], selectable=True, size=13))

            log(f"成功加载文件: {file_path}", "success")
        except Exception as ex:
            log(f"读取文件失败: {ex}", "error")
            self.file_content_area.controls.append(ft.Text(f"错误: {ex}", color=theme.COLORS["error"]))

    def _open_dir(self, e):
        target = self.save_path if self.save_path and os.path.exists(self.save_path) else os.getcwd()
        os.startfile(target)
        log(f"已打开文件夹: {target}")

    def _open_external(self, e):
        if self.selected_file_path and os.path.exists(self.selected_file_path):
            os.startfile(self.selected_file_path)
            log(f"已打开文件: {self.selected_file_path}")
        else:
            log("请先选择一个文件", "error")

    def _open_hexo_dir(self, e):
        hexo_dir = os.path.join(os.getcwd(), "hexo_posts")
        if os.path.exists(hexo_dir):
            os.startfile(hexo_dir)
            log(f"已打开Hexo输出目录: {hexo_dir}")
        else:
            log("Hexo输出目录不存在，请先转换文件", "error")

    def _convert_hexo(self, e):
        if not self.selected_file_path:
            log("请先选择要转换的文件", "error")
            return

        ext = os.path.splitext(self.selected_file_path)[1].lower()
        output_dir = os.path.join(os.getcwd(), "hexo_posts")
        os.makedirs(output_dir, exist_ok=True)

        try:
            if ext == ".json":
                with open(self.selected_file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for idx, item in enumerate(data):
                    timestamp = item.get("time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                    content = item.get("content", "")
                    username = item.get("username", "unknown")
                    title_text = content[:50] + "..." if len(content) > 50 else content
                    title_text = title_text.replace('"', "'").replace("\n", " ")

                    hexo = f'---\ntitle: "{title_text}"\ndate: {timestamp}\ntags: [QQ空间, 说说]\ncategories: [生活记录]\n---\n\n'
                    hexo += f"**发布者**: {username}\n**时间**: {timestamp}\n\n{content}\n\n"

                    safe_name = re.sub(r'[<>:"/\\|?*]', '_', f"qzone_post_{idx}_{timestamp[:10]}")
                    with open(os.path.join(output_dir, f"{safe_name}.md"), "w", encoding="utf-8") as out_f:
                        out_f.write(hexo)

                self.convert_status.value = f"已转换 {len(data)} 篇文章到Hexo格式"
                log(f"转换完成！共 {len(data)} 篇，保存到: {output_dir}", "success")
            else:
                log("目前仅支持JSON文件转换为Hexo格式", "warning")
        except Exception as ex:
            self.convert_status.value = f"转换失败: {ex}"
            log(f"转换失败: {ex}", "error")

        self.page.update()


def _build_action_group(title: str, actions: list) -> ft.Container:
    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Text(title, size=14, weight=ft.FontWeight.W_600, color=theme.COLORS["text_secondary"]),
                ft.Row(
                    controls=[
                        ft.ElevatedButton(
                            content=ft.Row(
                                [
                                    ft.Icon(action["icon"], size=18),
                                    ft.Text(action["label"], size=13),
                                ],
                                spacing=6,
                            ),
                            on_click=action["on_click"],
                            style=ft.ButtonStyle(
                                bgcolor={},
                                shape=ft.RoundedRectangleBorder(radius=theme.BORDER_RADIUS["medium"]),
                                side=ft.BorderSide(1, theme.COLORS["border"]),
                                padding=ft.Padding(left=16, right=16, top=10, bottom=10),
                            ),
                        )
                        for action in actions
                    ],
                    spacing=8,
                    wrap=True,
                ),
            ],
            spacing=8,
        ),
        padding=theme.SPACING["lg"],
        border_radius=theme.BORDER_RADIUS["large"],
        bgcolor=theme.COLORS["surface"],
        shadow=theme.SHADOW["light"],
    )
