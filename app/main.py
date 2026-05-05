import flet as ft

from app.ui.app import QzoneApp


async def main(page: ft.Page):
    await page.window.center()
    app = QzoneApp(page)
    app.build()


if __name__ == "__main__":
    ft.run(main)
