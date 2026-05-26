from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Optional

from app.models import QzoneData, User
from app.utils.logger import log


def classify_messages(data: QzoneData):
    if not data or not data.now_login_user:
        return

    login_uin = data.now_login_user.uin

    seen_content = set()
    # 将已有好友的uin加入去重集合，避免从消息中提取时重复添加
    seen_friends = {login_uin} | {f.uin for f in data.friends if f and f.uin}
    interaction_counter = Counter()

    for msg in data.messages:
        if not msg:
            continue
        if not msg.content and not msg.images:
            continue

        key = (msg.content or "")[:200]
        if key in seen_content:
            continue
        seen_content.add(key)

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

    log(
        f"分类完成：说说 {len(data.user_says)} 条，留言 {len(data.leaves)} 条，"
        f"转发 {len(data.forwards)} 条，其他 {len(data.others)} 条，"
        f"好友 {len(data.friends)} 人",
        "success",
    )

    if data.most_interactive_users:
        top = data.most_interactive_users[0]
        log(f"互动最多：@{top[0][0]} 共 {top[1]} 次", "info")
