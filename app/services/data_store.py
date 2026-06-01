from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Optional

from app.models import Comment, Message, QzoneData, User, Video
from app.utils.logger import log


class DataStore:
    """本地数据持久化存储。

    负责将完整的 QzoneData 数据保存到本地，并支持增量加载。
    与 IncrementalDownloader 配合使用，实现真正的增量更新。
    """

    DATA_FILENAME = "qzone_data.json"

    def __init__(self, save_path: str):
        self.save_path = save_path
        self._data_file = os.path.join(save_path, self.DATA_FILENAME)

    def _message_to_dict(self, msg: Message) -> dict:
        """将 Message 对象序列化为字典。"""
        return {
            "user": {
                "uin": msg.user.uin if msg.user else "",
                "username": msg.user.username if msg.user else "",
                "avatar_url": msg.user.avatar_url if msg.user else "",
                "link": msg.user.link if msg.user else "",
            } if msg.user else None,
            "msg_type": msg.msg_type,
            "time": msg.time.isoformat() if msg.time else None,
            "content": msg.content,
            "images": msg.images,
            "comments": [self._comment_to_dict(c) for c in msg.comments],
            "forward_content": msg.forward_content,
            "topic_id": msg.topic_id,
            "videos": [self._video_to_dict(v) for v in msg.videos],
            "music": msg.music,
            "location": msg.location,
            "has_full_content": msg.has_full_content,
            "pic_total": msg.pic_total,
            "has_video_hint": msg.has_video_hint,
        }

    def _comment_to_dict(self, comment: Comment) -> dict:
        """将 Comment 对象序列化为字典。"""
        return {
            "user": {
                "uin": comment.user.uin if comment.user else "",
                "username": comment.user.username if comment.user else "",
            } if comment.user else None,
            "time": comment.time.isoformat() if comment.time else None,
            "content": comment.content,
            "comment_type": comment.comment_type,
            "reply_to": comment.reply_to,
            "reply_to_uin": comment.reply_to_uin,
            "images": comment.images,
            "children": [self._comment_to_dict(c) for c in comment.children],
        }

    def _video_to_dict(self, video: Video) -> dict:
        """将 Video 对象序列化为字典。"""
        return {
            "url": video.url,
            "title": video.title,
            "duration": video.duration,
            "cover": video.cover,
            "size": video.size,
            "format": video.format,
            "vid": video.vid,
            "vtype": video.vtype,
            "width": video.width,
            "height": video.height,
            "source": video.source,
        }

    def _dict_to_message(self, data: dict) -> Message:
        """从字典反序列化为 Message 对象。"""
        if not isinstance(data, dict):
            return Message()
        user_data = data.get("user")
        user = None
        if user_data:
            user = User(
                uin=user_data.get("uin", ""),
                username=user_data.get("username", ""),
                avatar_url=user_data.get("avatar_url", ""),
                link=user_data.get("link", ""),
            )

        time_str = data.get("time")
        msg_time = None
        if time_str:
            try:
                msg_time = datetime.fromisoformat(time_str)
            except (ValueError, TypeError):
                pass

        msg = Message(
            user=user,
            msg_type=data.get("msg_type"),
            time=msg_time,
            content=data.get("content"),
            images=data.get("images", []),
            comments=[self._dict_to_comment(c) for c in data.get("comments", [])],
            forward_content=data.get("forward_content"),
            topic_id=data.get("topic_id", ""),
            videos=[self._dict_to_video(v) for v in data.get("videos", [])],
            music=data.get("music", []),
            location=data.get("location", ""),
            has_full_content=data.get("has_full_content", True),
            pic_total=data.get("pic_total", 0),
            has_video_hint=data.get("has_video_hint", False),
        )
        return msg

    def _dict_to_comment(self, data: dict) -> Comment:
        """从字典反序列化为 Comment 对象。"""
        if not isinstance(data, dict):
            return Comment()
        user_data = data.get("user")
        user = None
        if user_data:
            user = User(
                uin=user_data.get("uin", ""),
                username=user_data.get("username", ""),
            )

        time_str = data.get("time")
        c_time = None
        if time_str:
            try:
                c_time = datetime.fromisoformat(time_str)
            except (ValueError, TypeError):
                pass

        comment = Comment(
            user=user,
            time=c_time,
            content=data.get("content"),
            comment_type=data.get("comment_type", 0),
            reply_to=data.get("reply_to"),
            reply_to_uin=data.get("reply_to_uin", ""),
            images=data.get("images", []),
        )
        comment.children = [self._dict_to_comment(c) for c in data.get("children", [])]
        return comment

    def _dict_to_video(self, data: dict) -> Video:
        """从字典反序列化为 Video 对象。"""
        if not isinstance(data, dict):
            return Video()
        return Video(
            url=data.get("url", ""),
            title=data.get("title", ""),
            duration=data.get("duration", 0),
            cover=data.get("cover", ""),
            size=data.get("size", 0),
            format=data.get("format", ""),
            vid=data.get("vid", ""),
            vtype=data.get("vtype", 0),
            width=data.get("width", 0),
            height=data.get("height", 0),
            source=data.get("source", ""),
        )

    def save(self, data: QzoneData) -> bool:
        """保存完整的 QzoneData 到本地。"""
        try:
            os.makedirs(self.save_path, exist_ok=True)

            save_data = {
                "version": "2.0",
                "saved_at": datetime.now().isoformat(),
                "now_login_user": {
                    "uin": data.now_login_user.uin if data.now_login_user else "",
                    "username": data.now_login_user.username if data.now_login_user else "",
                } if data.now_login_user else None,
                "messages": [self._message_to_dict(m) for m in data.messages],
                "friends": [
                    {
                        "uin": f.uin,
                        "username": f.username,
                        "avatar_url": f.avatar_url,
                        "link": f.link,
                    }
                    for f in data.friends
                ],
            }

            tmp_file = self._data_file + ".tmp"
            try:
                with open(tmp_file, "w", encoding="utf-8") as f:
                    json.dump(save_data, f, ensure_ascii=False, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp_file, self._data_file)
            except Exception:
                if os.path.exists(tmp_file):
                    os.remove(tmp_file)
                raise

            log(f"[存储] 数据已保存到 {self._data_file} ({len(data.messages)} 条消息)", "success")
            return True
        except Exception as e:
            log(f"[存储] 保存数据失败: {e}", "error")
            return False

    def load(self) -> Optional[QzoneData]:
        """从本地加载完整的 QzoneData。"""
        try:
            if not os.path.exists(self._data_file):
                log("[存储] 本地数据文件不存在", "info")
                return None

            with open(self._data_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            qzone_data = QzoneData()
            qzone_data.save_path = self.save_path

            # 恢复登录用户
            user_data = data.get("now_login_user")
            if user_data:
                qzone_data.now_login_user = User(
                    uin=user_data.get("uin", ""),
                    username=user_data.get("username", ""),
                )

            # 恢复消息
            qzone_data.messages = [self._dict_to_message(m) for m in data.get("messages", [])]

            # 恢复好友
            qzone_data.friends = [
                User(
                    uin=f.get("uin", ""),
                    username=f.get("username", ""),
                    avatar_url=f.get("avatar_url", ""),
                    link=f.get("link", ""),
                )
                for f in data.get("friends", [])
                if isinstance(f, dict)
            ]

            saved_at = data.get("saved_at", "未知")
            log(f"[存储] 已加载本地数据: {len(qzone_data.messages)} 条消息, {len(qzone_data.friends)} 个好友 (保存于 {saved_at})", "info")
            return qzone_data
        except Exception as e:
            log(f"[存储] 加载数据失败: {e}", "error")
            return None

    def exists(self) -> bool:
        """检查本地数据文件是否存在。"""
        return os.path.exists(self._data_file)

    def get_info(self) -> dict:
        """获取本地数据文件信息。"""
        if not self.exists():
            return {"exists": False}

        try:
            stat = os.stat(self._data_file)
            return {
                "exists": True,
                "path": self._data_file,
                "size_bytes": stat.st_size,
                "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            }
        except Exception:
            return {"exists": False}
