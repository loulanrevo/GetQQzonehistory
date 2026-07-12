from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Optional

import httpx

import app.config as cfg
from app.api.qzone import (
    RateLimiter,
    _apply_detail_content,
    _msg_needs_detail,
    _parse_pics_and_videos,
    fetch_all_board_messages,
    fetch_friends,
    fetch_message_list_only,
    fetch_single_message,
    smart_merge_messages,
)
from app.models import Message, QzoneData, User
from app.services.data_store import DataStore
from app.utils.logger import log, log_error_with_trace, log_section, log_step


@dataclass
class RequestFormat:
    """请求格式定义，用于本地存储和校验。"""

    endpoint: str
    params_template: dict[str, Any]
    headers_template: dict[str, str] = field(default_factory=dict)
    version: str = "1.0"
    created_at: str = ""

    def to_dict(self) -> dict:
        return {
            "endpoint": self.endpoint,
            "params_template": self.params_template,
            "headers_template": self.headers_template,
            "version": self.version,
            "created_at": self.created_at or datetime.now().isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> RequestFormat:
        return cls(
            endpoint=data.get("endpoint", ""),
            params_template=data.get("params_template", {}),
            headers_template=data.get("headers_template", {}),
            version=data.get("version", "1.0"),
            created_at=data.get("created_at", ""),
        )

    def compute_hash(self) -> str:
        """计算请求格式的哈希值，用于快速比对。"""
        content = json.dumps(
            {
                "endpoint": self.endpoint,
                "params_template": self.params_template,
                "headers_template": self.headers_template,
                "version": self.version,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(content.encode("utf-8")).hexdigest()


@dataclass
class CachedMessage:
    """本地缓存的消息摘要，用于增量对比。"""

    topic_id: str
    content_hash: str
    content_prefix_hash: str
    content_length: int = 0
    time_str: str = ""
    has_full_content: bool = False
    pic_count: int = 0
    video_count: int = 0
    comment_count: int = 0
    last_updated: str = ""

    def to_dict(self) -> dict:
        return {
            "topic_id": self.topic_id,
            "content_hash": self.content_hash,
            "content_prefix_hash": self.content_prefix_hash,
            "content_length": self.content_length,
            "time_str": self.time_str,
            "has_full_content": self.has_full_content,
            "pic_count": self.pic_count,
            "video_count": self.video_count,
            "comment_count": self.comment_count,
            "last_updated": self.last_updated,
        }

    @classmethod
    def from_dict(cls, data: dict) -> CachedMessage:
        return cls(
            topic_id=data.get("topic_id", ""),
            content_hash=data.get("content_hash", ""),
            content_prefix_hash=data.get("content_prefix_hash", ""),
            content_length=data.get("content_length", 0),
            time_str=data.get("time_str", ""),
            has_full_content=data.get("has_full_content", False),
            pic_count=data.get("pic_count", 0),
            video_count=data.get("video_count", 0),
            comment_count=data.get("comment_count", 0),
            last_updated=data.get("last_updated", ""),
        )


@dataclass
class IncrementalState:
    """增量下载的完整状态。"""

    uin: str = ""
    last_sync_time: str = ""
    message_formats: list[RequestFormat] = field(default_factory=list)
    board_formats: list[RequestFormat] = field(default_factory=list)
    cached_messages: list[CachedMessage] = field(default_factory=list)
    cached_board_messages: list[CachedMessage] = field(default_factory=list)
    cached_friends_hash: str = ""
    data_version: str = "1.0"

    def to_dict(self) -> dict:
        return {
            "uin": self.uin,
            "last_sync_time": self.last_sync_time,
            "message_formats": [f.to_dict() for f in self.message_formats],
            "board_formats": [f.to_dict() for f in self.board_formats],
            "cached_messages": [m.to_dict() for m in self.cached_messages],
            "cached_board_messages": [m.to_dict() for m in self.cached_board_messages],
            "cached_friends_hash": self.cached_friends_hash,
            "data_version": self.data_version,
        }

    @classmethod
    def from_dict(cls, data: dict) -> IncrementalState:
        if not isinstance(data, dict):
            return cls()
        msg_formats_raw = data.get("message_formats", [])
        board_formats_raw = data.get("board_formats", [])
        cached_msgs_raw = data.get("cached_messages", [])
        cached_board_raw = data.get("cached_board_messages", [])
        return cls(
            uin=data.get("uin", ""),
            last_sync_time=data.get("last_sync_time", ""),
            message_formats=[RequestFormat.from_dict(f) for f in msg_formats_raw if isinstance(f, dict)],
            board_formats=[RequestFormat.from_dict(f) for f in board_formats_raw if isinstance(f, dict)],
            cached_messages=[CachedMessage.from_dict(m) for m in cached_msgs_raw if isinstance(m, dict)],
            cached_board_messages=[CachedMessage.from_dict(m) for m in cached_board_raw if isinstance(m, dict)],
            cached_friends_hash=data.get("cached_friends_hash", ""),
            data_version=data.get("data_version", "1.0"),
        )


class RetryWithBackoff:
    """带指数退避的重试机制。"""

    def __init__(
        self,
        max_retries: int = 5,
        base_delay: float = 2.0,
        max_delay: float = 60.0,
        retryable_exceptions: tuple = (httpx.HTTPStatusError, httpx.TimeoutException, httpx.ConnectError),
    ):
        if not isinstance(max_retries, int) or max_retries < 1:
            raise ValueError(f"max_retries 必须为正整数，当前值: {max_retries}")
        if base_delay <= 0:
            raise ValueError(f"base_delay 必须大于 0，当前值: {base_delay}")
        if max_delay <= 0:
            raise ValueError(f"max_delay 必须大于 0，当前值: {max_delay}")
        if max_delay < base_delay:
            raise ValueError(f"max_delay ({max_delay}) 不能小于 base_delay ({base_delay})")
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.retryable_exceptions = retryable_exceptions

    def _is_rate_limit(self, error: Exception) -> bool:
        """判断错误是否由限流引起。"""
        if isinstance(error, httpx.HTTPStatusError):
            if error.response.status_code in (429, 503, 502, 500):
                return True
        error_str = str(error).lower()
        return any(kw in error_str for kw in ("使用人数过多", "频繁", "限制", "rate limit", "too many requests"))

    async def execute(self, operation: Callable, *args, **kwargs):
        """执行操作，失败时自动重试。"""
        last_error = None
        for attempt in range(self.max_retries):
            try:
                return await operation(*args, **kwargs)
            except Exception as e:
                last_error = e
                is_rate_limit = self._is_rate_limit(e)

                if not is_rate_limit and not isinstance(e, self.retryable_exceptions):
                    raise

                if attempt >= self.max_retries - 1:
                    break

                # 指数退避计算延迟
                delay = self.base_delay * (2 ** attempt)
                if is_rate_limit:
                    delay *= 2  # 限流时等待更久
                delay = min(delay, self.max_delay)

                log(f"[重试] 操作失败 ({attempt + 1}/{self.max_retries})，{delay:.1f}秒后重试: {e}", "warning")
                await asyncio.sleep(delay)

        log_error_with_trace(f"操作最终失败，已重试{self.max_retries}次: {last_error}")
        if last_error is not None:
            raise last_error
        raise RuntimeError("操作失败，但未捕获到具体异常")


class IncrementalDownloader:
    """增量下载管理器。

    核心功能：
    1. 本地数据缓存与对比
    2. 请求格式存储与校验
    3. 增量更新策略
    4. 限流控制与重试
    """

    STATE_FILENAME = "incremental_state.json"
    REQUEST_FORMATS_FILENAME = "request_formats.json"

    def __init__(self, save_path: str, uin: str = ""):
        # 输入验证
        if not save_path or not isinstance(save_path, str):
            raise ValueError(f"save_path 必须为非空字符串，当前值: {save_path}")
        if not os.path.isabs(save_path):
            save_path = os.path.abspath(save_path)
        if uin is not None and not isinstance(uin, str):
            uin = str(uin)

        self.save_path = save_path
        self.uin = uin or ""
        self.state = IncrementalState(uin=self.uin)
        self.rate_limiter = RateLimiter(max_requests=5, time_window=2.0, min_interval=0.3)
        self.retry_handler = RetryWithBackoff(
            max_retries=cfg.MAX_RETRIES,
            base_delay=cfg.RETRY_DELAY_BASE,
        )
        self._state_file = os.path.join(save_path, self.STATE_FILENAME)
        self._formats_file = os.path.join(save_path, self.REQUEST_FORMATS_FILENAME)
        self._data_store = DataStore(save_path)

    def _load_state(self) -> bool:
        """从本地加载增量状态。"""
        try:
            if not os.path.exists(self._state_file):
                log("[增量] 本地状态文件不存在，将创建新状态", "info")
                return False

            with open(self._state_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            loaded = IncrementalState.from_dict(data)
            if loaded.uin != self.uin:
                log(f"[增量] UIN不匹配 (本地={loaded.uin}, 当前={self.uin})，重新创建状态", "warning")
                return False

            self.state = loaded
            log(f"[增量] 已加载本地状态，上次同步: {loaded.last_sync_time or '从未'}", "info")
            return True
        except json.JSONDecodeError as e:
            log(f"[增量] 状态文件JSON损坏: {e}", "error")
            backup_path = self._state_file + ".corrupted"
            try:
                os.replace(self._state_file, backup_path)
                log(f"[增量] 已将损坏的状态文件备份到: {backup_path}", "warning")
            except Exception:
                pass
            return False
        except Exception as e:
            log(f"[增量] 加载本地状态失败: {e}", "error")
            return False

    def _save_state(self):
        """保存增量状态到本地（原子写入）。"""
        try:
            self.state.last_sync_time = datetime.now().isoformat()
            state_data = self.state.to_dict()

            # 使用临时文件进行原子写入，避免进程崩溃导致状态文件损坏
            temp_file = self._state_file + ".tmp"
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump(state_data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())

            # 原子替换
            os.replace(temp_file, self._state_file)
        except Exception as e:
            log(f"[增量] 保存状态失败: {e}", "error")
            # 清理临时文件
            temp_file = self._state_file + ".tmp"
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except Exception:
                    pass

    def _compute_content_fingerprint(self, content: str | None) -> str:
        """计算内容前缀指纹。

        QQ 空间列表接口返回的长说说默认是截断版本，但截断点之前的前缀文本
        通常是稳定的。用前缀指纹做变更判断，可以避免"本地完整内容 vs 列表
        截断内容"导致的误判，从而减少不必要的详情 API 调用。
        """
        text = (content or "").strip()
        # 只取前 120 个字符作为前缀；列表接口的截断阈值经验上在 150 字左右
        prefix = text[:120]
        # 归一化：去除空白和常见截断提示词，降低格式差异导致的 hash 变化
        prefix = re.sub(r"\s+", "", prefix)
        for marker in ("查看全文", "展开全文", "全文"):
            prefix = prefix.replace(marker, "")
        return hashlib.sha256(prefix.encode("utf-8")).hexdigest()[:32]

    def _compute_message_hash(self, msg: Message) -> str:
        """计算消息内容的哈希值。

        基于内容前缀指纹 + 元数据，而不是完整内容。因为列表接口返回的内容
        是截断的，用完整内容做 hash 会导致已补全的消息每次都被判定为"变更"。
        """
        prefix_hash = self._compute_content_fingerprint(msg.content)
        data = f"{prefix_hash}|{msg.pic_total}|{len(msg.videos)}|{len(msg.comments)}"
        return hashlib.sha256(data.encode("utf-8")).hexdigest()[:32]

    def _message_to_cache(self, msg: Message) -> CachedMessage:
        """将消息转换为缓存记录。"""
        return CachedMessage(
            topic_id=msg.topic_id or "",
            content_hash=self._compute_message_hash(msg),
            content_prefix_hash=self._compute_content_fingerprint(msg.content),
            content_length=len(msg.content or ""),
            time_str=str(msg.time) if msg.time else "",
            has_full_content=msg.has_full_content,
            pic_count=len(msg.images),
            video_count=len(msg.videos),
            comment_count=len(msg.comments),
            last_updated=datetime.now().isoformat(),
        )

    def _build_request_formats(self) -> tuple[list[RequestFormat], list[RequestFormat]]:
        """构建当前应有的请求格式定义。

        分析历史时间范围，生成对应的请求格式模板。
        """

        # 说说列表请求格式
        msg_formats = [
            RequestFormat(
                endpoint=cfg.MSGLIST_URL,
                params_template={
                    "uin": "{uin}",
                    "ftype": "0",
                    "sort": "0",
                    "pos": "{pos}",
                    "num": str(cfg.PAGE_SIZE),
                    "replynum": "100",
                    "g_tk": "{g_tk}",
                    "callback": "_preloadCallback",
                    "code_version": "1",
                    "format": "jsonp",
                    "need_private_comment": "1",
                    "not_trunc_con": "1",
                },
                version=cfg.VERSION,
            ),
        ]

        # 留言板请求格式
        board_formats = [
            RequestFormat(
                endpoint=cfg.BOARD_URL,
                params_template={
                    "hostUin": "{uin}",
                    "uin": "{uin}",
                    "format": "jsonp",
                    "inCharset": "utf-8",
                    "outCharset": "utf-8",
                    "g_tk": "{g_tk}",
                    "pos": "{pos}",
                    "num": str(cfg.PAGE_SIZE),
                    "callback": "_preloadCallback",
                },
                version=cfg.VERSION,
            ),
        ]

        return msg_formats, board_formats

    def _save_request_formats(self, msg_formats: list[RequestFormat], board_formats: list[RequestFormat]):
        """将请求格式保存到本地。"""
        try:
            data = {
                "saved_at": datetime.now().isoformat(),
                "version": cfg.VERSION,
                "message_formats": [f.to_dict() for f in msg_formats],
                "board_formats": [f.to_dict() for f in board_formats],
            }
            with open(self._formats_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            log("[增量] 请求格式已保存到本地", "info")
        except Exception as e:
            log(f"[增量] 保存请求格式失败: {e}", "error")

    def _load_request_formats(self) -> tuple[list[RequestFormat], list[RequestFormat]] | None:
        """从本地加载请求格式。"""
        try:
            if not os.path.exists(self._formats_file):
                return None

            with open(self._formats_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            msg_formats = [RequestFormat.from_dict(f) for f in data.get("message_formats", [])]
            board_formats = [RequestFormat.from_dict(f) for f in data.get("board_formats", [])]
            return msg_formats, board_formats
        except Exception as e:
            log(f"[增量] 加载请求格式失败: {e}", "error")
            return None

    def _validate_request_formats(
        self,
        current_msg_formats: list[RequestFormat],
        current_board_formats: list[RequestFormat],
    ) -> bool:
        """校验当前请求格式与本地存储是否一致。

        关键修复：sync_messages 传 (msg_formats, [])，sync_board_messages 传
        ([], board_formats)。旧版会对空列表也做比对，导致两个方法互相覆盖
        对方的格式存储，形成"每次都判定格式变更 → 每次全量同步"的死循环。

        修复策略：空列表表示"本次不校验该类型"，跳过比对并保留已存储的值。

        Returns:
            True 如果一致（或本次不校验），False 如果不一致需要重新获取
        """
        stored = self._load_request_formats()
        if stored is None:
            log("[增量] 本地请求格式不存在，首次运行将保存", "info")
            self._save_request_formats(current_msg_formats, current_board_formats)
            return True  # 首次运行，允许继续

        stored_msg_formats, stored_board_formats = stored

        # 只校验非空的格式列表；空列表表示本次不校验该类型
        # 额外修复：如果存储中某类型为空但当前非空，是旧版 bug 导致的残缺数据
        # （sync_messages 和 sync_board_messages 互相覆盖），自动修复而非触发全量同步
        msg_match = True
        if current_msg_formats:
            if not stored_msg_formats:
                log("[增量] 检测到说说格式存储为空(旧版bug残留)，自动修复", "info")
            else:
                current_msg_hashes = {f.compute_hash() for f in current_msg_formats}
                stored_msg_hashes = {f.compute_hash() for f in stored_msg_formats}
                msg_match = current_msg_hashes == stored_msg_hashes
                if not msg_match:
                    log("[增量] 说说请求格式已变更，需要更新", "warning")
                    diff_current = current_msg_hashes - stored_msg_hashes
                    diff_stored = stored_msg_hashes - current_msg_hashes
                    if diff_current:
                        log(f"[增量] 新增格式哈希: {list(diff_current)[:2]}", "debug")
                    if diff_stored:
                        log(f"[增量] 移除格式哈希: {list(diff_stored)[:2]}", "debug")

        board_match = True
        if current_board_formats:
            if not stored_board_formats:
                log("[增量] 检测到留言板格式存储为空(旧版bug残留)，自动修复", "info")
            else:
                current_board_hashes = {f.compute_hash() for f in current_board_formats}
                stored_board_hashes = {f.compute_hash() for f in stored_board_formats}
                board_match = current_board_hashes == stored_board_hashes
                if not board_match:
                    log("[增量] 留言板请求格式已变更，需要更新", "warning")

        if msg_match and board_match:
            log("[增量] 请求格式校验通过，与本地存储一致", "info")
            # 即使匹配，也保存一次以修复旧版 bug 残留的空格式
            if (current_msg_formats and not stored_msg_formats) or \
               (current_board_formats and not stored_board_formats):
                save_msg = current_msg_formats if current_msg_formats else stored_msg_formats
                save_board = current_board_formats if current_board_formats else stored_board_formats
                self._save_request_formats(save_msg, save_board)
            return True

        # 格式不一致，更新本地存储
        # 保留未变更的格式（空列表时用已存储的值），避免互相覆盖
        save_msg = current_msg_formats if current_msg_formats else stored_msg_formats
        save_board = current_board_formats if current_board_formats else stored_board_formats
        self._save_request_formats(save_msg, save_board)
        return False

    def _find_changed_messages(
        self,
        fetched_messages: list[Message],
        cached_messages: list[CachedMessage],
    ) -> tuple[list[Message], list[Message], list[CachedMessage]]:
        """对比获取到的消息与本地缓存，找出新增和变更的消息。

        判定逻辑（优先级从高到低）：
        1. 本地无此消息 → 新增（需要详情）
        2. 本地已有完整内容且内容长度 >= 列表返回长度 → 跳过（本地已完整）
        3. 前缀不同 → 内容真正变更（需要详情）
        4. 前缀相同但本地不完整且内容看起来截断 → 继续补全（需要详情）
        5. 其他情况 → 跳过

        Returns:
            (新增消息列表, 变更消息列表, 需要移除的缓存列表)
        """
        cached_map = {c.topic_id: c for c in cached_messages if c.topic_id}
        new_messages: list[Message] = []
        changed_messages: list[Message] = []
        removed_cache: list[CachedMessage] = []

        fetched_ids = set()
        for msg in fetched_messages:
            tid = msg.topic_id
            if not tid:
                continue
            fetched_ids.add(tid)

            cached = cached_map.get(tid)
            if cached is None:
                new_messages.append(msg)
                continue

            current_prefix_hash = self._compute_content_fingerprint(msg.content)
            fetched_content_len = len(msg.content or "")

            # 核心优化：如果本地已有完整内容，且本地内容长度 >= 列表返回的长度，
            # 说明本地版本已经不比列表差（甚至更完整），不需要再请求详情。
            # 列表接口返回的是截断版，本地完整版必然 >= 列表版长度。
            if cached.has_full_content and cached.content_length >= fetched_content_len:
                continue

            # 如果前缀不同，说明内容真正发生了变更
            if current_prefix_hash != cached.content_prefix_hash:
                log(f"[增量] 消息 {tid} 内容前缀变更，标记更新", "debug")
                changed_messages.append(msg)
                continue

            # 前缀相同：如果本地不完整，且列表返回的内容看起来被截断，尝试补全
            if not cached.has_full_content:
                if any(_msg_needs_detail(msg)):
                    log(f"[增量] 消息 {tid} 本地内容不完整(本地{cached.content_length}字/列表{fetched_content_len}字)，继续补全", "debug")
                    changed_messages.append(msg)
                continue

            # 本地标记完整但内容长度比列表短（异常情况），尝试补全
            if cached.content_length < fetched_content_len:
                log(f"[增量] 消息 {tid} 本地内容短于列表(本地{cached.content_length}字/列表{fetched_content_len}字)，补全", "debug")
                changed_messages.append(msg)

        # 找出本地有但远端已删除的消息
        for tid, cached in cached_map.items():
            if tid not in fetched_ids:
                removed_cache.append(cached)

        return new_messages, changed_messages, removed_cache

    def _merge_messages(
        self,
        existing: list[Message],
        new_messages: list[Message],
        changed_messages: list[Message],
    ) -> list[Message]:
        """合并消息列表，保留最新数据。"""
        existing_map = {m.topic_id: m for m in existing if m.topic_id}

        # 添加新消息
        for msg in new_messages:
            if msg.topic_id not in existing_map:
                existing_map[msg.topic_id] = msg

        # 更新变更的消息（保留更完整的版本）
        for msg in changed_messages:
            tid = msg.topic_id
            if not tid:
                continue
            if tid in existing_map:
                old = existing_map[tid]
                # 选择内容更完整的版本
                old_len = len(old.content or "")
                new_len = len(msg.content or "")
                # 判断新版本是否更完整：内容更长或图片更多
                new_is_better = new_len > old_len or len(msg.images) > len(old.images)
                # 如果长度相同但内容不同，也更新（可能修正了截断标记等）
                content_changed = new_len == old_len and msg.content != old.content

                if new_is_better or content_changed:
                    # 保留旧消息中更完整的部分
                    if len(msg.images) < len(old.images):
                        msg.images = old.images
                    if new_len < old_len:
                        msg.content = old.content
                        msg.has_full_content = old.has_full_content
                    existing_map[tid] = msg
                else:
                    # 合并数据：图片取并集，内容取最长
                    if len(msg.images) > len(old.images):
                        old.images = msg.images
                    if new_len > old_len:
                        old.content = msg.content
                        old.has_full_content = msg.has_full_content
                    # 合并视频
                    old_video_urls = {v.url for v in old.videos if v.url}
                    for new_video in msg.videos:
                        if new_video.url and new_video.url not in old_video_urls:
                            old.videos.append(new_video)
                            old_video_urls.add(new_video.url)
            else:
                existing_map[tid] = msg

        return list(existing_map.values())

    async def sync_messages(
        self,
        client: httpx.AsyncClient,
        cookies: dict,
        login_uin: str,
        progress_callback: Optional[Callable] = None,
    ) -> list[Message]:
        """增量同步说说数据（真正增量版）。

        核心改进（相比旧版）：
        1. 使用 fetch_message_list_only 仅拉取列表，不再在列表阶段全量补全详情
        2. 本地已有完整内容的消息直接保留，不重复请求详情接口
        3. 仅对"新增 / 内容真正变更 / 本地仍不完整"的消息请求详情
        4. 详情补全后立即持久化到 qzone_data.json，避免中间失败丢失成果
        5. 缓存记录 content_length，用长度对比精准判断是否需要补全

        流程：
        1. 加载本地状态与已有完整数据
        2. 校验请求格式
        3. 仅拉取列表（不触发详情）
        4. 对比差异：新增 / 变更 / 已完整可跳过
        5. 合并：以本地完整内容为主，列表数据补充元数据
        6. 按需补全详情（仅对需要的消息）
        7. 持久化完整数据 + 更新缓存状态
        """
        log_section("增量同步说说")

        # 1. 加载本地状态
        has_local = self._load_state()

        # 2. 构建并校验请求格式
        current_msg_formats, _ = self._build_request_formats()
        formats_valid = self._validate_request_formats(current_msg_formats, [])

        if not formats_valid:
            log("[增量] 请求格式变更，执行全量同步", "warning")
            has_local = False

        # 3. 仅拉取列表（不触发详情补全）——这是减少 API 调用的关键
        async def _fetch_list_with_rate_limit():
            async with self.rate_limiter:
                return await fetch_message_list_only(client, cookies, login_uin, progress_callback)

        try:
            fetched_messages = await self.retry_handler.execute(_fetch_list_with_rate_limit)
        except Exception as e:
            log(f"[增量] 获取说说列表失败: {e}", "error")
            if has_local:
                log("[增量] 使用本地缓存数据", "warning")
                return self._restore_messages_from_cache(self.state.cached_messages)
            raise

        if not fetched_messages:
            log("[增量] 未获取到说说数据", "warning")
            if has_local:
                return self._restore_messages_from_cache(self.state.cached_messages)
            return []

        # 4. 加载本地已有完整内容
        existing = self._restore_messages_from_cache(self.state.cached_messages) if has_local else []
        existing_map = {m.topic_id: m for m in existing if m.topic_id}

        if not has_local:
            # 首次同步：所有消息都来自列表，对需要详情的逐条补全
            log(f"[增量] 首次同步，共 {len(fetched_messages)} 条说说，按需补全详情", "info")
            result = list(fetched_messages)
            result_map = {m.topic_id: m for m in result if m.topic_id}

            msgs_needing_detail = [
                m for m in result if m.topic_id and any(_msg_needs_detail(m))
            ]
            if msgs_needing_detail:
                log(f"[增量] 首次同步需要补全 {len(msgs_needing_detail)} 条详情", "info")
                await self._fetch_and_apply_details(client, cookies, msgs_needing_detail, result_map)

            # 持久化完整数据（保留已有的好友数据）
            self._save_messages_preserving_friends(result)
            self.state.cached_messages = [self._message_to_cache(m) for m in result]
            self._save_state()
            log(f"[增量] 首次同步完成，当前共 {len(result)} 条说说", "success")
            return result

        # 5. 增量对比
        new_msgs, changed_msgs, removed = self._find_changed_messages(
            fetched_messages, self.state.cached_messages
        )

        log(
            f"[增量] 对比结果: 新增={len(new_msgs)} 变更={len(changed_msgs)} 删除={len(removed)}",
            "info",
        )

        # 6. 合并：以本地完整内容为主，列表数据补充元数据和新消息
        #    使用 smart_merge：existing(有完整内容) 为 primary，fetched(列表) 为 secondary
        removed_ids = {c.topic_id for c in removed}
        # 先过滤掉已删除的本地消息
        existing_to_keep = [m for m in existing if m.topic_id not in removed_ids]
        merged = smart_merge_messages(existing_to_keep, fetched_messages)
        result_map = {m.topic_id: m for m in merged if m.topic_id}

        # 如果完全无变化，直接返回本地数据（已含完整内容）
        if not new_msgs and not changed_msgs and not removed:
            log("[增量] 数据无变化，跳过更新", "info")
            # 仍然持久化一次，确保本地文件与缓存一致
            self._save_messages_preserving_friends(list(result_map.values()))
            return list(result_map.values())

        # 7. 确定需要补全详情的消息
        #    只对"新增 + 变更"且确实需要详情的消息请求，已有完整内容的跳过
        msgs_needing_detail = []
        for msg in new_msgs + changed_msgs:
            tid = msg.topic_id
            if not tid:
                continue
            result_msg = result_map.get(tid)
            if result_msg is None:
                continue
            # 如果结果消息（合并后）已有完整内容且不需要详情，跳过
            if result_msg.has_full_content and not any(_msg_needs_detail(result_msg)):
                continue
            # 本地内容长度已经 >= 列表长度，说明本地更完整，不需要详情
            fetched_len = len(msg.content or "")
            if result_msg.has_full_content and len(result_msg.content or "") >= fetched_len:
                continue
            msgs_needing_detail.append(result_msg)

        if msgs_needing_detail:
            log_step(
                "增量补全",
                f"对 {len(msgs_needing_detail)} 条消息获取完整内容（受官方接口限制，将逐条请求，触发限流可稍后重试）",
            )
            await self._fetch_and_apply_details(client, cookies, msgs_needing_detail, result_map)

        # 8. 持久化完整数据 + 更新缓存状态
        result = list(result_map.values())
        self._save_messages_preserving_friends(result)
        self.state.cached_messages = [self._message_to_cache(m) for m in result]
        self._save_state()

        log(f"[增量] 同步完成，当前共 {len(result)} 条说说", "success")
        return result

    async def _fetch_and_apply_details(
        self,
        client: httpx.AsyncClient,
        cookies: dict,
        msgs_to_detail: list[Message],
        result_map: dict[str, Message],
    ):
        """对指定消息批量获取详情并应用到结果中。

        包含限流控制、断点续传、图片/视频补全。被限流时自动退避，
        连续限流达到阈值时暂停，剩余消息留待下次同步。
        """
        if not msgs_to_detail:
            return

        detail_rate_limiter = RateLimiter(max_requests=3, time_window=2.0, min_interval=0.5)
        consecutive_rate_limits = 0
        MAX_CONSECUTIVE_RATE_LIMITS = 5
        DETAIL_BATCH_SIZE = 5
        DETAIL_BATCH_DELAY = 2.0
        completed = 0
        failed = 0

        for idx, msg in enumerate(msgs_to_detail):
            need_expand, need_pics, need_videos = _msg_needs_detail(msg)
            content_len = len(msg.content or "") if msg.content else 0
            log(
                f"[详情] {idx + 1}/{len(msgs_to_detail)} | topicId={msg.topic_id} | "
                f"展开={need_expand} 图片{len(msg.images)}/{msg.pic_total} 视频{len(msg.videos)}个 | 内容{content_len}字",
                "debug",
            )

            host_uin = msg.user.uin if msg.user else ""

            try:
                await detail_rate_limiter.acquire()
                detail_data = await fetch_single_message(
                    client, cookies, msg.topic_id,
                    host_uin=host_uin,
                    need_full_content=need_expand,
                )

                # 检测限流
                is_rate_limited = False
                if detail_data is None:
                    is_rate_limited = True
                elif detail_data.get("code") != 0:
                    msg_text = detail_data.get("message", "")
                    if "使用人数过多" in msg_text or "频繁" in msg_text or "限制" in msg_text:
                        is_rate_limited = True

                if is_rate_limited:
                    consecutive_rate_limits += 1
                    if consecutive_rate_limits >= MAX_CONSECUTIVE_RATE_LIMITS:
                        log(
                            f"[API限流] 连续{MAX_CONSECUTIVE_RATE_LIMITS}次被限流，暂停详情获取。"
                            f"已处理 {idx}/{len(msgs_to_detail)} 条，剩余下次继续",
                            "warning",
                        )
                        break
                    extra_delay = cfg.RETRY_DELAY_BASE * (2 ** min(consecutive_rate_limits, 4))
                    log(f"[API限流] 详情获取被限流，额外等待 {extra_delay:.1f} 秒", "warning")
                    await asyncio.sleep(extra_delay)
                    continue
                else:
                    consecutive_rate_limits = max(0, consecutive_rate_limits - 1)

                if detail_data and detail_data.get("code") == 0:
                    detail = detail_data.get("data", {}) or detail_data

                    if need_expand:
                        _apply_detail_content(msg, detail, raw_response=detail_data)

                    if need_pics or need_videos:
                        detail_images, detail_videos = _parse_pics_and_videos(detail)
                        if not detail_images and not detail_videos:
                            detail_images, detail_videos = _parse_pics_and_videos(detail_data)
                        if need_pics and detail_images:
                            merged_images = list(dict.fromkeys(msg.images + detail_images))
                            msg.images = merged_images
                        if need_videos and detail_videos:
                            existing_urls = {v.url for v in msg.videos if v.url}
                            for dv in detail_videos:
                                if dv.url and dv.url not in existing_urls:
                                    msg.videos.append(dv)
                                    existing_urls.add(dv.url)

                    completed += 1
                else:
                    failed += 1
                    log(f"[详情] 获取失败 topicId={msg.topic_id}", "warning")

            except Exception as e:
                failed += 1
                log(f"[详情] 获取异常 topicId={msg.topic_id}: {e}", "error")

            # 批次间休息
            if (idx + 1) % DETAIL_BATCH_SIZE == 0 and idx < len(msgs_to_detail) - 1:
                log(f"[详情] 批次休息 {DETAIL_BATCH_DELAY:.1f}秒(已处理{idx + 1}/{len(msgs_to_detail)})", "debug")
                await asyncio.sleep(DETAIL_BATCH_DELAY)

        log(f"[详情] 补全完成: 成功 {completed} 条, 失败 {failed} 条", "success")

    def _save_messages_preserving_friends(self, messages: list[Message]):
        """将消息保存到 qzone_data.json，保留已有的好友数据。

        增量同步后立即持久化完整内容，避免依赖外部调用 save_full_data。
        加载已有数据 -> 替换消息 -> 原子写入。
        """
        try:
            existing_data = self._data_store.load()
            qzone_data = QzoneData()
            qzone_data.save_path = self.save_path
            qzone_data.messages = messages
            # 保留已有的登录用户和好友数据
            if existing_data:
                qzone_data.now_login_user = existing_data.now_login_user
                qzone_data.friends = existing_data.friends
            self._data_store.save(qzone_data)
        except Exception as e:
            log(f"[增量] 持久化消息数据失败: {e}", "error")

    def _save_board_messages_preserving(self, board_messages: list[Message]):
        """将留言板消息保存到 qzone_data.json，保留已有的说说和好友数据。

        加载已有数据 -> 保留说说(msg_type != "留言") -> 替换留言 -> 原子写入。
        """
        try:
            existing_data = self._data_store.load()
            qzone_data = QzoneData()
            qzone_data.save_path = self.save_path
            # 保留已有的说说消息
            if existing_data and existing_data.messages:
                say_messages = [m for m in existing_data.messages if m.msg_type != "留言"]
                qzone_data.messages = say_messages + board_messages
            else:
                qzone_data.messages = board_messages
            # 保留已有的登录用户和好友数据
            if existing_data:
                qzone_data.now_login_user = existing_data.now_login_user
                qzone_data.friends = existing_data.friends
            self._data_store.save(qzone_data)
        except Exception as e:
            log(f"[增量] 持久化留言板数据失败: {e}", "error")

    async def sync_board_messages(
        self,
        client: httpx.AsyncClient,
        cookies: dict,
        progress_callback: Optional[Callable] = None,
    ) -> list[Message]:
        """增量同步留言板数据。

        改进：合并后立即持久化到 qzone_data.json（保留说说和好友数据），
        避免依赖外部 save_full_data 调用。
        """
        log_section("增量同步留言板")

        has_local = self._load_state()
        _, current_board_formats = self._build_request_formats()
        formats_valid = self._validate_request_formats([], current_board_formats)

        if not formats_valid:
            log("[增量] 留言板请求格式变更，执行全量同步", "warning")
            has_local = False

        async def _fetch_with_rate_limit():
            async with self.rate_limiter:
                return await fetch_all_board_messages(client, cookies, progress_callback)

        try:
            fetched_messages = await self.retry_handler.execute(_fetch_with_rate_limit)
        except Exception as e:
            log(f"[增量] 获取留言板数据失败: {e}", "error")
            if has_local:
                log("[增量] 使用本地缓存留言板数据", "warning")
                return self._restore_board_messages_from_cache(self.state.cached_board_messages)
            raise

        if not has_local:
            log(f"[增量] 首次同步留言板，保存 {len(fetched_messages)} 条", "info")
            self._save_board_messages_preserving(fetched_messages)
            self.state.cached_board_messages = [self._message_to_cache(m) for m in fetched_messages]
            self._save_state()
            return fetched_messages

        new_msgs, changed_msgs, removed = self._find_changed_messages(
            fetched_messages, self.state.cached_board_messages
        )

        log(
            f"[增量] 留言板对比: 新增={len(new_msgs)} 变更={len(changed_msgs)} 删除={len(removed)}",
            "info",
        )

        if not new_msgs and not changed_msgs and not removed:
            log("[增量] 留言板数据无变化", "info")
            return self._restore_board_messages_from_cache(self.state.cached_board_messages)

        existing_board = self._restore_board_messages_from_cache(self.state.cached_board_messages)
        removed_ids = {c.topic_id for c in removed}
        existing_to_keep = [m for m in existing_board if m.topic_id not in removed_ids]
        merged = smart_merge_messages(existing_to_keep, fetched_messages)

        # 立即持久化（保留说说和好友数据）
        self._save_board_messages_preserving(merged)
        self.state.cached_board_messages = [self._message_to_cache(m) for m in merged]
        self._save_state()

        log(f"[增量] 留言板同步完成，当前共 {len(merged)} 条", "success")
        return merged

    async def sync_friends(
        self,
        client: httpx.AsyncClient,
        cookies: dict,
    ) -> list[User]:
        """增量同步好友列表。"""
        log_section("增量同步好友")

        has_local = self._load_state()

        async def _fetch_with_rate_limit():
            async with self.rate_limiter:
                return await fetch_friends(client, cookies)

        try:
            fetched_friends = await self.retry_handler.execute(_fetch_with_rate_limit)
        except Exception as e:
            log(f"[增量] 获取好友列表失败: {e}", "error")
            return []

        # 计算好友列表哈希
        friends_data = sorted([(f.uin, f.username) for f in fetched_friends if f.uin])
        current_hash = hashlib.sha256(
            json.dumps(friends_data, ensure_ascii=False).encode("utf-8")
        ).hexdigest()[:32]

        if has_local and self.state.cached_friends_hash == current_hash:
            log("[增量] 好友列表无变化", "info")
            return fetched_friends

        self.state.cached_friends_hash = current_hash
        self._save_state()

        if has_local:
            log("[增量] 好友列表已更新", "info")
        else:
            log(f"[增量] 首次同步好友，共 {len(fetched_friends)} 人", "info")

        return fetched_friends

    def _restore_messages_from_cache(self, _cached: list[CachedMessage]) -> list[Message]:
        """从本地 DataStore 恢复完整的消息对象。"""
        qzone_data = self._data_store.load()
        if qzone_data and qzone_data.messages:
            return [m for m in qzone_data.messages if m.msg_type != "留言"]
        return []

    def _restore_board_messages_from_cache(self, _cached: list[CachedMessage]) -> list[Message]:
        """从本地 DataStore 恢复留言板消息。"""
        qzone_data = self._data_store.load()
        if qzone_data and qzone_data.messages:
            return [m for m in qzone_data.messages if m.msg_type == "留言"]
        return []

    def save_full_data(self, data: QzoneData):
        """保存完整的 QzoneData 到本地。"""
        self._data_store.save(data)

    def clear_cache(self):
        """清除本地缓存。"""
        errors = []
        for file_path in (self._state_file, self._formats_file):
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except Exception as e:
                    errors.append(f"{os.path.basename(file_path)}: {e}")
        data_file = os.path.join(self.save_path, DataStore.DATA_FILENAME)
        if os.path.exists(data_file):
            try:
                os.remove(data_file)
            except Exception as e:
                errors.append(f"{DataStore.DATA_FILENAME}: {e}")
        self.state = IncrementalState(uin=self.uin)
        if errors:
            log(f"[增量] 清除缓存部分失败: {', '.join(errors)}", "error")
        else:
            log("[增量] 本地缓存已清除", "info")

    def get_stats(self) -> dict:
        """获取增量下载统计信息。"""
        data_info = self._data_store.get_info()
        return {
            "uin": self.uin,
            "last_sync_time": self.state.last_sync_time,
            "cached_messages": len(self.state.cached_messages),
            "cached_board_messages": len(self.state.cached_board_messages),
            "has_friends_cache": bool(self.state.cached_friends_hash),
            "state_file_exists": os.path.exists(self._state_file),
            "formats_file_exists": os.path.exists(self._formats_file),
            "data_file": data_info,
        }
