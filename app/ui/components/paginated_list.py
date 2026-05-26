from __future__ import annotations

import traceback
from typing import Callable, Optional

import flet as ft
import httpx

from app.models import Message, QzoneData, User, Video
from app.services.exporter import ExportService
from app.ui.theme import theme
from app.utils.clipboard import copy_to_clipboard
from app.utils.logger import log


class PaginatedList(ft.Column):
    def __init__(
        self,
        data: list,
        qzone_data: QzoneData,
        items_per_page: int = 5,
        title: str = "列表",
        on_save_image: Optional[Callable] = None,
        on_save_video: Optional[Callable] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ):
        super().__init__()
        self.data = data
        self.qzone_data = qzone_data
        self.items_per_page = items_per_page
        self.title = title
        self.current_page = 1
        self.total_pages = max((len(data) - 1) // items_per_page + 1, 1)
        self.on_save_image = on_save_image
        self.on_save_video = on_save_video
        self.http_client = http_client

        self.content_area = ft.Column(spacing=8, expand=True, scroll=ft.ScrollMode.AUTO)
        self.page_info = ft.Text(size=12, color=theme.COLORS["text_secondary"])
        self.page_input = ft.TextField(
            label="跳转",
            width=60,
            height=32,
            text_size=12,
            text_align=ft.TextAlign.CENTER,
            border_radius=ft.border_radius.all(theme.RADIUS["sm"]),
            border_color=theme.COLORS["border_strong"],
            focused_border_color=theme.COLORS["blue"],
            bgcolor=theme.COLORS["surface"],
            cursor_color=theme.COLORS["blue"],
        )

        export_items = [
            ft.PopupMenuItem(content=ft.Text("导出 JSON", size=13), on_click=self._export_json),
            ft.PopupMenuItem(content=ft.Text("导出 Excel", size=13), on_click=self._export_excel),
            ft.PopupMenuItem(content=ft.Text("导出 Markdown", size=13), on_click=self._export_markdown),
        ]
        if self.data and len(self.data) > 0 and isinstance(self.data[0], Message):
            export_items.append(ft.PopupMenuItem(content=ft.Text("导出 HTML", size=13), on_click=self._export_html))
            export_items.append(ft.PopupMenuItem(content=ft.Text("导出 Hexo (仅链接)", size=13), on_click=self._export_hexo))
            export_items.append(
                ft.PopupMenuItem(
                    content=ft.Text("导出 Hexo 博客 (下载图片/视频)", size=13),
                    on_click=lambda e: self.page.run_task(self._export_hexo_full),
                )
            )

        export_control = ft.PopupMenuButton(
            icon=ft.Icons.FILE_UPLOAD_OUTLINED,
            items=export_items,
            tooltip="导出数据",
            icon_size=18,
            icon_color=theme.COLORS["text_secondary"],
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=theme.RADIUS["md"]),
                padding=8,
                elevation={ft.ControlState.DEFAULT: 0},
                bgcolor={
                    ft.ControlState.DEFAULT: theme.COLORS["surface"],
                    ft.ControlState.HOVERED: theme.COLORS["hover"],
                },
                animation_duration=theme.TRANSITION_MS,
            ),
        )

        header = ft.Container(
            content=ft.Row(
                controls=[
                    theme.page_title(self.title),
                    ft.Container(expand=True),
                    export_control,
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

        pagination = ft.Container(
            content=ft.Row(
                [
                    ft.IconButton(
                        icon=ft.Icons.CHEVRON_LEFT_ROUNDED,
                        on_click=self._prev_page,
                        icon_size=18,
                        icon_color=theme.COLORS["text_primary"],
                        **theme.icon_button(),
                    ),
                    self.page_info,
                    ft.IconButton(
                        icon=ft.Icons.CHEVRON_RIGHT_ROUNDED,
                        on_click=self._next_page,
                        icon_size=18,
                        icon_color=theme.COLORS["text_primary"],
                        **theme.icon_button(),
                    ),
                    ft.Container(width=12),
                    self.page_input,
                    ft.Button(
                        content=ft.Text("跳转", size=12, weight=ft.FontWeight.W_500),
                        on_click=self._jump_to_page,
                        **theme.button_secondary(),
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding(top=12, bottom=6, left=0, right=0),
        )

        self.controls = [
            header,
            ft.Container(content=self.content_area, expand=True),
            pagination,
        ]
        self.expand = True

    def did_mount(self):
        self._update_page()

    def _jump_to_page(self, _):
        try:
            target = int(self.page_input.value)
            if 1 <= target <= self.total_pages:
                self.current_page = target
                self._update_page()
            else:
                log("请输入有效的页码", "error")
        except ValueError:
            log("请输入有效的页码", "error")

    def _prev_page(self, _):
        if self.current_page > 1:
            self.current_page -= 1
            self._update_page()

    def _next_page(self, _):
        if self.current_page < self.total_pages:
            self.current_page += 1
            self._update_page()

    def _update_page(self):
        self._load_page_data()
        self.page_info.value = f"{self.current_page} / {self.total_pages}"
        self.update()

    def _load_page_data(self):
        start = (self.current_page - 1) * self.items_per_page
        end = start + self.items_per_page
        page_data = self.data[start:end]

        self.content_area.controls.clear()
        if not page_data:
            empty_hints = {
                "留言列表": "留言板暂无数据，可能未开启留言板功能",
                "转发列表": "暂无转发记录",
                "其他列表": "暂无其他类型记录",
                "好友列表": "暂无好友数据\n（好友接口可能被限制，获取说说后会从评论中自动补充）",
                "说说列表": "暂无说说记录",
            }
            hint = empty_hints.get(self.title, "暂无数据")
            self.content_area.controls.append(
                ft.Container(
                    content=theme.empty_state(ft.Icons.INBOX_OUTLINED, hint),
                    alignment=ft.Alignment.CENTER,
                    padding=40,
                )
            )
            return

        for item in page_data:
            if isinstance(item, User):
                self.content_area.controls.append(self._build_user_card(item))
            elif isinstance(item, Message):
                self.content_area.controls.append(self._build_message_card(item))

    def _build_user_card(self, user: User) -> ft.Container:
        try:
            return ft.Container(
                content=ft.Row(
                    controls=[
                        ft.Container(
                            content=ft.Image(src=user.avatar_url, fit=ft.BoxFit.COVER, border_radius=ft.border_radius.all(theme.RADIUS["pill"])),
                            width=40,
                            height=40,
                            border_radius=ft.border_radius.all(theme.RADIUS["pill"]),
                            bgcolor=theme.COLORS["background"],
                            alignment=ft.Alignment.CENTER,
                            border=ft.Border.all(1, theme.COLORS["border_strong"]),
                        ),
                        ft.Column(
                            controls=[
                                ft.Text(user.username, size=14, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                                ft.Text(f"QQ: {user.uin}", size=12, color=theme.COLORS["text_secondary"]),
                                ft.Text(user.link, size=12, color=theme.COLORS["blue"]),
                            ],
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=2,
                            expand=True,
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=12,
                ),
                padding=theme.SPACING["lg"],
                **theme.block_card(),
            )
        except Exception as ex:
            log(f"构建用户卡片失败 (uin={user.uin}): {ex}", "error")
            log(f"错误详情:\n{traceback.format_exc()}", "error")
            return ft.Container(
                content=ft.Text(f"用户卡片加载失败: {user.username} ({user.uin})", size=13, color=theme.COLORS["error"]),
                padding=theme.SPACING["lg"],
                **theme.block_card(),
            )

    def _build_message_card(self, msg: Message) -> ft.Container:
        try:
            return self._build_message_card_impl(msg)
        except Exception as ex:
            log(f"构建消息卡片失败 (tid={getattr(msg, 'topic_id', '?')}): {ex}", "error")
            log(f"错误详情:\n{traceback.format_exc()}", "error")
            return ft.Container(
                content=ft.Text(f"消息卡片加载失败: {ex}", size=13, color=theme.COLORS["error"]),
                padding=theme.SPACING["lg"],
                **theme.block_card(),
            )

    def _build_message_card_impl(self, msg: Message) -> ft.Container:
        avatar_col = []
        if msg.user:
            avatar_col.append(
                ft.Container(
                    content=ft.Image(src=msg.user.avatar_url, fit=ft.BoxFit.COVER, border_radius=ft.border_radius.all(theme.RADIUS["pill"])),
                    width=34,
                    height=34,
                    border_radius=ft.border_radius.all(theme.RADIUS["pill"]),
                    bgcolor=theme.COLORS["background"],
                    alignment=ft.Alignment.CENTER,
                    border=ft.Border.all(1, theme.COLORS["border_strong"]),
                )
            )

        col_controls = [
            ft.Row(
                controls=[
                    ft.Text(msg.user.username if msg.user else "未知", size=14, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                    ft.Icon(ft.Icons.SCHEDULE_ROUNDED, size=13, color=theme.COLORS["text_muted"]),
                    ft.Text(f"{msg.time}", size=13, color=theme.COLORS["text_secondary"]),
                ],
                spacing=6,
            ),
            ft.Text(msg.content or "", size=14, color=theme.COLORS["text_primary"], selectable=True),
        ]

        if msg.images:
            img_controls = []
            for img_url in msg.images:
                if not img_url or "http" not in img_url:
                    continue

                def _show_img(_, url=img_url):
                    dlg = ft.AlertDialog(
                        modal=False,
                        title=ft.Text("查看大图"),
                        content=ft.Image(src=url, height=520, fit=ft.BoxFit.FIT_HEIGHT),
                    )
                    self.page.show_dialog(dlg)

                img_menu = ft.PopupMenuButton(
                    content=ft.Container(
                        content=ft.Image(src=img_url, fit=ft.BoxFit.COVER, width=110, height=110, border_radius=ft.border_radius.all(theme.RADIUS["sm"])),
                        border_radius=ft.border_radius.all(theme.RADIUS["sm"]),
                        border=ft.Border.all(1, theme.COLORS["border_strong"]),
                        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                    ),
                    items=[
                        ft.PopupMenuItem(content=ft.Text("复制链接", size=13), on_click=lambda _, url=img_url: copy_to_clipboard(url)),
                        ft.PopupMenuItem(
                            content=ft.Text("保存图片", size=13),
                            on_click=lambda _, url=img_url, t=msg.time: (
                                self.on_save_image(url, str(t) if t else "unknown") if self.on_save_image else None
                            ),
                        ),
                        ft.PopupMenuItem(content=ft.Text("查看大图", size=13), on_click=_show_img),
                    ],
                    tooltip="图片操作",
                )
                img_controls.append(img_menu)

            if img_controls:
                img_row = ft.Row(
                    controls=img_controls,
                    spacing=6,
                    wrap=True,
                )
                col_controls.append(img_row)
                if len(msg.images) > 9:
                    col_controls.append(
                        ft.Text(f"共 {len(msg.images)} 张图片", size=11, color=theme.COLORS["text_muted"]),
                    )

        if msg.videos:
            video_controls = []
            for idx, video in enumerate(msg.videos):
                vid_url: str = video.url if isinstance(video, Video) else str(video)
                vid_title = video.title if isinstance(video, Video) and video.title else f"视频 {idx + 1}"
                vid_cover = video.cover if isinstance(video, Video) and video.cover else ""
                vid_duration = video.duration if isinstance(video, Video) and video.duration else 0

                if not vid_url or "http" not in vid_url:
                    continue

                def _open_video(_, url=vid_url):
                    import webbrowser
                    webbrowser.open(url)

                def _save_video(_, url=vid_url, t=msg.time, i=idx, title=vid_title):
                    if self.on_save_video:
                        time_str = str(t) if t else "unknown"
                        filename = f"{title}_{time_str}_{i}".replace(" ", "_").replace(":", "-")
                        self.on_save_video(url, filename)

                video_content_controls = []

                if vid_cover:
                    video_content_controls.append(
                        ft.Container(
                            content=ft.Image(src=vid_cover, fit=ft.BoxFit.COVER, width=110, height=110, border_radius=ft.border_radius.all(theme.RADIUS["sm"])),
                            width=110,
                            height=110,
                            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                        )
                    )
                else:
                    video_content_controls.append(
                        ft.Container(
                            content=ft.Icon(ft.Icons.SLOW_MOTION_VIDEO_ROUNDED, size=110, color=theme.COLORS["text_muted"]),
                            alignment=ft.Alignment.CENTER,
                        )
                    )

                video_content_controls.append(
                    ft.Container(
                        content=ft.Icon(ft.Icons.PLAY_CIRCLE_FILL_ROUNDED, size=26, color=ft.Colors.with_opacity(0.9, ft.Colors.WHITE)),
                        alignment=ft.Alignment.CENTER,
                    ),
                )

                vid_info_row = []
                if vid_title:
                    vid_info_row.append(ft.Text(vid_title[:20] + ("..." if len(vid_title) > 20 else ""), size=10, color=ft.Colors.with_opacity(0.8, ft.Colors.WHITE), weight=ft.FontWeight.W_500))
                if vid_duration > 0:
                    minutes, seconds = divmod(vid_duration, 60)
                    duration_text = f"{minutes:02d}:{seconds:02d}"
                    vid_info_row.append(ft.Text(duration_text, size=10, color=ft.Colors.with_opacity(0.8, ft.Colors.WHITE)))

                if vid_info_row:
                    video_content_controls.append(
                        ft.Container(
                            content=ft.Row(controls=vid_info_row, spacing=6),
                            alignment=ft.Alignment.BOTTOM_LEFT,
                            margin=ft.Margin(left=7, right=7, top=0, bottom=7),
                        )
                    )

                vid_menu = ft.PopupMenuButton(
                    content=ft.Container(
                        content=ft.Stack(
                            controls=video_content_controls,  # type: ignore[arg-type]
                            width=110,
                            height=110,
                        ),
                        border_radius=ft.border_radius.all(theme.RADIUS["sm"]),
                        border=ft.Border.all(1, theme.COLORS["border_strong"]),
                        bgcolor=ft.Colors.with_opacity(0.08, theme.COLORS["text"]),
                        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                    ),
                    items=[
                        ft.PopupMenuItem(content=ft.Text(f"播放: {vid_title}", size=13), on_click=_open_video),
                        ft.PopupMenuItem(content=ft.Text("下载视频", size=13), on_click=_save_video),
                        ft.PopupMenuItem(content=ft.Text("复制链接", size=13), on_click=lambda _, url=vid_url: copy_to_clipboard(url)),
                    ],
                    tooltip=f"视频: {vid_title}",
                )
                video_controls.append(vid_menu)

            if video_controls:
                vid_row = ft.Row(
                    controls=video_controls,
                    spacing=6,
                    wrap=True,
                )
                col_controls.append(vid_row)

        if msg.comments:
            comment_controls = self._build_comment_tree(msg.comments)
            col_controls.extend(comment_controls)

        main_content = ft.Column(controls=col_controls, spacing=8, expand=True)

        row_controls = [*avatar_col, main_content] if avatar_col else [main_content]

        return ft.Container(
            content=ft.Row(controls=row_controls, vertical_alignment=ft.CrossAxisAlignment.START, spacing=12),  # type: ignore[arg-type]
            padding=theme.SPACING["lg"],
            **theme.block_card(),
        )

    def _build_comment_tree(self, comments: list) -> list:
        controls = []

        for c in comments:
            if not c.content:
                continue

            comment_col = ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Icon(ft.Icons.CHAT_BUBBLE_OUTLINE_ROUNDED, size=12, color=theme.COLORS["blue"]),
                            ft.Text(c.display_text(), size=13, color=theme.COLORS["blue"], weight=ft.FontWeight.W_400, selectable=True),
                        ],
                        spacing=5,
                    ),
                ],
                spacing=2,
            )

            if c.children:
                for child in c.children:
                    if not child.content:
                        continue
                    comment_col.controls.append(
                        ft.Container(
                            content=ft.Row(
                                controls=[
                                    ft.Icon(ft.Icons.SUBDIRECTORY_ARROW_RIGHT_ROUNDED, size=11, color=theme.COLORS["purple"]),
                                    ft.Text(child.display_text(), size=12, color=theme.COLORS["purple"], weight=ft.FontWeight.W_400, selectable=True),
                                ],
                                spacing=4,
                            ),
                            margin=ft.Margin(top=2, left=16, right=0, bottom=0),
                        )
                    )

                    if child.children:
                        for grandchild in child.children:
                            if not grandchild.content:
                                continue
                            comment_col.controls.append(
                                ft.Container(
                                    content=ft.Row(
                                        controls=[
                                            ft.Icon(ft.Icons.SUBDIRECTORY_ARROW_RIGHT_ROUNDED, size=10, color=theme.COLORS["text_muted"]),
                                            ft.Text(grandchild.display_text(), size=12, color=theme.COLORS["text_muted"], weight=ft.FontWeight.W_400, selectable=True),
                                        ],
                                        spacing=4,
                                    ),
                                    margin=ft.Margin(top=2, left=32, right=0, bottom=0),
                                )
                            )

            controls.append(
                ft.Container(
                    content=comment_col,
                    margin=ft.Margin(top=6, left=0, right=0, bottom=0),
                )
            )

        return controls

    def _export_json(self, _):
        try:
            ExportService.export_json(self.qzone_data, self.data, self.title)
        except Exception as ex:
            log(f"导出JSON失败: {ex}", "error")

    def _export_excel(self, _):
        try:
            ExportService.export_excel(self.qzone_data, self.data, self.title)
        except Exception as ex:
            log(f"导出Excel失败: {ex}", "error")

    def _export_markdown(self, _):
        try:
            ExportService.export_markdown(self.qzone_data, self.data, self.title)
        except Exception as ex:
            log(f"导出Markdown失败: {ex}", "error")

    def _export_html(self, _):
        try:
            ExportService.export_html(self.qzone_data, self.data, self.title)
        except Exception as ex:
            log(f"导出HTML失败: {ex}", "error")

    def _export_hexo(self, _):
        try:
            ExportService.export_hexo_markdown(self.qzone_data, self.data)
            log("Hexo导出完成（仅链接版本）", "success")
        except Exception as ex:
            log(f"导出Hexo失败: {ex}", "error")

    async def _export_hexo_full(self):
        log("开始Hexo博客导出（含图片/视频下载），请耐心等待...", "info")
        try:
            await ExportService.export_hexo_markdown_full(
                self.qzone_data,
                self.data,
                self.http_client,
                True,
            )
        except Exception as ex:
            log(f"导出Hexo博客失败: {ex}", "error")
            log(f"错误详情:\n{traceback.format_exc()}", "error")
