from __future__ import annotations

import flet as ft

from app.models import QzoneData


def create_dashboard(qzone_data: QzoneData, on_open_dir=None) -> ft.Column:
    user = qzone_data.now_login_user
    if not user:
        return ft.Column([ft.Text("请先登录", size=20)], expand=True)

    user_card = ft.Card(
        content=ft.Container(
            content=ft.Row([
                ft.CircleAvatar(
                    foreground_image_src=user.avatar_url,
                    content=ft.Text(user.username),
                    radius=40,
                ),
                ft.Column(
                    [
                        ft.Text("你好！", size=16),
                        ft.Text(user.username, size=20, weight=ft.FontWeight.BOLD),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
            ]),
            padding=20,
        ),
        height=300,
        col=4,
    )

    says_count = len(qzone_data.user_says)
    leaves_count = len(qzone_data.leaves)
    friends_count = len(qzone_data.friends)
    first_say_time = (
        qzone_data.user_says[-1].time if qzone_data.user_says else None
    )
    top_user = qzone_data.most_interactive_users[0] if qzone_data.most_interactive_users else None

    interaction_card = ft.Card(
        content=ft.Container(
            content=ft.Column(
                [
                    ft.Text("空间交互统计", size=24, weight=ft.FontWeight.BOLD),
                    ft.Text(
                        f"你发布了 {says_count} 条说说",
                        size=20,
                    ),
                    ft.Text(
                        f"有 {leaves_count} 条留言",
                        size=20,
                    ),
                    ft.Text(
                        f"有 {friends_count} 个人与你空间有过交互",
                        size=20,
                    ),
                    ft.Text(
                        f"最早的说说发布在 {first_say_time or '无'}",
                        size=20,
                    ),
                    ft.Text(
                        f"和你交互最多的是 @{top_user[0][0] if top_user else '无'}，共 {top_user[1] if top_user else 0} 次",
                        size=20,
                    ),
                ],
                spacing=10,
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            padding=20,
        ),
        height=300,
        col=8,
    )

    first_post_card = ft.Container(
        content=ft.Column(
            [
                ft.Text("你发布的第一条说说：", size=16, weight=ft.FontWeight.BOLD),
                ft.Container(
                    content=ft.ResponsiveRow(
                        controls=[
                            ft.Text(f"{first_say_time or '无'}", size=14),
                            ft.Text(
                                f"{qzone_data.user_says[-1].content if qzone_data.user_says else '无'}",
                                size=20,
                            ),
                        ]
                    ),
                    padding=10,
                    border_radius=ft.BorderRadius.all(5),
                    expand=True,
                ),
            ],
        ),
        col=8,
        expand=True,
    )

    rank_card = ft.Card(
        content=ft.Container(
            content=ft.Column(
                controls=[
                    ft.Text("好友交互排行榜", size=18, weight=ft.FontWeight.BOLD),
                ],
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=10,
            alignment=ft.Alignment.CENTER,
        ),
        col=4,
        expand=True,
    )

    for idx, item in enumerate(qzone_data.most_interactive_users):
        rank_card.content.content.controls.append(
            ft.Row(
                controls=[
                    ft.Text(f"{idx + 1}.", size=14),
                    ft.Image(
                        src=f"http://q1.qlogo.cn/g?b=qq&nk={item[0][1]}&s=100",
                        width=40,
                        height=40,
                        border_radius=100,
                    ),
                    ft.Text(f"@{item[0][0]} 交互{item[1]}次", size=14),
                ]
            )
        )

    controls = [
        ft.ResponsiveRow(controls=[user_card, interaction_card]),
        ft.ResponsiveRow(controls=[first_post_card, rank_card], expand=True),
    ]

    if on_open_dir:
        controls.append(
            ft.Row(
                controls=[ft.Button("打开下载目录", icon=ft.Icons.FOLDER, on_click=on_open_dir)],
                alignment=ft.MainAxisAlignment.CENTER,
            )
        )

    return ft.Column(controls=controls, spacing=20, expand=True)
