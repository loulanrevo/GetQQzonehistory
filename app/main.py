import os
import sys
import traceback

_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import flet as ft

from app.ui.app import QzoneApp
from app.utils.logger import log


async def main(page: ft.Page):
    try:
        page.window.width = 1280
        page.window.height = 800
    except Exception:
        pass
    try:
        await page.window.center()
    except Exception:
        pass
    try:
        app = QzoneApp(page)
        app.build()
    except Exception as ex:
        log(f"应用启动失败: {ex}", "error")
        log(f"错误详情:\n{traceback.format_exc()}", "error")
        try:
            page.add(
                ft.Column(
                    controls=[
                        ft.Container(height=100),
                        ft.Icon(ft.Icons.ERROR_OUTLINE_ROUNDED, size=48, color="#FF453A"),
                        ft.Container(height=16),
                        ft.Text("应用启动失败", size=24, weight=ft.FontWeight.W_700),
                        ft.Container(height=8),
                        ft.Text(str(ex), size=14, color="#FF453A", selectable=True),
                        ft.Container(height=16),
                        ft.Text("请查看日志文件获取详细信息", size=13, color="#8E8E93"),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    expand=True,
                )
            )
        except Exception:
            pass


if __name__ == "__main__":
    ft.run(main)
