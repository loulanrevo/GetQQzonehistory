from __future__ import annotations

import asyncio
import re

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
        self.cookies_input = ft.TextField(
            label="请输入 Cookies",
            hint_text="从浏览器复制QQ空间Cookies粘贴到此处",
            multiline=True,
            min_lines=4,
            max_lines=8,
            **theme.glass_input(),
        )
        self.qr_code_img = ft.Image(
            src="",
            width=180,
            height=180,
            fit=ft.BoxFit.CONTAIN,
            border_radius=ft.BorderRadius.all(theme.RADIUS["lg"]),
            visible=False,
        )
        self.qr_status_text = ft.Text("", size=13, color=theme.COLORS["text_secondary"])
        self.progress_bar = ft.ProgressBar(width=280, height=3, visible=False, bar_height=3, color=theme.COLORS["text"])
        self.progress_text = ft.Text("", size=13, color=theme.COLORS["text_secondary"])
        self.login_mode = "qr"
        self._polling = False

    def build(self) -> ft.Column:
        return ft.Column(
            controls=[
                ft.Container(height=36),
                ft.Container(
                    content=ft.Column(
                        controls=[
                            _build_login_header(),
                            ft.Container(height=24),
                            self._build_mode_tabs(),
                            ft.Container(height=20),
                            self._build_login_content(),
                            ft.Container(height=16),
                            self.progress_bar,
                            self.progress_text,
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=0,
                    ),
                    padding=ft.Padding(left=40, right=40, top=32, bottom=32),
                    width=420,
                    bgcolor=theme.COLORS["surface"],
                    border_radius=ft.BorderRadius.all(theme.RADIUS["lg"]),
                    border=ft.Border.all(1, theme.COLORS["border_strong"]),
                ),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
        )

    def _build_mode_tabs(self) -> ft.Row:
        cookies_active = self.login_mode == "cookies"
        qr_active = self.login_mode == "qr"

        return ft.Row(
            controls=[
                ft.Button(
                    content=ft.Row(
                        [
                            ft.Icon(ft.Icons.QR_CODE_2_ROUNDED, size=14),
                            ft.Text("扫码登录", size=13),
                        ],
                        spacing=6,
                    ),
                    on_click=lambda e: self._switch_mode("qr"),
                    **(theme.button_primary() if qr_active else theme.button_ghost()),
                ),
                ft.Button(
                    content=ft.Row(
                        [
                            ft.Icon(ft.Icons.KEY_ROUNDED, size=14),
                            ft.Text("Cookies登录", size=13),
                        ],
                        spacing=6,
                    ),
                    on_click=lambda e: self._switch_mode("cookies"),
                    **(theme.button_primary() if cookies_active else theme.button_ghost()),
                ),
            ],
            spacing=6,
        )

    def _build_login_content(self) -> ft.Column:
        if self.login_mode == "cookies":
            return ft.Column(
                controls=[
                    self.cookies_input,
                    ft.Container(height=12),
                    ft.Button(
                        content=ft.Row(
                            [
                                ft.Icon(ft.Icons.LOGIN_ROUNDED, size=14),
                                ft.Text("登录", size=13, weight=ft.FontWeight.W_500),
                            ],
                            spacing=8,
                        ),
                        on_click=self._on_cookies_login,
                        **theme.button_primary(),
                    ),
                    ft.Container(height=8),
                    ft.Text(
                        "提示：在浏览器登录QQ空间后，按F12打开开发者工具，\n在Application > Cookies中复制所有Cookie值",
                        size=11,
                        color=theme.COLORS["text_muted"],
                        text_align=ft.TextAlign.CENTER,
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=0,
            )
        else:
            return ft.Column(
                controls=[
                    self.qr_code_img,
                    ft.Container(height=8),
                    self.qr_status_text,
                    ft.Container(height=12),
                    ft.Button(
                        content=ft.Row(
                            [
                                ft.Icon(ft.Icons.REFRESH_ROUNDED, size=14),
                                ft.Text("刷新二维码", size=13, weight=ft.FontWeight.W_500),
                            ],
                            spacing=8,
                        ),
                        on_click=self._on_refresh_qr,
                        **theme.button_secondary(),
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=0,
            )

    def _switch_mode(self, mode: str):
        self.login_mode = mode
        if mode == "qr":
            self.page.run_task(self._on_refresh_qr, None)

    async def _on_cookies_login(self, e):
        cookies_str = self.cookies_input.value.strip()
        if not cookies_str:
            log("[错误] 请输入Cookies", "error")
            return
        log_step("登录", "使用Cookies方式登录")
        await self._do_login(cookies_str)

    async def _do_login(self, cookies_input):
        try:
            from app.api.auth import get_user_info

            if isinstance(cookies_input, dict):
                cookies = cookies_input
            else:
                cookies = self._parse_cookies(cookies_input)

            log_step("登录验证", "正在验证登录状态...")
            user = await get_user_info(self.client, cookies)
            if not user:
                log("[错误] 登录失败：无法获取用户信息", "error")
                return

            self.qzone_data.now_login_user = user
            self.page.session.store.set("user_cookies", cookies)
            log(f"[成功] 登录成功：{user.username} (uin={user.uin})", "success")

            if self.on_login_success:
                await self.on_login_success(cookies)
        except Exception as ex:
            log_error_with_trace(f"登录失败: {ex}", ex)

    @staticmethod
    def _parse_cookies(cookies_str: str) -> dict:
        cookies = {}
        if not cookies_str:
            return cookies

        stripped = cookies_str.strip()

        if stripped.startswith("{") or stripped.startswith("["):
            import json
            try:
                data = json.loads(stripped)
                if isinstance(data, dict):
                    return data
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and "name" in item and "value" in item:
                            cookies[item["name"]] = item["value"]
                    if cookies:
                        return cookies
            except (json.JSONDecodeError, ValueError):
                pass

        lines = stripped.split("\n")
        has_tabs = any("\t" in line for line in lines if line.strip())
        if has_tabs:
            for line in lines:
                parts = line.split("\t")
                if len(parts) >= 2:
                    name = parts[0].strip()
                    value = parts[1].strip()
                    if name and not name.startswith("#"):
                        cookies[name] = value
            if cookies:
                return cookies

        if LoginPage._is_browser_export(stripped):
            return LoginPage._parse_browser_cookies(stripped)

        flat = stripped.replace("\n", ";")
        for item in flat.split(";"):
            item = item.strip()
            if "=" in item:
                key, _, value = item.partition("=")
                key = key.strip()
                value = value.strip()
                if key and value:
                    cookies[key] = value

        return cookies

    @staticmethod
    def _is_browser_export(text: str) -> bool:
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        domain_count = 0
        for line in lines:
            if line.startswith("."):
                domain_count += 1
            elif re.match(r'^[a-zA-Z0-9]([a-zA-Z0-9-]*\.)*[a-zA-Z0-9-]+\.(com|cn|net|org|io|dev|app)$', line):
                domain_count += 1
        return domain_count >= 2

    @staticmethod
    def _parse_browser_cookies(text: str) -> dict:
        cookies = {}
        lines = [l.strip() for l in text.split("\n") if l.strip()]

        def is_domain(line):
            if line.startswith("."):
                return True
            if re.match(r'^[a-zA-Z0-9]([a-zA-Z0-9-]*\.)*[a-zA-Z0-9-]+\.(com|cn|net|org|io|dev|app)$', line):
                return True
            return False

        for i, line in enumerate(lines):
            if is_domain(line) and i >= 2:
                name = lines[i - 2]
                value = lines[i - 1]
                if name and value:
                    cookies[name] = value

        return cookies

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

                if self.login_mode != "qr":
                    log("[扫码] 已切换到其他登录模式，停止轮询")
                    return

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
        if self.login_mode == "qr":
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
                content=ft.Icon(ft.Icons.QR_CODE_2_ROUNDED, size=28, color=theme.COLORS["text"]),
                width=56,
                height=56,
                border_radius=ft.BorderRadius.all(theme.RADIUS["lg"]),
                bgcolor=theme.COLORS["hover"],
                alignment=ft.Alignment.CENTER,
            ),
            ft.Container(height=16),
            ft.Text("QQ空间登录", size=22, weight=ft.FontWeight.W_700, color=theme.COLORS["text_primary"]),
            ft.Container(height=4),
            ft.Text("选择登录方式获取数据", size=13, color=theme.COLORS["text_secondary"]),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=0,
    )
