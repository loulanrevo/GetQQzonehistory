from __future__ import annotations

import traceback
from collections import Counter

import flet as ft

from app.models import QzoneData
from app.ui.theme import theme
from app.utils.image_cache import ImageCache
from app.utils.logger import log

# 卡片柔和阴影（与主题统一）
_CARD_SHADOW = theme.card_shadow()

RADIUS_LG = theme.RADIUS["xl"]   # 12
RADIUS_MD = theme.RADIUS["lg"]   # 8
RADIUS_SM = theme.RADIUS["md"]   # 6


def create_dashboard(qzone_data: QzoneData, on_open_dir=None, on_download_details=None, page: ft.Page | None = None) -> ft.Column:
    try:
        return _create_dashboard_impl(qzone_data, on_open_dir, on_download_details, page)
    except Exception as ex:
        log(f"构建仪表盘页面失败: {ex}", "error")
        log(f"错误详情:\n{traceback.format_exc()}", "error")
        return theme.error_state("仪表盘加载出错", str(ex))


def _create_dashboard_impl(qzone_data: QzoneData, on_open_dir=None, on_download_details=None, page: ft.Page | None = None) -> ft.Column:
    user = qzone_data.now_login_user
    if not user:
        return ft.Column([theme.text("请先登录", size=20)], expand=True)

    says_count = len(qzone_data.user_says)
    leaves_count = len(qzone_data.leaves)
    friends_count = len(qzone_data.friends)
    forwards_count = len(qzone_data.forwards)

    first_say = qzone_data.user_says[-1] if qzone_data.user_says else None
    first_say_time = first_say.time.strftime("%Y-%m-%d") if first_say and first_say.time else None
    first_post_content = (first_say.content or "无") if first_say else "无"

    # 顶部欢迎条
    header = _build_header(user, first_say_time, page)

    # 四张统计卡片
    stats_row = ft.Row(
        controls=[
            _build_stat_card("说说", str(says_count), ft.Icons.CHAT_BUBBLE_OUTLINE_ROUNDED, theme.COLORS["teal"]),
            _build_stat_card("留言", str(leaves_count), ft.Icons.FORUM_OUTLINED, theme.COLORS["gold"]),
            _build_stat_card("好友", str(friends_count), ft.Icons.PEOPLE_OUTLINE_ROUNDED, theme.COLORS["coral"]),
            _build_stat_card("转发", str(forwards_count), ft.Icons.SHARE_OUTLINED, theme.COLORS["sage"]),
        ],
        spacing=16,
        expand=True,
    )

    # 趋势柱状图 + 最近互动
    chart_card = _build_trend_card(qzone_data)
    activity_card = _build_activity_card(qzone_data)

    middle_row = ft.Row(
        controls=[
            ft.Container(content=chart_card, expand=2),
            ft.Container(content=activity_card, expand=1),
        ],
        spacing=16,
        alignment=ft.MainAxisAlignment.START,
    )

    # 排行榜 + 第一条说说
    rank_card = _build_rank_card(qzone_data)
    first_post_card = _build_first_post_card(first_say_time, first_post_content)

    bottom_row = ft.Row(
        controls=[
            ft.Container(content=rank_card, expand=3),
            ft.Container(content=first_post_card, expand=2),
        ],
        spacing=16,
        alignment=ft.MainAxisAlignment.START,
    )

    controls = [
        header,
        ft.Container(height=20),
        stats_row,
        ft.Container(height=16),
        middle_row,
        ft.Container(height=16),
        bottom_row,
    ]

    if on_open_dir or on_download_details:
        controls.append(ft.Container(height=16))
        controls.append(_build_action_row(on_open_dir, on_download_details))
        controls.append(ft.Container(height=12))
        controls.append(
            theme.callout(
                "说明：受 QQ 空间官方接口限制，列表数据中的长说说默认返回截断文本，完整内容需逐条请求详情接口获取。"
                "软件已内置自动补全机制，登录时会自动增量更新；也可点击上方按钮手动补全。"
                "若触发官方限流，请稍后重新登录继续获取。",
                icon=ft.Icons.INFO_OUTLINE_ROUNDED,
                color=theme.COLORS["sage"],
                variant="light",
            )
        )

    return ft.Column(
        controls=controls,
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=0,
    )


# --- 组件构建 ---


