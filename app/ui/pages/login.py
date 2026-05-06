from __future__ import annotations

import asyncio
from typing import Callable, Optional

import flet as ft
import httpx

import app.config as cfg
from app.api.auth import exchange_cookies, fetch_qrcode, get_user_info, poll_qr_status
from app.models import QzoneData
from app.ui.theme import theme
from app.utils.logger import log


class LoginPage:
    def __init__(self, page: ft.Page, client: httpx.AsyncClient, qzone_data: QzoneData, on_login_success: Callable):
        self.page = page
        self.client = client
        self.qzone_data = qzone_data
        self.on_login_success = on_login_success
        self.qrsig: Optional[str] = None

        self.qr_container = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Icon(ft.Icons.QR_CODE_2, size=120, color=theme.COLORS["text_tertiary"]),
                    ft.Text("加载中...", size=14, color=theme.COLORS["text_tertiary"]),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=12,
            ),
            width=220,
            height=220,
            border_radius=theme.BORDER_RADIUS["xlarge"],
            bgcolor=theme.COLORS["surface"],
            border=ft.Border.all(2, ft.Colors.with_opacity(0.1, theme.COLORS["border"])),
            alignment=ft.Alignment.CENTER,
        )

        self.qr_image = None
        self.qr_status = ft.Text("等待二维码加载", size=15, color=theme.COLORS["text_secondary"], weight=ft.FontWeight.W_500)
        self.progress_bar = ft.ProgressBar(visible=False, bar_height=6, border_radius=3, color=theme.COLORS["primary"])
        self.progress_text = ft.Text("", size=16, weight=ft.FontWeight.W_600, visible=False, color=theme.COLORS["primary"])
        self._polling = False

    def build(self) -> ft.Column:
        return ft.Column(
            controls=[
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Container(height=24),
                            ft.Icon(ft.Icons.PHONE_IPHONE, size=48, color=theme.COLORS["primary"]),
                            ft.Text("扫码登录", size=26, weight=ft.FontWeight.W_700, color=theme.COLORS["text_primary"]),
                            ft.Text("使用手机QQ扫描下方二维码", size=15, color=theme.COLORS["text_secondary"]),
                            ft.Container(height=32),
                            self.qr_container,
                            ft.Container(height=20),
                            self.qr_status,
                            ft.ElevatedButton(
                                content=ft.Row(
                                    [
                                        ft.Icon(ft.Icons.REFRESH, size=18),
                                        ft.Text("刷新二维码", size=14),
                                    ],
                                    spacing=8,
                                ),
                                on_click=self._refresh_qr,
                                style=ft.ButtonStyle(
                                    bgcolor={},
                                    shape=ft.RoundedRectangleBorder(radius=theme.BORDER_RADIUS["medium"]),
                                    side=ft.BorderSide(1, theme.COLORS["primary"]),
                                    padding=ft.Padding(left=20, right=20, top=10, bottom=10),
                                ),
                            ),
                            ft.Container(height=16),
                            self.progress_text,
                            self.progress_bar,
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
                    ),
                    padding=ft.Padding(left=48, right=48, top=40, bottom=40),
                    border_radius=theme.BORDER_RADIUS["xlarge"],
                    bgcolor=theme.COLORS["surface"],
                    shadow=theme.SHADOW["medium"],
                    alignment=ft.Alignment.CENTER,
                ),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
        )

    async def load_qr(self):
        base64_img, qrsig = await fetch_qrcode(self.client)
        if base64_img:
            self.qr_image = ft.Image(src=f"data:image/png;base64,{base64_img}", width=200, height=200, fit=ft.BoxFit.CONTAIN, border_radius=theme.BORDER_RADIUS["large"])
            self.qrsig = qrsig
            self.qr_status.value = "请使用手机QQ扫描"
            self.qr_status.color = theme.COLORS["text_secondary"]
            self.qr_container.content = ft.Column(
                controls=[self.qr_image],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            )
        else:
            self.qr_status.value = "二维码获取失败，请点击刷新"
            self.qr_status.color = theme.COLORS["error"]
        self.page.update()

        if qrsig and not self._polling:
            self._polling = True
            self.page.run_task(self._poll_qr)

    async def _refresh_qr(self, e=None):
        await self.load_qr()

    async def _poll_qr(self):
        while self._polling:
            if not self.qrsig:
                await asyncio.sleep(1)
                continue

            status, resp_cookies, uin, extra = await poll_qr_status(self.client, self.qrsig)

            status_map = {
                "waiting": ("二维码有效", theme.COLORS["text_secondary"]),
                "scanning": ("正在认证中...", theme.COLORS["warning"]),
                "expired": ("二维码已过期", theme.COLORS["error"]),
                "rejected": ("已拒绝登录", theme.COLORS["error"]),
                "success": (None, None),
            }

            if status == "success":
                self.qr_status.value = "✓ 登录成功"
                self.qr_status.color = theme.COLORS["success"]
                self.page.update()

                if extra and resp_cookies:
                    cookies = await exchange_cookies(
                        self.client, uin, extra.get("sigx", ""), resp_cookies
                    )
                    if cookies:
                        user = await get_user_info(self.client, cookies)
                        self.qzone_data.now_login_user = user
                        self.page.session.store.set("user_cookies", cookies)
                        log(f"登录成功，欢迎 {user.username if user else ''}", "success")
                        self._polling = False
                        await self.on_login_success(cookies)
                        return
            elif status in status_map:
                text, color = status_map[status]
                self.qr_status.value = text
                self.qr_status.color = color
                if status in ("expired", "rejected"):
                    self._polling = False
            else:
                self.qr_status.value = f"状态：{status}"

            self.page.update()
            await asyncio.sleep(cfg.POLL_INTERVAL)

    def show_progress(self, text: str):
        self.progress_text.value = text
        self.progress_text.visible = True
        self.progress_bar.visible = True
        self.page.update()

    def update_progress(self, value: float, text: str):
        self.progress_bar.value = value
        self.progress_text.value = text
        self.page.update()
