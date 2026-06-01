from __future__ import annotations

import asyncio

import flet as ft
import httpx

import app.config as cfg
from app.models import QzoneData
from app.ui.theme import theme
from app.utils.logger import log, log_section, log_step, log_error_with_trace


class LoginPage:
    def __init__(self, page: ft.Page, client: httpx.AsyncClient, qzone_data: QzoneData, on_login_success=None):
        self.page = page
        self.client = client
        self.qzone_data = qzone_data
        self.on_login_success = on_login_success
        self.qr_code_img = ft.Image(
            src="",
            width=160,
            height=160,
            fit=ft.BoxFit.CONTAIN,
            border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
            visible=False,
        )
        self.qr_status_text = theme.text("", size=13, color=theme.COLORS["text_secondary"])
        self.progress_bar = ft.ProgressBar(width=240, height=2, visible=False, bar_height=2, color=theme.COLORS["blue"], bgcolor=theme.COLORS["border_strong"])
        self.progress_text = theme.text("", size=12, color=theme.COLORS["text_secondary"])
        self._polling = False

    def build(self) -> ft.Column:
        return ft.Column(
            controls=[
                ft.Container(height=24),
                ft.Container(
                    content=ft.Column(
                        controls=[
                            _build_login_header(),
                            ft.Container(height=20),
                            self.qr_code_img,
                            ft.Container(height=8),
                            self.qr_status_text,
                            ft.Container(height=12),
                            ft.Button(
                                content=ft.Row(
                                    [
                                        ft.Icon(ft.Icons.REFRESH_ROUNDED, size=14),
                                        theme.text("刷新二维码", size=13, weight=ft.FontWeight.W_400),
                                    ],
                                    spacing=6,
                                ),
                                on_click=self._on_refresh_qr,
                                **theme.button_secondary(),
                            ),
                            ft.Container(height=16),
                            self.progress_bar,
                            self.progress_text,
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=0,
                    ),
                    padding=ft.Padding(left=40, right=40, top=36, bottom=36),
                    width=380,
                    bgcolor=theme.COLORS["surface"],
                    border_radius=ft.BorderRadius.all(theme.RADIUS["md"]),
                    border=ft.Border.all(1, theme.COLORS["border_strong"]),
                    shadow=ft.BoxShadow(
                        spread_radius=0,
                        blur_radius=2,
                        color=theme.COLORS["shadow"],
                        offset=ft.Offset(0, 1),
                    ),
                ),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
        )

    async def _do_login(self, cookies: dict):
        try:
            from app.api.auth import get_user_info

            log_step("登录验证", "正在验证登录状态...")
            user = await get_user_info(self.client, cookies)
            if not user:
                log("[错误] 登录失败：无法获取用户信息", "error")
                return

            self.qzone_data.now_login_user = user
            try:
                self.page.session.store.set("user_cookies", cookies)
            except AttributeError:
                try:
                    self.page.session.set("user_cookies", cookies)
                except Exception:
                    log("[警告] 无法保存cookies到session", "warning")
            log(f"[成功] 登录成功：{user.username} (uin={user.uin})", "success")

            if self.on_login_success:
                await self.on_login_success(cookies)
        except Exception as ex:
            log_error_with_trace(f"登录失败: {ex}", ex)

    async def _on_refresh_qr(self, e=None):
        if self._polling:
            return
        self._polling = True
        log_section("扫码登录")

        from app.api.auth import fetch_qrcode, poll_qr_status, exchange_cookies

        try:
            self.qr_status_text.value = "正在获取二维码..."
            try:
                self.page.update()
            except Exception:
                pass

            base64_image, qrsig = await fetch_qrcode(self.client)
            if not base64_image or not qrsig:
                self.qr_status_text.value = "获取二维码失败，请重试"
                log_error_with_trace("获取二维码失败: base64_image或qrsig为空")
                try:
                    self.page.update()
                except Exception:
                    pass
                return

            self.qr_code_img.src = f"data:image/png;base64,{base64_image}"
            self.qr_code_img.visible = True
            self.qr_status_text.value = "请使用手机QQ扫描二维码"
            log_step("扫码登录", "二维码已生成，等待用户扫描")
            try:
                self.page.update()
            except Exception:
                pass

            max_polls = 60
            for poll_idx in range(max_polls):
                await asyncio.sleep(cfg.POLL_INTERVAL)

                status, resp_cookies, uin, extra = await poll_qr_status(self.client, qrsig)

                if status == "waiting":
                    self.qr_status_text.value = "等待扫描..."
                    try:
                        self.page.update()
                    except Exception:
                        pass
                elif status == "scanning":
                    self.qr_status_text.value = "已扫描，请在手机上确认..."
                    try:
                        self.page.update()
                    except Exception:
                        pass
                elif status == "expired":
                    self.qr_status_text.value = "二维码已过期，请刷新"
                    self.qr_code_img.visible = False
                    try:
                        self.page.update()
                    except Exception:
                        pass
                    return
                elif status == "rejected":
                    self.qr_status_text.value = "登录已拒绝，请重试"
                    self.qr_code_img.visible = False
                    try:
                        self.page.update()
                    except Exception:
                        pass
                    return
                elif status == "success":
                    self.qr_status_text.value = "登录成功，正在获取Cookies..."
                    try:
                        self.page.update()
                    except Exception:
                        pass

                    sigx = extra.get("sigx", "") if extra else ""
                    cookies = await exchange_cookies(
                        self.client, uin or "", sigx, resp_cookies or {}
                    )

                    if cookies:
                        await self._do_login(cookies)
                    else:
                        self.qr_status_text.value = "获取Cookies失败，请重试"
                        log("[错误] 交换Cookies失败，返回为空", "error")
                        try:
                            self.page.update()
                        except Exception:
                            pass
                    return
                else:
                    self.qr_status_text.value = "未知状态，请重试"
                    log(f"[错误] 二维码状态未知: {status}", "error")
                    try:
                        self.page.update()
                    except Exception:
                        pass
                    return

            self.qr_status_text.value = "二维码已过期，请刷新"
            self.qr_code_img.visible = False
            log("[扫码] 轮询次数已达上限，二维码过期")
            try:
                self.page.update()
            except Exception:
                pass
        except Exception as ex:
            self.qr_status_text.value = f"错误: {ex}"
            log_error_with_trace(f"二维码登录失败: {ex}", ex)
            try:
                self.page.update()
            except Exception:
                pass
        finally:
            self._polling = False

    async def load_qr(self):
        await self._on_refresh_qr(None)

    def show_progress(self, message: str):
        self.progress_bar.visible = True
        self.progress_text.value = message
        self.progress_text.color = theme.COLORS["text_secondary"]
        self.page.update()

    def update_progress(self, value: float, message: str):
        self.progress_bar.value = value
        self.progress_text.value = message
        self.page.update()


def _build_login_header() -> ft.Column:
    return ft.Column(
        controls=[
            ft.Container(
                content=ft.Icon(ft.Icons.QR_CODE_2_ROUNDED, size=22, color=theme.COLORS["text_primary"]),
                width=44,
                height=44,
                border_radius=ft.BorderRadius.all(theme.RADIUS["md"]),
                bgcolor=theme.COLORS["hover"],
                alignment=ft.Alignment.CENTER,
            ),
            ft.Container(height=12),
            theme.text("QQ空间登录", size=20, weight=ft.FontWeight.W_500, color=theme.COLORS["text_primary"]),
            ft.Container(height=4),
            theme.text("扫码登录获取数据", size=13, color=theme.COLORS["text_secondary"]),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=0,
    )