def _build_header(user, first_say_time, page: ft.Page | None = None) -> ft.Container:
    avatar_img = ft.Image(
        src=user.avatar_url,
        width=44,
        height=44,
        fit=ft.BoxFit.COVER,
        border_radius=ft.BorderRadius.all(RADIUS_MD),
        error_content=ft.Container(
            content=ft.Icon(ft.Icons.PERSON_OUTLINE_ROUNDED, size=22, color=theme.COLORS["teal"]),
            width=44,
            height=44,
            alignment=ft.Alignment.CENTER,
            bgcolor=theme.COLORS["background"],
            border_radius=ft.BorderRadius.all(RADIUS_MD),
        ),
    )
    if page and user.avatar_url:
        async def _load_avatar(url=user.avatar_url, widget=avatar_img):
            try:
                data_uri = await ImageCache.get_image_data_uri(url)
                if data_uri != url and widget.page:
                    widget.src = data_uri
                    widget.update()
            except Exception:
                pass
        page.run_task(_load_avatar)
    avatar = ft.Container(
        content=avatar_img,
        width=46,
        height=46,
        border_radius=ft.BorderRadius.all(RADIUS_MD),
        bgcolor=theme.COLORS["background"],
        alignment=ft.Alignment.CENTER,
    )

    left = ft.Column(
        controls=[
            _text("欢迎回来", size=12, color=theme.COLORS["text_muted"]),
            _text(user.username, size=22, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
        ],
        spacing=2,
        alignment=ft.MainAxisAlignment.CENTER,
    )

    right_items = []
    if first_say_time:
        right_items.append(_build_header_chip(ft.Icons.CALENDAR_MONTH_OUTLINED, f"最早说说 · {first_say_time}", theme.COLORS["sage"]))
    right_items.append(_build_header_chip(ft.Icons.VERIFIED_USER_OUTLINED, "数据已同步", theme.COLORS["teal"]))

    right = ft.Row(controls=right_items, spacing=10)

    return ft.Container(
        content=ft.Row(
            controls=[
                avatar,
                left,
                ft.Container(expand=True),
                right,
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=14,
        ),
        bgcolor=theme.COLORS["surface"],
        border_radius=RADIUS_LG,
        padding=ft.Padding(left=22, right=22, top=20, bottom=20),
        border=ft.Border.all(1, theme.COLORS["border_strong"]),
        shadow=_CARD_SHADOW,
    )


def _build_header_chip(icon, label: str, color: str) -> ft.Container:
    return ft.Container(
        content=ft.Row(
            controls=[
                ft.Icon(icon, size=14, color=color),
                _text(label, size=12, color=theme.COLORS["text_secondary"]),
            ],
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding(left=10, right=10, top=6, bottom=6),
        bgcolor=theme.COLORS["background"],
        border_radius=RADIUS_SM,
    )


def _build_stat_card(label: str, value: str, icon, color: str) -> ft.Container:
    icon_box = ft.Container(
        content=ft.Icon(icon, size=18, color="#ffffff"),
        width=38,
        height=38,
        border_radius=RADIUS_MD,
        bgcolor=color,
        alignment=ft.Alignment.CENTER,
    )

    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Row(
                    controls=[icon_box, ft.Container(expand=True)],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Container(height=14),
                _text(value, size=26, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                ft.Container(height=2),
                _text(label, size=12, color=theme.COLORS["text_muted"]),
            ],
            spacing=0,
        ),
        bgcolor=theme.COLORS["surface"],
        border_radius=RADIUS_LG,
        padding=20,
        border=ft.Border.all(1, theme.COLORS["border_strong"]),
        shadow=_CARD_SHADOW,
        expand=True,
    )


def _build_trend_card(qzone_data: QzoneData) -> ft.Container:
    monthly = _monthly_counts(qzone_data)
    if not monthly:
        monthly = [("暂无", 0)]

    labels = [m[0] for m in monthly]
    values = [m[1] for m in monthly]
    max_val = max(values) if values else 1
    chart_height = 180

    bars = []
    for label, val in zip(labels, values):
        bar_h = int((val / max_val) * chart_height) if max_val > 0 else 2
        bar_h = max(bar_h, 2)
        bar = ft.Container(
            width=22,
            height=bar_h,
            bgcolor=theme.COLORS["teal"],
            border_radius=ft.BorderRadius(top_left=5, top_right=5, bottom_left=0, bottom_right=0),
        )
        # 顶部留白把柱子顶到下方
        bar_cell = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Container(expand=True),
                    ft.Container(
                        content=bar,
                        alignment=ft.Alignment.BOTTOM_CENTER,
                    ),
                ],
                spacing=0,
                expand=True,
            ),
            tooltip=f"{label}: {val} 条",
            expand=True,
        )
        # x 轴标签（仅显示首尾与间隔，避免拥挤）
        bars.append(
            ft.Column(
                controls=[
                    bar_cell,
                    ft.Container(height=6),
                    _text(label, size=9, color=theme.COLORS["text_muted"]),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=0,
                expand=True,
            )
        )

    chart_area = ft.Container(
        content=ft.Row(
            controls=bars,
            spacing=6,
            alignment=ft.MainAxisAlignment.SPACE_EVENLY,
            vertical_alignment=ft.CrossAxisAlignment.END,
            expand=True,
        ),
        height=chart_height + 24,
    )

    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Column(
                            controls=[
                                _text("动态趋势", size=16, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                                _text("说说与留言按月分布", size=11, color=theme.COLORS["text_muted"]),
                            ],
                            spacing=2,
                        ),
                        ft.Container(expand=True),
                        _build_legend_dot(theme.COLORS["teal"], "动态数"),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Container(height=16),
                chart_area,
            ],
            spacing=0,
        ),
        bgcolor=theme.COLORS["surface"],
        border_radius=RADIUS_LG,
        padding=20,
        border=ft.Border.all(1, theme.COLORS["border_strong"]),
        shadow=_CARD_SHADOW,
        expand=True,
    )


