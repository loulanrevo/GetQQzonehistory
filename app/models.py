from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import app.config as cfg


@dataclass
class User:
    uin: str
    username: str
    avatar_url: str = ""
    link: str = ""

    def __post_init__(self):
        self.uin = str(self.uin)
        if not self.avatar_url:
            self.avatar_url = cfg.AVATAR_URL_TEMPLATE.format(uin=self.uin)
        if not self.link:
            self.link = cfg.USER_SPACE_TEMPLATE.format(uin=self.uin)

    def to_dict(self) -> dict:
        return {
            "username": self.username,
            "uin": self.uin,
            "link": self.link,
            "avatar_url": self.avatar_url,
        }


@dataclass
class Comment:
    user: Optional[User] = None
    time: Optional[datetime] = None
    content: Optional[str] = None
    comment_type: int = 0
    reply_to: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "username": self.user.username if self.user else None,
            "uin": self.user.uin if self.user else None,
            "avatar_url": self.user.avatar_url if self.user else None,
            "time": str(self.time) if self.time else None,
            "content": self.content,
            "type": self.comment_type,
            "reply_to": self.reply_to,
        }

    def display_text(self) -> str:
        name = self.user.username if self.user else "未知"
        if self.reply_to:
            return f"{name} 回复 @{self.reply_to}：{self.content or ''}"
        return f"{name}：{self.content or ''}"


@dataclass
class Message:
    user: Optional[User] = None
    msg_type: Optional[str] = None
    time: Optional[datetime] = None
    content: Optional[str] = None
    images: list[str] = field(default_factory=list)
    comments: list[Comment] = field(default_factory=list)
    forward_content: Optional[str] = None
    topic_id: str = ""
    videos: list[str] = field(default_factory=list)
    music: list[dict] = field(default_factory=list)
    location: str = ""
    has_full_content: bool = True
    pic_total: int = 0

    def to_dict(self) -> dict:
        return {
            "username": self.user.username if self.user else None,
            "type": self.msg_type,
            "time": str(self.time) if self.time else None,
            "content": self.content,
            "images": json.dumps(self.images, ensure_ascii=False) if self.images else "",
            "comments": [c.to_dict() for c in self.comments],
            "avatar_url": self.user.avatar_url if self.user else None,
            "forward_content": self.forward_content,
            "topic_id": self.topic_id,
            "videos": json.dumps(self.videos, ensure_ascii=False) if self.videos else "",
            "music": json.dumps(self.music, ensure_ascii=False) if self.music else "",
            "location": self.location,
            "has_full_content": self.has_full_content,
            "pic_total": self.pic_total,
        }


@dataclass
class QzoneData:
    messages: list[Message] = field(default_factory=list)
    user_says: list[Message] = field(default_factory=list)
    leaves: list[Message] = field(default_factory=list)
    forward: list[Message] = field(default_factory=list)
    other: list[Message] = field(default_factory=list)
    friends: list[User] = field(default_factory=list)
    visitors: list[User] = field(default_factory=list)
    now_login_user: Optional[User] = None
    most_interactive_users: list[tuple] = field(default_factory=list)
    save_path: Optional[str] = None

    def reset(self):
        self.messages.clear()
        self.user_says.clear()
        self.leaves.clear()
        self.forward.clear()
        self.other.clear()
        self.friends.clear()
        self.visitors.clear()
        self.now_login_user = None
        self.most_interactive_users.clear()
        self.save_path = None
