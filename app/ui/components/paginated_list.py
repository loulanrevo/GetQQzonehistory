from __future__ import annotations

import traceback
import re
from typing import Callable, Optional

import flet as ft
import httpx

from app.models import Message, QzoneData, User, Video
from app.services.exporter import ExportService
from app.ui.theme import theme
from app.utils.clipboard import copy_to_clipboard
from app.utils.image_cache import ImageCache
from app.utils.logger import log


_QZONE_EMOJI_PATTERN = re.compile(r"\[em\](e?\d+)\[/em\]")
_QZONE_EMOJI_FALLBACKS = {
    "e400856": "🥲",
    "e100": "😊",
    "e101": "😢",
    "e102": "😆",
    "e103": "😳",
    "e104": "😱",
    "e105": "😎",
    "e106": "😴",
    "e107": "😡",
    "e108": "😜",
}


def _format_display_text(text: str | None) -> str:
    if not text:
        return ""

    def _replace_emoji(match: re.Match) -> str:
        code = match.group(1)
        return _QZONE_EMOJI_FALLBACKS.get(code, " [表情] ")

    text = _QZONE_EMOJI_PATTERN.sub(_replace_emoji, text)
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def _selectable_body_text(text: str | None, size: int = 14, color: str | None = None, expand: bool = False) -> ft.Text:
    return ft.Text(
        _format_display_text(text),
        size=size,
        color=color or theme.COLORS["text_primary"],
        selectable=True,
        expand=expand,
        no_wrap=False,
    )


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
        if http_client:
            ImageCache.set_client(http_client)

        self.content_area = ft.Column(spacing=8, expand=True, scroll=ft.ScrollMode.AUTO)
        self.page_info = ft.Text(size=12, color=theme.COLORS["text_secondary"])
        self.page_input = ft.TextField(
            label="跳转",
            width=60,
            height=32,
            text_size=12,
            text_align=ft.TextAlign.CENTER,
            border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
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
            avatar_img = ft.Image(
                src=user.avatar_url,
                fit=ft.BoxFit.COVER,
                border_radius=ft.BorderRadius.all(theme.RADIUS["pill"]),
                error_content=ft.Container(
                    content=ft.Icon(ft.Icons.PERSON_OUTLINE_ROUNDED, size=20, color=theme.COLORS["text_muted"]),
                    width=40,
                    height=40,
                    alignment=ft.Alignment.CENTER,
                    bgcolor=theme.COLORS["background"],
                    border_radius=ft.BorderRadius.all(theme.RADIUS["pill"]),
                ),
            )
            return ft.Container(
                content=ft.Row(
                    controls=[
                        ft.Container(
                            content=avatar_img,
                            width=40,
                            height=40,
                            border_radius=ft.BorderRadius.all(theme.RADIUS["pill"]),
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
            avatar_img = ft.Image(
                src=msg.user.avatar_url,
                fit=ft.BoxFit.COVER,
                border_radius=ft.BorderRadius.all(theme.RADIUS["pill"]),
                error_content=ft.Container(
                    content=ft.Icon(ft.Icons.PERSON_OUTLINE_ROUNDED, size=16, color=theme.COLORS["text_muted"]),
                    width=34,
                    height=34,
                    alignment=ft.Alignment.CENTER,
                    bgcolor=theme.COLORS["background"],
                    border_radius=ft.BorderRadius.all(theme.RADIUS["pill"]),
                ),
            )
            avatar_col.append(
                ft.Container(
                    content=avatar_img,
                    width=34,
                    height=34,
                    border_radius=ft.BorderRadius.all(theme.RADIUS["pill"]),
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
            _selectable_body_text(msg.content, size=14, color=theme.COLORS["text_primary"]),
        ]

        if msg.images:
            img_controls = []
            valid_img_count = 0
            for img_url in msg.images:
                if not img_url or not (img_url.startswith("http://") or img_url.startswith("https://")):
                    continue
                valid_img_count += 1

                def _show_img(_, url=img_url):
                    dlg = ft.AlertDialog(
                        modal=False,
                        title=ft.Text("查看大图"),
                        content=ft.Image(src=url, height=520, fit=ft.BoxFit.FIT_HEIGHT),
                    )
                    self.page.show_dialog(dlg)

                status_badge = ft.Container(
                    content=ft.Text("", size=9, color="#FFFFFF", weight=ft.FontWeight.W_600),
                    bgcolor=ft.Colors.TRANSPARENT,
                    border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                    padding=ft.Padding(left=4, right=4, top=2, bottom=2),
                    visible=False,
                    alignment=ft.Alignment.TOP_RIGHT,
                )

                img_widget = ft.Image(
                    src=img_url,
                    fit=ft.BoxFit.COVER,
                    width=110,
                    height=110,
                    border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                    error_content=ft.Stack(
                        controls=[
                            ft.Container(
                                content=ft.Icon(ft.Icons.BROKEN_IMAGE_ROUNDED, size=32, color=theme.COLORS["text_muted"]),
                                width=110,
                                height=110,
                                alignment=ft.Alignment.CENTER,
                                bgcolor=theme.COLORS["surface"],
                                border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                            ),
                            ft.Container(
                                content=ft.Text("显示失败", size=9, color="#FFFFFF", weight=ft.FontWeight.W_600),
                                bgcolor=theme.COLORS["warning"],
                                border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                                padding=ft.Padding(left=4, right=4, top=2, bottom=2),
                                alignment=ft.Alignment.TOP_RIGHT,
                                margin=ft.Margin(top=4, right=4, left=0, bottom=0),
                            ),
                        ],
                        width=110,
                        height=110,
                    ),
                )

                img_stack = ft.Stack(
                    controls=[
                        ft.Container(
                            content=img_widget,
                            border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                            border=ft.Border.all(1, theme.COLORS["border_strong"]),
                            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                            width=110,
                            height=110,
                        ),
                        ft.Container(
                            content=status_badge,
                            alignment=ft.Alignment.TOP_RIGHT,
                            padding=ft.Padding(top=4, right=4, left=0, bottom=0),
                        ),
                    ],
                    width=110,
                    height=110,
                )

                img_menu = ft.PopupMenuButton(
                    content=img_stack,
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

                if self.http_client:
                    async def _load_cached_image(url=img_url, widget=img_widget, badge=status_badge):
                        try:
                            result = await ImageCache.get_image_path(url)
                            if result.is_cached and widget.page:
                                widget.src = result.path
                                widget.update()
                            elif not result.download_success and badge.page:
                                badge.content.value = "下载失败"
                                badge.bgcolor = theme.COLORS["error"]
                                badge.visible = True
                                badge.update()
                        except Exception:
                            pass
                    self.page.run_task(_load_cached_image, img_url, img_widget, status_badge)

            if img_controls:
                img_row = ft.Row(
                    controls=img_controls,
                    spacing=6,
                    wrap=True,
                )
                col_controls.append(img_row)
                if valid_img_count > 9:
                    col_controls.append(
                        ft.Text(f"共 {valid_img_count} 张图片", size=11, color=theme.COLORS["text_muted"]),
                    )

        if msg.videos:
            video_controls = []
            for idx, video in enumerate(msg.videos):
                vid_url: str = video.url if isinstance(video, Video) else str(video)
                vid_title = video.title if isinstance(video, Video) and video.title else f"视频 {idx + 1}"
                vid_cover = video.cover if isinstance(video, Video) and video.cover else ""
                vid_duration = video.duration if isinstance(video, Video) and video.duration else 0

                if not vid_url or not (vid_url.startswith("http://") or vid_url.startswith("https://")):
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
                            content=ft.Image(
                                src=vid_cover,
                                fit=ft.BoxFit.COVER,
                                width=110,
                                height=110,
                                border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                                error_content=ft.Container(
                                    content=ft.Icon(ft.Icons.SLOW_MOTION_VIDEO_ROUNDED, size=48, color=theme.COLORS["text_muted"]),
                                    width=110,
                                    height=110,
                                    alignment=ft.Alignment.CENTER,
                                    bgcolor=theme.COLORS["surface"],
                                    border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                                ),
                            ),
                            width=110,
                            height=110,
                            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                        )
                    )
                else:
                    video_content_controls.append(
                        ft.Container(
                            content=ft.Icon(ft.Icons.SLOW_MOTION_VIDEO_ROUNDED, size=48, color=theme.COLORS["text_muted"]),
                            width=110,
                            height=110,
                            alignment=ft.Alignment.CENTER,
                            bgcolor=theme.COLORS["surface"],
                            border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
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
                        border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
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

    def _build_comment_images(self, comment) -> list:
        """构建评论中的图片控件列表。"""
        if not comment.images:
            return []

        img_controls = []
        for img_url in comment.images:
            if not img_url or not (img_url.startswith("http://") or img_url.startswith("https://")):
                continue

            def _show_img(_, url=img_url):
                dlg = ft.AlertDialog(
                    modal=False,
                    title=ft.Text("查看大图"),
                    content=ft.Image(src=url, height=520, fit=ft.BoxFit.FIT_HEIGHT),
                )
                self.page.show_dialog(dlg)

            status_badge = ft.Container(
                content=ft.Text("", size=8, color="#FFFFFF", weight=ft.FontWeight.W_600),
                bgcolor=ft.Colors.TRANSPARENT,
                border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                padding=ft.Padding(left=3, right=3, top=1, bottom=1),
                visible=False,
                alignment=ft.Alignment.TOP_RIGHT,
            )

            img_widget = ft.Image(
                src=img_url,
                fit=ft.BoxFit.COVER,
                width=60,
                height=60,
                border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                error_content=ft.Stack(
                    controls=[
                        ft.Container(
                            content=ft.Icon(ft.Icons.BROKEN_IMAGE_ROUNDED, size=20, color=theme.COLORS["text_muted"]),
                            width=60,
                            height=60,
                            alignment=ft.Alignment.CENTER,
                            bgcolor=theme.COLORS["surface"],
                            border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                        ),
                        ft.Container(
                            content=ft.Text("显示失败", size=8, color="#FFFFFF", weight=ft.FontWeight.W_600),
                            bgcolor=theme.COLORS["warning"],
                            border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                            padding=ft.Padding(left=3, right=3, top=1, bottom=1),
                            alignment=ft.Alignment.TOP_RIGHT,
                            margin=ft.Margin(top=2, right=2, left=0, bottom=0),
                        ),
                    ],
                    width=60,
                    height=60,
                ),
            )

            img_stack = ft.Stack(
                controls=[
                    ft.Container(
                        content=img_widget,
                        border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                        border=ft.Border.all(1, theme.COLORS["border_strong"]),
                        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                        width=60,
                        height=60,
                    ),
                    ft.Container(
                        content=status_badge,
                        alignment=ft.Alignment.TOP_RIGHT,
                        padding=ft.Padding(top=2, right=2, left=0, bottom=0),
                    ),
                ],
                width=60,
                height=60,
            )

            img_menu = ft.PopupMenuButton(
                content=img_stack,
                items=[
                    ft.PopupMenuItem(content=ft.Text("复制链接", size=12), on_click=lambda _, url=img_url: copy_to_clipboard(url)),
                    ft.PopupMenuItem(content=ft.Text("查看大图", size=12), on_click=_show_img),
                ],
                tooltip="图片操作",
            )
            img_controls.append(img_menu)

            if self.http_client:
                async def _load_cached_image(url=img_url, widget=img_widget, badge=status_badge):
                    try:
                        result = await ImageCache.get_image_path(url)
                        if result.is_cached and widget.page:
                            widget.src = result.path
                            widget.update()
                        elif not result.download_success and badge.page:
                            badge.content.value = "下载失败"
                            badge.bgcolor = theme.COLORS["error"]
                            badge.visible = True
                            badge.update()
                    except Exception:
                        pass
                self.page.run_task(_load_cached_image, img_url, img_widget, status_badge)

        return img_controls

    def _build_comment_tree(self, comments: list) -> list:
        controls = []

        for c in comments:
            if not c.content and not c.images:
                continue

            comment_controls: list = []

            if c.content:
                comment_controls.append(
                    ft.Row(
                        controls=[
                            ft.Icon(ft.Icons.CHAT_BUBBLE_OUTLINE_ROUNDED, size=12, color=theme.COLORS["blue"]),
                            _selectable_body_text(c.display_text(), size=13, color=theme.COLORS["blue"], expand=True),
                        ],
                        spacing=5,
                    ),
                )

            # 添加评论图片
            comment_images = self._build_comment_images(c)
            if comment_images:
                comment_controls.append(
                    ft.Row(
                        controls=comment_images,
                        spacing=4,
                        wrap=True,
                    ),
                )

            comment_col = ft.Column(
                controls=comment_controls,
                spacing=2,
            )

            if c.children:
                for child in c.children:
                    if not child.content and not child.images:
                        continue

                    child_controls: list = []

                    if child.content:
                        child_controls.append(
                            ft.Row(
                                controls=[
                                    ft.Icon(ft.Icons.SUBDIRECTORY_ARROW_RIGHT_ROUNDED, size=11, color=theme.COLORS["purple"]),
                                    _selectable_body_text(child.display_text(), size=12, color=theme.COLORS["purple"], expand=True),
                                ],
                                spacing=4,
                            ),
                        )

                    # 添加子评论图片
                    child_images = self._build_comment_images(child)
                    if child_images:
                        child_controls.append(
                            ft.Container(
                                content=ft.Row(
                                    controls=child_images,
                                    spacing=4,
                                    wrap=True,
                                ),
                                margin=ft.Margin(top=2, left=16, right=0, bottom=0),
                            ),
                        )

                    if child_controls:
                        comment_col.controls.append(
                            ft.Container(
                                content=ft.Column(controls=child_controls, spacing=2),
                                margin=ft.Margin(top=2, left=16, right=0, bottom=0),
                            )
                        )

                    if child.children:
                        for grandchild in child.children:
                            if not grandchild.content and not grandchild.images:
                                continue

                            grandchild_controls: list = []

                            if grandchild.content:
                                grandchild_controls.append(
                                    ft.Row(
                                        controls=[
                                            ft.Icon(ft.Icons.SUBDIRECTORY_ARROW_RIGHT_ROUNDED, size=10, color=theme.COLORS["text_muted"]),
                                            _selectable_body_text(grandchild.display_text(), size=12, color=theme.COLORS["text_muted"], expand=True),
                                        ],
                                        spacing=4,
                                    ),
                                )

                            # 添加孙评论图片
                            grandchild_images = self._build_comment_images(grandchild)
                            if grandchild_images:
                                grandchild_controls.append(
                                    ft.Container(
                                        content=ft.Row(
                                            controls=grandchild_images,
                                            spacing=4,
                                            wrap=True,
                                        ),
                                        margin=ft.Margin(top=2, left=32, right=0, bottom=0),
                                    ),
                                )

                            if grandchild_controls:
                                comment_col.controls.append(
                                    ft.Container(
                                        content=ft.Column(controls=grandchild_controls, spacing=2),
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
