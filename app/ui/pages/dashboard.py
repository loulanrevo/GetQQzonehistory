from __future__ import annotations

import traceback

import flet as ft

from app.models import QzoneData
from app.ui.theme import theme
from app.utils.logger import log


def create_dashboard(qzone_data: QzoneData, on_open_dir=None, on_download_details=None) -> ft.Column:
    try:
        return _create_dashboard_impl(qzone_data, on_open_dir, on_download_details)
    except Exception as ex:
        log(f"构建仪表盘页面失败: {ex}", "error")
        log(f"错误详情:\n{traceback.format_exc()}", "error")
        return theme.error_state("仪表盘加载出错", str(ex))


def _create_dashboard_impl(qzone_data: QzoneData, on_open_dir=None, on_download_details=None) -> ft.Column:
    user = qzone_data.now_login_user
    if not user:
        return ft.Column([theme.text("请先登录", size=20)], expand=True)

    says_count = len(qzone_data.user_says)
    leaves_count = len(qzone_data.leaves)
    friends_count = len(qzone_data.friends)
    first_say_time = (
        qzone_data.user_says[-1].time.strftime("%Y-%m-%d") if qzone_data.user_says and qzone_data.user_says[-1].time else None
    )
    top_user = qzone_data.most_interactive_users[0] if qzone_data.most_interactive_users else None
    top_user_name = "无"
    top_user_count = 0
    if top_user:
        user_data = top_user[0]
        top_user_count = top_user[1] if len(top_user) > 1 else 0
        if isinstance(user_data, (list, tuple)) and len(user_data) > 0:
            top_user_name = user_data[0]
        elif isinstance(user_data, str):
            top_user_name = user_data

    stats_row = ft.Row(
        controls=[
            _build_stat_card("说说", str(says_count), ft.Icons.CHAT_BUBBLE_OUTLINE_ROUNDED, theme.COLORS["blue"], theme.COLORS["blue_bg"]),
            _build_stat_card("留言", str(leaves_count), ft.Icons.FORUM_OUTLINED, theme.COLORS["teal"], theme.COLORS["teal_bg"]),
            _build_stat_card("好友", str(friends_count), ft.Icons.PEOPLE_OUTLINE_ROUNDED, theme.COLORS["purple"], theme.COLORS["purple_bg"]),
        ],
        spacing=12,
        expand=True,
    )

    user_info_card = ft.Container(
        content=ft.Row(
            controls=[
                ft.Container(
                    content=ft.Image(
                        src=user.avatar_url,
                        width=36,
                        height=36,
                        fit=ft.BoxFit.COVER,
                        border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                        error_content=ft.Container(
                            content=ft.Icon(ft.Icons.PERSON_OUTLINE_ROUNDED, size=18, color=theme.COLORS["text_muted"]),
                            width=36,
                            height=36,
                            alignment=ft.Alignment.CENTER,
                            bgcolor=theme.COLORS["background"],
                            border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                        ),
                    ),
                    width=38,
                    height=38,
                    border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                    bgcolor=theme.COLORS["background"],
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Column(
                    controls=[
                        theme.text("你好！", size=12, color=theme.COLORS["text_muted"]),
                        theme.text(user.username, size=18, weight=ft.FontWeight.W_500, color=theme.COLORS["text_primary"]),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=1,
                    expand=True,
                ),
                ft.Column(
                    controls=[
                        _build_info_item("最早说说", first_say_time or "无"),
                        ft.Container(height=4),
                        _build_info_item("最活跃好友", f"@{top_user_name}"),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=0,
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=12,
        ),
        padding=theme.SPACING["lg"],
        **theme.card(radius="md"),
    )

    interaction_card = ft.Container(
        content=ft.Column(
            controls=[
                theme.section_title("空间交互统计"),
                ft.Container(height=12),
                _build_stat_row("你发布了", f"{says_count} 条说说"),
                _build_stat_row("收到了", f"{leaves_count} 条留言"),
                _build_stat_row("与", f"{friends_count} 个人有过空间交互"),
                _build_stat_row("和你交互最多的是", f"@{top_user_name}，共 {top_user_count} 次"),
            ],
            spacing=8,
        ),
        padding=theme.SPACING["lg"],
        **theme.card(radius="md"),
    )

    rank_card = ft.Container(
        content=ft.Column(
            controls=[
                theme.section_title("好友交互排行榜"),
                ft.Container(height=12),
            ]
            + [
                _build_rank_item(idx + 1, item[0], item[1])
                for idx, item in enumerate(qzone_data.most_interactive_users[:10])
            ],
            scroll=ft.ScrollMode.AUTO,
            spacing=6,
        ),
        padding=theme.SPACING["lg"],
        **theme.card(radius="md"),
    )

    first_post_content = qzone_data.user_says[-1].content or "无" if qzone_data.user_says else "无"
    first_post_card = ft.Container(
        content=ft.Column(
            controls=[
                theme.section_title("第一条说说"),
                ft.Container(height=10),
                theme.text(f"发布于: {first_say_time or '未知'}", size=12, color=theme.COLORS["text_muted"]),
                ft.Container(height=6),
                ft.Container(
                    content=theme.text(first_post_content[:300] + ("..." if len(first_post_content) > 300 else ""), size=13, color=theme.COLORS["text_primary"], selectable=True),
                    padding=theme.SPACING["md"],
                    border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                    bgcolor=theme.COLORS["background"],
                ),
            ],
            spacing=8,
        ),
        padding=theme.SPACING["lg"],
        **theme.card(radius="md"),
    )

    controls = [
        user_info_card,
        ft.Container(height=12),
        stats_row,
        ft.Container(height=12),
        ft.Row(controls=[interaction_card, first_post_card], spacing=12, expand=True),
        ft.Container(height=12),
        rank_card,
    ]

    if on_open_dir or on_download_details:
        controls.append(ft.Container(height=12))
        action_buttons = []
        if on_download_details:
            action_buttons.append(
                ft.Button(
                    content=ft.Row(
                        [
                            ft.Icon(ft.Icons.DOWNLOAD_ROUNDED, size=14),
                            theme.text("补全截断内容", size=13),
                        ],
                        spacing=6,
                    ),
                    on_click=on_download_details,
                    **theme.button_primary(),
                )
            )
        if on_open_dir:
            action_buttons.append(
                ft.Button(
                    content=ft.Row(
                        [
                            ft.Icon(ft.Icons.FOLDER_OPEN_ROUNDED, size=14),
                            theme.text("打开下载目录", size=13),
                        ],
                        spacing=6,
                    ),
                    on_click=on_open_dir,
                    **theme.button_secondary(),
                )
            )
        controls.append(
            ft.Row(
                controls=action_buttons,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=10,
            )
        )

    return ft.Column(controls=controls, expand=True, scroll=ft.ScrollMode.AUTO)


def _build_stat_card(title: str, value: str, icon, color: str, bg_color: str) -> ft.Container:
    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Container(
                    content=ft.Icon(icon, size=18, color=color),
                    width=36,
                    height=36,
                    border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                    bgcolor=bg_color,
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Container(height=8),
                theme.text(value, size=24, weight=ft.FontWeight.W_500, color=theme.COLORS["text_primary"]),
                theme.text(title, size=12, color=theme.COLORS["text_muted"]),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=2,
        ),
        padding=theme.SPACING["lg"],
        expand=True,
        **theme.card(radius="md"),
    )


def _build_stat_row(label: str, value: str) -> ft.Row:
    return ft.Row(
        controls=[
            theme.text(label, size=13, color=theme.COLORS["text_secondary"]),
            theme.text(value, size=13, weight=ft.FontWeight.W_400, color=theme.COLORS["text_primary"]),
        ],
        spacing=6,
    )


def _build_info_item(label: str, value: str) -> ft.Column:
    return ft.Column(
        controls=[
            theme.text(label, size=11, color=theme.COLORS["text_muted"]),
            theme.text(value, size=13, weight=ft.FontWeight.W_400, color=theme.COLORS["text_primary"]),
        ],
        spacing=1,
    )


def _build_rank_item(rank: int, user_data, count: int) -> ft.Row:
    rank_colors = [theme.COLORS["yellow"], theme.COLORS["text_secondary"], theme.COLORS["red"]]
    rank_color = rank_colors[rank - 1] if rank <= 3 else theme.COLORS["text_muted"]

    user_name = user_data[0] if isinstance(user_data, (list, tuple)) and len(user_data) > 0 else str(user_data)
    user_uin = user_data[1] if isinstance(user_data, (list, tuple)) and len(user_data) > 1 else ""

    return ft.Row(
        controls=[
            ft.Container(
                content=theme.text(str(rank), size=10, weight=ft.FontWeight.W_400, color="#FFFFFF"),
                width=20,
                height=20,
                border_radius=ft.BorderRadius.all(theme.RADIUS["xs"]),
                bgcolor=rank_color,
                alignment=ft.Alignment.CENTER,
            ),
            ft.Container(
                content=ft.Image(
                    src=f"https://q1.qlogo.cn/g?b=qq&nk={user_uin}&s=100" if user_uin else "",
                    width=28,
                    height=28,
                    fit=ft.BoxFit.COVER,
                    border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                    error_content=ft.Container(
                        content=ft.Icon(ft.Icons.PERSON_OUTLINE_ROUNDED, size=14, color=theme.COLORS["text_muted"]),
                        width=28,
                        height=28,
                        alignment=ft.Alignment.CENTER,
                        bgcolor=theme.COLORS["background"],
                        border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                    ),
                ),
                width=30,
                height=30,
                border_radius=ft.BorderRadius.all(theme.RADIUS["sm"]),
                bgcolor=theme.COLORS["background"],
                alignment=ft.Alignment.CENTER,
            ),
            ft.Column(
                controls=[
                    theme.text(f"@{user_name}", size=13, weight=ft.FontWeight.W_400, color=theme.COLORS["text_primary"]),
                    theme.text(f"交互 {count} 次", size=11, color=theme.COLORS["text_muted"]),
                ],
                spacing=1,
            ),
            ft.Container(expand=True),
            theme.badge(f"{count}", rank_color),
        ],
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
