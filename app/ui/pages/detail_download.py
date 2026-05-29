from __future__ import annotations

import traceback
from typing import Optional

import flet as ft
import httpx

from app.models import QzoneData
from app.services.detail_downloader import DetailDownloader
from app.ui.theme import theme
from app.utils.logger import log


def create_detail_download_page(
    page: ft.Page,
    qzone_data: QzoneData,
    client: httpx.AsyncClient,
    cookies: dict,
) -> ft.Column:
    try:
        return _create_detail_download_impl(page, qzone_data, client, cookies)
    except Exception as ex:
        log(f"构建详情下载页面失败: {ex}", "error")
        log(f"错误详情:\n{traceback.format_exc()}", "error")
        return theme.error_state("页面加载出错", str(ex))


def _create_detail_download_impl(
    page: ft.Page,
    qzone_data: QzoneData,
    client: httpx.AsyncClient,
    cookies: dict,
) -> ft.Column:
    if not qzone_data.messages:
        return theme.empty_state(
            ft.Icons.INFO_OUTLINE_ROUNDED,
            "暂无数据",
            "请先获取说说数据后再使用此功能",
        )

    downloader = DetailDownloader(qzone_data, client, cookies)
    stats = downloader.get_progress_stats()

    progress_text = ft.Ref[ft.Text]()
    status_text = ft.Ref[ft.Text]()
    progress_bar = ft.Ref[ft.ProgressBar]()
    download_btn = ft.Ref[ft.Button]()
    reset_btn = ft.Ref[ft.Button]()

    is_running = False

    def _update_stats():
        nonlocal stats
        stats = downloader.get_progress_stats()
        if progress_text.current:
            progress_text.current.value = (
                f"总截断: {stats['total_truncated']} 条 | "
                f"已完成: {stats['completed']} 条 | "
                f"剩余: {stats['remaining']} 条"
            )
            progress_text.current.update()

    def _on_progress(current: int, total: int, msg: str):
        if progress_bar.current and status_text.current:
            progress = current / total if total > 0 else 0
            progress_bar.current.value = progress
            status_text.current.value = f"{msg} ({current}/{total})"
            progress_bar.current.update()
            status_text.current.update()

    async def _start_download(e):
        nonlocal is_running
        if is_running:
            return
        is_running = True

        if download_btn.current:
            download_btn.current.disabled = True
            download_btn.current.update()
        if reset_btn.current:
            reset_btn.current.disabled = True
            reset_btn.current.update()

        try:
            result = await downloader.download_details(
                max_count=0,
                delay=1.5,
                progress_callback=_on_progress,
            )

            if status_text.current:
                status_text.current.value = (
                    f"下载完成: 成功 {result['downloaded']} 条, "
                    f"失败 {result['failed']} 条, 跳过 {result['skipped']} 条"
                )
                status_text.current.update()

            _update_stats()

            if result['downloaded'] > 0:
                log("详情下载完成，数据已更新", "success")
        except Exception as ex:
            log(f"详情下载失败: {ex}", "error")
            if status_text.current:
                status_text.current.value = f"下载失败: {str(ex)}"
                status_text.current.update()
        finally:
            is_running = False
            if download_btn.current:
                download_btn.current.disabled = False
                download_btn.current.update()
            if reset_btn.current:
                reset_btn.current.disabled = False
                reset_btn.current.update()
            if progress_bar.current:
                progress_bar.current.value = 0
                progress_bar.current.update()

    def _reset_progress(e):
        downloader.reset_progress()
        _update_stats()
        if status_text.current:
            status_text.current.value = "已重置进度，可以重新下载"
            status_text.current.update()
        log("已重置详情下载进度", "info")

    _update_stats()

    return ft.Column(
        controls=[
            theme.page_title("补全截断说说"),
            ft.Container(height=8),
            theme.page_subtitle("检测本地数据中被截断的说说，并增量下载完整内容"),
            ft.Container(height=24),
            ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Icon(
                                    ft.Icons.DATA_OBJECT_ROUNDED,
                                    size=20,
                                    color=theme.COLORS["blue"],
                                ),
                                ft.Text(
                                    "数据统计",
                                    size=15,
                                    weight=ft.FontWeight.W_600,
                                    color=theme.COLORS["text_primary"],
                                ),
                            ],
                            spacing=8,
                        ),
                        ft.Container(height=12),
                        ft.Text(
                            ref=progress_text,
                            size=13,
                            color=theme.COLORS["text_secondary"],
                        ),
                    ],
                    spacing=0,
                ),
                padding=theme.SPACING["xl"],
                **theme.card(radius="lg"),
            ),
            ft.Container(height=16),
            ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Icon(
                                    ft.Icons.DOWNLOAD_ROUNDED,
                                    size=20,
                                    color=theme.COLORS["teal"],
                                ),
                                ft.Text(
                                    "下载进度",
                                    size=15,
                                    weight=ft.FontWeight.W_600,
                                    color=theme.COLORS["text_primary"],
                                ),
                            ],
                            spacing=8,
                        ),
                        ft.Container(height=12),
                        ft.ProgressBar(
                            ref=progress_bar,
                            value=0,
                            bgcolor=theme.COLORS["hover"],
                            color=theme.COLORS["teal"],
                        ),
                        ft.Container(height=8),
                        ft.Text(
                            ref=status_text,
                            size=12,
                            color=theme.COLORS["text_secondary"],
                        ),
                    ],
                    spacing=0,
                ),
                padding=theme.SPACING["xl"],
                **theme.card(radius="lg"),
            ),
            ft.Container(height=16),
            ft.Row(
                controls=[
                    ft.Button(
                        ref=download_btn,
                        content=ft.Row(
                            [
                                ft.Icon(ft.Icons.PLAY_ARROW_ROUNDED, size=16),
                                ft.Text("开始补全", size=13),
                            ],
                            spacing=8,
                        ),
                        on_click=lambda e: page.run_task(_start_download, e),
                        **theme.button_primary(),
                    ),
                    ft.Button(
                        ref=reset_btn,
                        content=ft.Row(
                            [
                                ft.Icon(ft.Icons.RESTORE_ROUNDED, size=16),
                                ft.Text("重置进度", size=13),
                            ],
                            spacing=8,
                        ),
                        on_click=_reset_progress,
                        **theme.button_secondary(),
                    ),
                ],
                spacing=12,
            ),
            ft.Container(height=16),
            theme.callout(
                "提示：每次请求间隔 1.5 秒以避免触发限流。支持断点续传，可随时停止并继续。",
                icon=ft.Icons.INFO_OUTLINE_ROUNDED,
                color=theme.COLORS["blue"],
                variant="light",
            ),
        ],
        expand=True,
        scroll=ft.ScrollMode.AUTO,
    )
