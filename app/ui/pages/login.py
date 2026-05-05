from __future__ import annotations

import asyncio
from typing import Callable, Optional

import flet as ft
import httpx

import app.config as cfg
from app.api.auth import exchange_cookies, fetch_qrcode, get_user_info, poll_qr_status
from app.models import QzoneData
from app.utils.logger import log


class LoginPage:
    def __init__(self, page: ft.Page, client: httpx.AsyncClient, qzone_data: QzoneData, on_login_success: Callable):
        self.page = page
        self.client = client
        self.qzone_data = qzone_data
        self.on_login_success = on_login_success
        self.qrsig: Optional[str] = None
        self.qr_image = ft.Image(src="", width=200, height=200, fit=ft.BoxFit.CONTAIN)
        self.qr_status = ft.Text("二维码状态：等待扫描", size=16, color="green")
        self.progress_bar = ft.ProgressBar(visible=False, bar_height=10, border_radius=10)
        self.progress_text = ft.Text("", size=20, weight="bold", visible=False)
        self._polling = False

    def build(self) -> ft.Column:
        return ft.Column(
            controls=[
                ft.Text("请使用手机QQ扫码登录", size=24, weight="bold"),
                self.qr_image,
                self.qr_status,
                ft.Row(
                    [
                        ft.Button("刷新二维码", on_click=self._refresh_qr),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                self.progress_text,
                self.progress_bar,
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
        )

    async def load_qr(self):
        base64_img, qrsig = await fetch_qrcode(self.client)
        if base64_img:
            self.qr_image.src = f"data:image/png;base64,{base64_img}"
            self.qrsig = qrsig
            self.qr_status.value = "二维码状态：等待扫描"
        else:
            self.qr_status.value = "二维码获取失败，请刷新"
            self.qr_status.color = "red"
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
                "waiting": "二维码状态：未失效",
                "scanning": "二维码状态：认证中",
                "expired": ("二维码状态：已失效", True),
                "rejected": ("二维码状态：已拒绝", True),
                "success": None,
            }

            if status == "success":
                self.qr_status.value = "二维码状态：已登录"
                self.qr_status.color = "green"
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
                val = status_map[status]
                if isinstance(val, tuple):
                    self.qr_status.value = val[0]
                    self.qr_status.color = "red"
                    self._polling = False
                else:
                    self.qr_status.value = val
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
