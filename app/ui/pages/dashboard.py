from __future__ import annotations

from typing import cast

import flet as ft

from app.models import QzoneData
from app.ui.theme import theme


def create_dashboard(qzone_data: QzoneData, on_open_dir=None) -> ft.Column:
    user = qzone_data.now_login_user
    if not user:
        return ft.Column([ft.Text("请先登录", size=20)], expand=True)

    says_count = len(qzone_data.user_says)
    leaves_count = len(qzone_data.leaves)
    friends_count = len(qzone_data.friends)
    first_say_time = (
        qzone_data.user_says[-1].time if qzone_data.user_says else None
    )
    top_user = qzone_data.most_interactive_users[0] if qzone_data.most_interactive_users else None

    stats_cards = ft.ResponsiveRow(
        controls=[
            _build_stat_card("说说数量", str(says_count), ft.Icons.CHAT_BUBBLE_OUTLINED, theme.COLORS["primary"]),
            _build_stat_card("留言数量", str(leaves_count), ft.Icons.COMMENT_OUTLINED, theme.COLORS["success"]),
            _build_stat_card("好友交互", str(friends_count), ft.Icons.PEOPLE_OUTLINED, theme.COLORS["secondary"]),
        ],
        spacing=16,
    )

    user_info_card = ft.Container(
        content=ft.Column(
            controls=cast(list[ft.Control], [
                ft.Row(
                    controls=[
                        ft.Container(
                            content=ft.Image(src=user.avatar_url, width=64, height=64, fit=ft.BoxFit.COVER, border_radius=theme.BORDER_RADIUS["full"]),
                            width=72,
                            height=72,
                            border_radius=theme.BORDER_RADIUS["full"],
                            bgcolor=theme.COLORS["divider"],
                            alignment=ft.Alignment.CENTER,
                        ),
                        ft.Column(
                            controls=[
                                ft.Text("你好！", size=16, color=theme.COLORS["text_secondary"]),
                                ft.Text(user.username, size=24, weight=ft.FontWeight.W_700, color=theme.COLORS["text_primary"]),
                            ],
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=4,
                        ),
                    ],
                    spacing=16,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Divider(height=1, color=theme.COLORS["divider"]),
                ft.Row(
                    controls=cast(list[ft.Control], [
                        _build_info_item("最早说说", str(first_say_time) if first_say_time else "无"),
                        _build_info_item("最活跃好友", f"@{top_user[0][0]}" if top_user else "无"),
                    ]),
                    spacing=24,
                ),
            ]),
            spacing=16,
        ),
        padding=theme.SPACING["lg"],
        border_radius=theme.BORDER_RADIUS["xlarge"],
        bgcolor=theme.COLORS["surface"],
        shadow=theme.SHADOW["light"],
    )

    interaction_card = ft.Container(
        content=ft.Column(
            controls=[
                ft.Text("空间交互统计", size=18, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                ft.Container(height=8),
                _build_stat_row("你发布了", f"{says_count} 条说说"),
                _build_stat_row("收到了", f"{leaves_count} 条留言"),
                _build_stat_row("与", f"{friends_count} 个人有过空间交互"),
                _build_stat_row("和你交互最多的是", f"@{top_user[0][0] if top_user else '无'}，共 {top_user[1] if top_user else 0} 次"),
            ],
            spacing=12,
        ),
        padding=theme.SPACING["lg"],
        border_radius=theme.BORDER_RADIUS["xlarge"],
        bgcolor=theme.COLORS["surface"],
        shadow=theme.SHADOW["light"],
    )

    rank_card = ft.Container(
        content=ft.Column(
            controls=[
                ft.Text("好友交互排行榜", size=18, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                ft.Container(height=12),
            ]
            + [
                _build_rank_item(idx + 1, item[0], item[1])
                for idx, item in enumerate(qzone_data.most_interactive_users[:10])
            ],
            scroll=ft.ScrollMode.AUTO,
            spacing=10,
        ),
        padding=theme.SPACING["lg"],
        border_radius=theme.BORDER_RADIUS["xlarge"],
        bgcolor=theme.COLORS["surface"],
        shadow=theme.SHADOW["light"],
    )

    first_post_content = qzone_data.user_says[-1].content or "无" if qzone_data.user_says else "无"
    first_post_card = ft.Container(
        content=ft.Column(
            controls=[
                ft.Text("第一条说说", size=18, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                ft.Container(height=12),
                ft.Text(f"发布于: {first_say_time or '未知'}", size=13, color=theme.COLORS["text_tertiary"]),
                ft.Container(height=8),
                ft.Container(
                    content=ft.Text(first_post_content[:300] + ("..." if len(first_post_content) > 300 else ""), size=15, color=theme.COLORS["text_primary"]),
                    padding=theme.SPACING["md"],
                    border_radius=theme.BORDER_RADIUS["large"],
                    bgcolor=ft.Colors.with_opacity(0.5, theme.COLORS["background"]),
                ),
            ],
            spacing=12,
        ),
        padding=theme.SPACING["lg"],
        border_radius=theme.BORDER_RADIUS["xlarge"],
        bgcolor=theme.COLORS["surface"],
        shadow=theme.SHADOW["light"],
    )

    controls = [
        user_info_card,
        ft.Container(height=16),
        stats_cards,
        ft.Container(height=16),
        ft.ResponsiveRow(controls=[interaction_card, first_post_card], spacing=16),
        ft.Container(height=16),
        ft.ResponsiveRow(controls=[rank_card], spacing=16),
    ]

    if on_open_dir:
        controls.append(ft.Container(height=24))
        controls.append(
            ft.Row(
                controls=[
                    ft.ElevatedButton(
                        content=ft.Row(
                            [
                                ft.Icon(ft.Icons.FOLDER_OPEN, size=18),
                                ft.Text("打开下载目录", size=14),
                            ],
                            spacing=8,
                        ),
                        on_click=on_open_dir,
                        style=ft.ButtonStyle(
                            bgcolor={},
                            shape=ft.RoundedRectangleBorder(radius=theme.BORDER_RADIUS["medium"]),
                            side=ft.BorderSide(1, theme.COLORS["primary"]),
                            padding=ft.Padding(left=24, right=24, top=12, bottom=12),
                        ),
                    )
                ],
                alignment=ft.MainAxisAlignment.CENTER,
            )
        )

    return ft.Column(controls=controls, expand=True, scroll=ft.ScrollMode.AUTO)


def _build_stat_card(title: str, value: str, icon, color: str) -> ft.Container:
    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Icon(icon, size=32, color=color),
                ft.Container(height=8),
                ft.Text(value, size=32, weight=ft.FontWeight.W_700, color=theme.COLORS["text_primary"]),
                ft.Text(title, size=14, color=theme.COLORS["text_secondary"]),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4,
        ),
        padding=theme.SPACING["lg"],
        border_radius=theme.BORDER_RADIUS["large"],
        bgcolor=theme.COLORS["surface"],
        shadow=theme.SHADOW["light"],
    )


def _build_stat_row(label: str, value: str) -> ft.Row:
    return ft.Row(
        controls=[
            ft.Text(label, size=15, color=theme.COLORS["text_secondary"]),
            ft.Text(value, size=15, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
        ],
        spacing=8,
    )


def _build_info_item(label: str, value: str) -> ft.Column:
    return ft.Column(
        controls=[
            ft.Text(label, size=13, color=theme.COLORS["text_tertiary"]),
            ft.Text(value, size=16, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
        ],
        spacing=4,
    )


def _build_rank_item(rank: int, user_data, count: int) -> ft.Row:
    rank_colors = [theme.COLORS["warning"], theme.COLORS["text_secondary"], theme.COLORS["error"]]
    rank_color = rank_colors[rank - 1] if rank <= 3 else theme.COLORS["text_tertiary"]

    return ft.Row(
        controls=[
            ft.Container(
                content=ft.Text(str(rank), size=14, weight=ft.FontWeight.W_700, color="#FFFFFF"),
                width=28,
                height=28,
                border_radius=theme.BORDER_RADIUS["small"],
                bgcolor=rank_color,
                alignment=ft.Alignment.CENTER,
            ),
            ft.Container(
                content=ft.Image(
                    src=f"http://q1.qlogo.cn/g?b=qq&nk={user_data[1]}&s=100",
                    width=40,
                    height=40,
                    fit=ft.BoxFit.COVER,
                    border_radius=theme.BORDER_RADIUS["full"],
                ),
                width=44,
                height=44,
                border_radius=theme.BORDER_RADIUS["full"],
                bgcolor=theme.COLORS["divider"],
                alignment=ft.Alignment.CENTER,
            ),
            ft.Column(
                controls=[
                    ft.Text(f"@{user_data[0]}", size=14, weight=ft.FontWeight.W_500, color=theme.COLORS["text_primary"]),
                    ft.Text(f"交互 {count} 次", size=12, color=theme.COLORS["text_secondary"]),
                ],
                spacing=2,
            ),
        ],
        spacing=12,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
