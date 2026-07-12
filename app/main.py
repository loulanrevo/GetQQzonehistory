import os
import sys
import traceback

_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import flet as ft

from app.ui.app import QzoneApp
from app.ui.theme import theme
from app.utils.logger import log, log_section, log_error_with_trace


async def main(page: ft.Page):
    log_section("应用启动")
    log("[启动] 正在初始化应用...")
    try:
        page.window.width = 1280
        page.window.height = 800
        log("[启动] 窗口尺寸设置完成: 1280x800")
    except Exception as e:
        log(f"[启动] 窗口尺寸设置失败: {e}", "warning")
    try:
        await page.window.center()
        log("[启动] 窗口已居中")
    except Exception as e:
        log(f"[启动] 窗口居中失败: {e}", "warning")
    try:
        log("[启动] 正在构建应用界面...")
        app = QzoneApp(page)
        app.build()
        log("[启动] 应用构建完成")
    except Exception as ex:
        log_error_with_trace(f"应用启动失败: {ex}", ex)
        try:
            page.add(
                ft.Column(
                    controls=[
                        ft.Container(height=100),
                        ft.Icon(ft.Icons.ERROR_OUTLINE_ROUNDED, size=48, color="#FF453A"),
                        ft.Container(height=16),
                        theme.text("应用启动失败", size=24, weight=ft.FontWeight.W_700),
                        ft.Container(height=8),
                        theme.text(str(ex), size=14, color="#FF453A", selectable=True),
                        ft.Container(height=16),
                        theme.text("请查看日志文件获取详细信息", size=13, color="#8E8E93"),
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
