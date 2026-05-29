from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import app.config as cfg


@dataclass(unsafe_hash=True)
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
class Video:
    url: str = ""
    title: str = ""
    duration: int = 0
    cover: str = ""
    size: int = 0
    format: str = ""
    vid: str = ""
    vtype: int = 0
    width: int = 0
    height: int = 0
    source: str = ""

    def to_dict(self) -> dict:
        return {
            "url": self.url,
            "title": self.title,
            "duration": self.duration,
            "cover": self.cover,
            "size": self.size,
            "format": self.format,
            "vid": self.vid,
            "vtype": self.vtype,
            "width": self.width,
            "height": self.height,
            "source": self.source,
        }


@dataclass
class Comment:
    user: Optional[User] = None
    time: Optional[datetime] = None
    content: Optional[str] = None
    comment_type: int = 0
    reply_to: Optional[str] = None
    reply_to_uin: str = ""
    children: list[Comment] = field(default_factory=list)
    images: list[str] = field(default_factory=list)

    def __hash__(self):
        return hash((self.content or "", self.comment_type, self.reply_to, getattr(self.user, 'uin', None) if self.user else None, self.time))

    def __eq__(self, other):
        if not isinstance(other, Comment):
            return NotImplemented
        return (self.content == other.content
                and self.comment_type == other.comment_type
                and self.reply_to == other.reply_to
                and (self.user.uin if self.user else None) == (other.user.uin if other.user else None)
                and self.time == other.time)

    def to_dict(self) -> dict:
        return {
            "username": self.user.username if self.user and self.user.username else None,
            "uin": self.user.uin if self.user and self.user.uin else None,
            "avatar_url": self.user.avatar_url if self.user and self.user.avatar_url else None,
            "time": str(self.time) if self.time else None,
            "content": self.content,
            "type": self.comment_type,
            "reply_to": self.reply_to,
            "reply_to_uin": self.reply_to_uin,
            "images": self.images,
            "children": [c.to_dict() for c in self.children],
        }

    def display_text(self) -> str:
        name = self.user.username if self.user and self.user.username else "未知"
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
    videos: list[Video] = field(default_factory=list)
    music: list[dict] = field(default_factory=list)
    location: str = ""
    has_full_content: bool = True
    pic_total: int = 0
    has_video_hint: bool = False  # 原始数据中有视频痕迹但视频URL缺失

    def __hash__(self):
        if self.topic_id:
            return hash(self.topic_id)
        return hash((self.content or "", self.msg_type, self.time, getattr(self.user, 'uin', None) if self.user else None))

    def __eq__(self, other):
        if not isinstance(other, Message):
            return NotImplemented
        if self.topic_id and other.topic_id:
            return self.topic_id == other.topic_id
        return (self.content == other.content
                and self.msg_type == other.msg_type
                and self.time == other.time
                and (self.user.uin if self.user else None) == (other.user.uin if other.user else None))

    def to_dict(self) -> dict:
        return {
            "username": self.user.username if self.user and self.user.username else None,
            "type": self.msg_type,
            "time": str(self.time) if self.time else None,
            "content": self.content,
            "images": json.dumps(self.images, ensure_ascii=False) if self.images else "",
            "comments": [c.to_dict() for c in self.comments],
            "avatar_url": self.user.avatar_url if self.user and self.user.avatar_url else None,
            "forward_content": self.forward_content,
            "topic_id": self.topic_id,
            "videos": json.dumps([v.to_dict() for v in self.videos], ensure_ascii=False) if self.videos else "",
            "music": json.dumps(self.music, ensure_ascii=False) if self.music else "",
            "location": self.location,
            "has_full_content": self.has_full_content,
            "pic_total": self.pic_total,
            "has_video_hint": self.has_video_hint,
        }


@dataclass
class QzoneData:
    messages: list[Message] = field(default_factory=list)
    user_says: list[Message] = field(default_factory=list)
    leaves: list[Message] = field(default_factory=list)
    forwards: list[Message] = field(default_factory=list)
    others: list[Message] = field(default_factory=list)
    friends: list[User] = field(default_factory=list)
    visitors: list[User] = field(default_factory=list)
    now_login_user: Optional[User] = None
    most_interactive_users: list[tuple] = field(default_factory=list)
    save_path: Optional[str] = None

    def reset(self):
        self.messages.clear()
        self.user_says.clear()
        self.leaves.clear()
        self.forwards.clear()
        self.others.clear()
        self.friends.clear()
        self.visitors.clear()
        self.now_login_user = None
        self.most_interactive_users.clear()
        self.save_path = None
