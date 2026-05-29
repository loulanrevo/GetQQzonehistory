from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Optional

from app.models import QzoneData, User
from app.utils.logger import log, log_section, log_step, log_data_stats


def classify_messages(data: QzoneData):
    log_section("数据分类处理")
    if not data or not data.now_login_user:
        log("[错误] 数据分类失败: 未登录或数据为空", "error")
        return

    login_uin = data.now_login_user.uin
    log_step("数据分类", f"开始分类消息 | 登录用户: {login_uin}")

    seen_content = set()
    seen_friends = {login_uin} | {f.uin for f in data.friends if f and f.uin}
    interaction_counter = Counter()

    total_messages = len(data.messages)
    processed = 0
    skipped = 0

    for msg in data.messages:
        if not msg:
            skipped += 1
            continue
        if not msg.content and not msg.images:
            skipped += 1
            continue

        key = (msg.content or "")[:500] + "|" + str(msg.time) + "|" + (msg.user.uin if msg.user else "")
        if key in seen_content:
            skipped += 1
            continue
        seen_content.add(key)
        processed += 1

        if msg.user and msg.user.uin not in seen_friends:
            data.friends.append(msg.user)
            seen_friends.add(msg.user.uin)

        if msg.user and msg.user.uin != login_uin:
            interaction_counter[(msg.user.username or "", msg.user.uin)] += 1

        for c in msg.comments:
            if not c or not c.user:
                continue
            if c.user.uin not in seen_friends:
                data.friends.append(c.user)
                seen_friends.add(c.user.uin)
            if c.user.uin != login_uin:
                interaction_counter[(c.user.username or "", c.user.uin)] += 1

        if msg.msg_type == "留言":
            data.leaves.append(msg)
        elif msg.msg_type == "转发":
            data.forwards.append(msg)
        elif msg.msg_type == "说说" or (msg.user and msg.user.uin == login_uin):
            if msg.user is None:
                msg.user = data.now_login_user
            data.user_says.append(msg)
        else:
            data.others.append(msg)

    data.user_says.sort(key=lambda x: x.time if x.time else datetime.min, reverse=True)
    data.leaves.sort(key=lambda x: x.time if x.time else datetime.min, reverse=True)
    data.forwards.sort(key=lambda x: x.time if x.time else datetime.min, reverse=True)
    data.others.sort(key=lambda x: x.time if x.time else datetime.min, reverse=True)

    data.most_interactive_users = interaction_counter.most_common(10)

    log_data_stats(
        原始消息=total_messages,
        有效消息=processed,
        跳过重复=skipped,
        说说=len(data.user_says),
        留言=len(data.leaves),
        转发=len(data.forwards),
        其他=len(data.others),
        好友=len(data.friends),
    )
    log("[完成] 数据分类处理完成", "success")

    if data.most_interactive_users:
        top = data.most_interactive_users[0]
        log(f"[统计] 互动最多用户: @{top[0][0]} 共 {top[1]} 次", "info")