def _build_legend_dot(color: str, label: str) -> ft.Row:
    return ft.Row(
        controls=[
            ft.Container(width=10, height=10, border_radius=ft.BorderRadius.all(2), bgcolor=color),
            _text(label, size=11, color=theme.COLORS["text_muted"]),
        ],
        spacing=6,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def _build_activity_card(qzone_data: QzoneData) -> ft.Container:
    palette = [theme.COLORS["teal"], theme.COLORS["gold"], theme.COLORS["coral"], theme.COLORS["sage"]]
    items = qzone_data.most_interactive_users[:5]

    rows = []
    if not items:
        rows.append(
            ft.Container(
                content=_text("暂无互动记录", size=12, color=theme.COLORS["text_muted"]),
                padding=ft.Padding(left=0, right=0, top=20, bottom=20),
                alignment=ft.Alignment.CENTER,
            )
        )
    else:
        for idx, item in enumerate(items):
            user_data = item[0]
            count = item[1] if len(item) > 1 else 0
            name = user_data[0] if isinstance(user_data, (list, tuple)) and len(user_data) > 0 else str(user_data)
            uin = user_data[1] if isinstance(user_data, (list, tuple)) and len(user_data) > 1 else ""
            color = palette[idx % len(palette)]
            rows.append(_build_activity_row(name, uin, count, color))

    return ft.Container(
        content=ft.Column(
            controls=[
                _text("最近互动", size=16, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                _text("与你互动最多的好友", size=11, color=theme.COLORS["text_muted"]),
                ft.Container(height=16),
                ft.Column(controls=rows, spacing=14),
            ],
            spacing=0,
        ),
        bgcolor=theme.COLORS["surface"],
        border_radius=RADIUS_LG,
        padding=20,
        border=ft.Border.all(1, theme.COLORS["border_strong"]),
        shadow=_CARD_SHADOW,
        expand=True,
    )


def _build_activity_row(name: str, uin: str, count: int, color: str) -> ft.Row:
    avatar = ft.Container(
        content=ft.Image(
            src=f"https://q1.qlogo.cn/g?b=qq&nk={uin}&s=100" if uin else "",
            width=34,
            height=34,
            fit=ft.BoxFit.COVER,
            border_radius=ft.BorderRadius.all(RADIUS_SM),
            error_content=ft.Container(
                content=_text(name[:1] if name else "?", size=14, weight=ft.FontWeight.W_600, color="#ffffff"),
                alignment=ft.Alignment.CENTER,
                bgcolor=color,
                border_radius=ft.BorderRadius.all(RADIUS_SM),
            ),
        ),
        width=36,
        height=36,
        border_radius=ft.BorderRadius.all(RADIUS_SM),
        bgcolor=color,
        alignment=ft.Alignment.CENTER,
    )

    return ft.Row(
        controls=[
            avatar,
            ft.Column(
                controls=[
                    _text(f"@{name}", size=13, weight=ft.FontWeight.W_500, color=theme.COLORS["text_primary"]),
                    _text(f"互动 {count} 次", size=11, color=theme.COLORS["text_muted"]),
                ],
                spacing=2,
                expand=True,
            ),
            ft.Container(
                content=_text(str(count), size=11, weight=ft.FontWeight.W_600, color=color),
                padding=ft.Padding(left=8, right=8, top=3, bottom=3),
                bgcolor=_hex_with_alpha(color, 0.12),
                border_radius=RADIUS_SM,
            ),
        ],
        spacing=12,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def _build_rank_card(qzone_data: QzoneData) -> ft.Container:
    items = qzone_data.most_interactive_users[:10]
    rank_colors = [theme.COLORS["gold"], theme.COLORS["sage"], theme.COLORS["coral"]]

    header_row = ft.Row(
        controls=[
            _text("#", size=11, weight=ft.FontWeight.W_500, color=theme.COLORS["text_muted"]),
            ft.Container(width=44),
            ft.Container(
                content=_text("好友", size=11, weight=ft.FontWeight.W_500, color=theme.COLORS["text_muted"]),
                expand=True,
            ),
            _text("交互次数", size=11, weight=ft.FontWeight.W_500, color=theme.COLORS["text_muted"]),
        ],
        spacing=10,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    rows = [header_row, ft.Container(height=8), _soft_divider()]
    if not items:
        rows.append(
            ft.Container(
                content=_text("暂无排行榜数据", size=12, color=theme.COLORS["text_muted"]),
                padding=20,
                alignment=ft.Alignment.CENTER,
            )
        )
    else:
        for idx, item in enumerate(items):
            user_data = item[0]
            count = item[1] if len(item) > 1 else 0
            name = user_data[0] if isinstance(user_data, (list, tuple)) and len(user_data) > 0 else str(user_data)
            uin = user_data[1] if isinstance(user_data, (list, tuple)) and len(user_data) > 1 else ""
            color = rank_colors[idx] if idx < 3 else theme.COLORS["text_muted"]
            rows.append(_build_rank_row(idx + 1, name, uin, count, color))
            if idx < len(items) - 1:
                rows.append(_soft_divider())

    return ft.Container(
        content=ft.Column(
            controls=[
                _text("好友交互排行榜", size=16, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                _text(f"Top {len(items)} 最活跃好友", size=11, color=theme.COLORS["text_muted"]),
                ft.Container(height=16),
                ft.Column(controls=rows, spacing=0),
            ],
            spacing=0,
        ),
        bgcolor=theme.COLORS["surface"],
        border_radius=RADIUS_LG,
        padding=20,
        border=ft.Border.all(1, theme.COLORS["border_strong"]),
        shadow=_CARD_SHADOW,
        expand=True,
    )


def _build_rank_row(rank: int, name: str, uin: str, count: int, color: str) -> ft.Row:
    rank_badge = ft.Container(
        content=_text(str(rank), size=11, weight=ft.FontWeight.W_600, color="#ffffff"),
        width=24,
        height=24,
        border_radius=ft.BorderRadius.all(RADIUS_SM),
        bgcolor=color,
        alignment=ft.Alignment.CENTER,
    )

    avatar = ft.Container(
        content=ft.Image(
            src=f"https://q1.qlogo.cn/g?b=qq&nk={uin}&s=100" if uin else "",
            width=30,
            height=30,
            fit=ft.BoxFit.COVER,
            border_radius=ft.BorderRadius.all(RADIUS_SM),
            error_content=ft.Container(
                content=_text(name[:1] if name else "?", size=12, weight=ft.FontWeight.W_600, color="#ffffff"),
                alignment=ft.Alignment.CENTER,
                bgcolor=theme.COLORS["sage"],
                border_radius=ft.BorderRadius.all(RADIUS_SM),
            ),
        ),
        width=32,
        height=32,
        border_radius=ft.BorderRadius.all(RADIUS_SM),
        bgcolor=theme.COLORS["background"],
        alignment=ft.Alignment.CENTER,
    )

    # 进度条
    bar = ft.Container(
        content=ft.Container(
            bgcolor=color,
            height=4,
            width=80,
            border_radius=ft.BorderRadius.all(2),
        ),
        bgcolor=theme.COLORS["hover"],
        border_radius=ft.BorderRadius.all(2),
        expand=True,
    )

    return ft.Row(
        controls=[
            rank_badge,
            avatar,
            ft.Column(
                controls=[
                    _text(f"@{name}", size=13, weight=ft.FontWeight.W_500, color=theme.COLORS["text_primary"]),
                    bar,
                ],
                spacing=4,
                expand=True,
            ),
            ft.Container(
                content=_text(str(count), size=12, weight=ft.FontWeight.W_600, color=color),
                padding=ft.Padding(left=10, right=10, top=4, bottom=4),
                bgcolor=_hex_with_alpha(color, 0.12),
                border_radius=RADIUS_SM,
            ),
        ],
        spacing=12,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def _build_first_post_card(first_say_time, first_post_content) -> ft.Container:
    content_text = first_post_content[:300] + ("..." if len(first_post_content) > 300 else "")

    return ft.Container(
        content=ft.Column(
            controls=[
                _text("第一条说说", size=16, weight=ft.FontWeight.W_600, color=theme.COLORS["text_primary"]),
                _text(f"发布于 {first_say_time or '未知'}", size=11, color=theme.COLORS["text_muted"]),
                ft.Container(height=14),
                ft.Container(
                    content=_text(content_text or "无内容", size=13, color=theme.COLORS["text_secondary"], selectable=True),
                    padding=ft.Padding(left=14, right=14, top=12, bottom=12),
                    bgcolor=theme.COLORS["background"],
                    border_radius=RADIUS_MD,
                ),
            ],
            spacing=0,
        ),
        bgcolor=theme.COLORS["surface"],
        border_radius=RADIUS_LG,
        padding=20,
        border=ft.Border.all(1, theme.COLORS["border_strong"]),
        shadow=_CARD_SHADOW,
        expand=True,
    )


def _build_action_row(on_open_dir, on_download_details) -> ft.Row:
    buttons = []
    if on_download_details:
        buttons.append(
            ft.Button(
                content=ft.Row(
                    [
                        ft.Icon(ft.Icons.DOWNLOAD_ROUNDED, size=14, color="#ffffff"),
                        _text("补全截断内容", size=13, color="#ffffff", weight=ft.FontWeight.W_500),
                    ],
                    spacing=6,
                ),
                on_click=on_download_details,
                style=ft.ButtonStyle(
                    bgcolor={ft.ControlState.DEFAULT: theme.COLORS["teal"], ft.ControlState.HOVERED: "#3f8785"},
                    color={ft.ControlState.DEFAULT: "#ffffff"},
                    shape=ft.RoundedRectangleBorder(radius=RADIUS_MD),
                    padding=ft.Padding(left=18, right=18, top=10, bottom=10),
                    elevation=0,
                    animation_duration=180,
                ),
            )
        )
    if on_open_dir:
        buttons.append(
            ft.Button(
                content=ft.Row(
                    [
                        ft.Icon(ft.Icons.FOLDER_OPEN_ROUNDED, size=14, color=theme.COLORS["teal"]),
                        _text("打开下载目录", size=13, color=theme.COLORS["teal"], weight=ft.FontWeight.W_500),
                    ],
                    spacing=6,
                ),
                on_click=on_open_dir,
                style=ft.ButtonStyle(
                    bgcolor={
                        ft.ControlState.DEFAULT: theme.COLORS["surface"],
                        ft.ControlState.HOVERED: theme.COLORS["hover"],
                    },
                    color={ft.ControlState.DEFAULT: theme.COLORS["teal"]},
                    shape=ft.RoundedRectangleBorder(radius=RADIUS_MD),
                    padding=ft.Padding(left=18, right=18, top=10, bottom=10),
                    elevation=0,
                    side=ft.BorderSide(1, theme.COLORS["border_strong"]),
                    animation_duration=180,
                ),
            )
        )
    return ft.Row(
        controls=buttons,
        alignment=ft.MainAxisAlignment.CENTER,
        spacing=12,
    )


# --- 工具函数 ---


def _text(value: str, size=13, color=None, weight=None, **kwargs) -> ft.Text:
    return ft.Text(
        value,
        size=size,
        color=color or theme.COLORS["text_primary"],
        font_family=theme.FONT_FAMILY,
        font_family_fallback=theme.FONT_FAMILY_FALLBACKS,
        weight=weight or ft.FontWeight.W_400,
        **kwargs,
    )


def _soft_divider() -> ft.Container:
    return ft.Container(
        height=1,
        bgcolor=theme.COLORS["border_strong"],
        margin=ft.Margin(left=0, top=8, right=0, bottom=8),
    )


def _hex_with_alpha(hex_color: str, alpha: float) -> str:
    """返回带透明度的 rgba 字符串。"""
    if not hex_color or not hex_color.startswith("#"):
        return hex_color
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return hex_color
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha})"


def _monthly_counts(qzone_data: QzoneData, max_months: int = 12) -> list[tuple[str, int]]:
    """统计说说 + 留言的按月分布，返回最近 max_months 个月的 (标签, 数量) 列表。"""
    counter: Counter = Counter()
    for msg in list(qzone_data.user_says) + list(qzone_data.leaves):
        if msg and msg.time:
            key = (msg.time.year, msg.time.month)
            counter[key] += 1

    if not counter:
        return []

    sorted_keys = sorted(counter.keys())
    # 取最近 max_months 个月
    recent = sorted_keys[-max_months:]
    return [(f"{y}-{m:02d}", counter[(y, m)]) for (y, m) in recent]
