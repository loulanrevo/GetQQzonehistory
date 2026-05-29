from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Callable, Optional

import httpx

import app.config as cfg
from app.api.qzone import (
    fetch_all_board_messages,
    fetch_all_messages,
    fetch_friends,
    fetch_single_message,
)
from app.models import Message, QzoneData, User
from app.services.data_store import DataStore
from app.utils.logger import log, log_error_with_trace, log_progress, log_section, log_step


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
    time_str: str
    has_full_content: bool
    pic_count: int
    video_count: int
    comment_count: int
    last_updated: str

    def to_dict(self) -> dict:
        return {
            "topic_id": self.topic_id,
            "content_hash": self.content_hash,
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
        return cls(
            uin=data.get("uin", ""),
            last_sync_time=data.get("last_sync_time", ""),
            message_formats=[RequestFormat.from_dict(f) for f in data.get("message_formats", [])],
            board_formats=[RequestFormat.from_dict(f) for f in data.get("board_formats", [])],
            cached_messages=[CachedMessage.from_dict(m) for m in data.get("cached_messages", [])],
            cached_board_messages=[CachedMessage.from_dict(m) for m in data.get("cached_board_messages", [])],
            cached_friends_hash=data.get("cached_friends_hash", ""),
            data_version=data.get("data_version", "1.0"),
        )


class RateLimiter:
    """API请求频率限制器，防止触发远端限流。"""

    def __init__(self, max_requests: int = 10, time_window: float = 1.0, min_interval: float = 0.1):
        """
        Args:
            max_requests: 时间窗口内最大请求数，必须大于 0
            time_window: 时间窗口长度（秒），必须大于 0
            min_interval: 相邻请求最小间隔（秒），必须大于等于 0
        """
        if not isinstance(max_requests, int) or max_requests < 1:
            raise ValueError(f"max_requests 必须为正整数，当前值: {max_requests}")
        if time_window <= 0:
            raise ValueError(f"time_window 必须大于 0，当前值: {time_window}")
        if min_interval < 0:
            raise ValueError(f"min_interval 必须大于等于 0，当前值: {min_interval}")
        self.max_requests = max_requests
        self.time_window = time_window
        self.min_interval = min_interval
        self._request_times: list[float] = []
        self._last_request_time: float = 0.0
        self._lock = asyncio.Lock()

    async def acquire(self):
        """获取请求许可，必要时等待。"""
        async with self._lock:
            now = time.monotonic()

            # 清理过期的请求记录
            cutoff = now - self.time_window
            self._request_times = [t for t in self._request_times if t > cutoff]

            # 检查是否超过频率限制
            if self._request_times and len(self._request_times) >= self.max_requests:
                sleep_time = self._request_times[0] - cutoff + 0.01
                if sleep_time > 0:
                    log(f"[限流] 请求频率过高，等待 {sleep_time:.2f} 秒", "warning")
                    await asyncio.sleep(sleep_time)
                    return await self.acquire()

            # 检查最小间隔
            elapsed = now - self._last_request_time
            if elapsed < self.min_interval:
                sleep_time = self.min_interval - elapsed
                await asyncio.sleep(sleep_time)
                now = time.monotonic()

            self._request_times.append(now)
            self._last_request_time = now

    async def __aenter__(self):
        await self.acquire()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass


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
        raise last_error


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
        self.rate_limiter = RateLimiter(max_requests=8, time_window=1.0, min_interval=0.15)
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

    def _compute_message_hash(self, msg: Message) -> str:
        """计算消息内容的哈希值。"""
        content = msg.content or ""
        # 包含关键字段以确保检测到变更
        data = f"{content}|{msg.pic_total}|{len(msg.videos)}|{len(msg.comments)}"
        return hashlib.sha256(data.encode("utf-8")).hexdigest()[:32]

    def _message_to_cache(self, msg: Message) -> CachedMessage:
        """将消息转换为缓存记录。"""
        return CachedMessage(
            topic_id=msg.topic_id or "",
            content_hash=self._compute_message_hash(msg),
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
        now = datetime.now()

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

        Returns:
            True 如果一致，False 如果不一致需要重新获取
        """
        stored = self._load_request_formats()
        if stored is None:
            log("[增量] 本地请求格式不存在，首次运行将保存", "info")
            self._save_request_formats(current_msg_formats, current_board_formats)
            return True  # 首次运行，允许继续

        stored_msg_formats, stored_board_formats = stored

        # 计算哈希并比对
        current_msg_hashes = {f.compute_hash() for f in current_msg_formats}
        stored_msg_hashes = {f.compute_hash() for f in stored_msg_formats}
        current_board_hashes = {f.compute_hash() for f in current_board_formats}
        stored_board_hashes = {f.compute_hash() for f in stored_board_formats}

        msg_match = current_msg_hashes == stored_msg_hashes
        board_match = current_board_hashes == stored_board_hashes

        if not msg_match:
            log("[增量] 说说请求格式已变更，需要更新", "warning")
            diff_current = current_msg_hashes - stored_msg_hashes
            diff_stored = stored_msg_hashes - current_msg_hashes
            if diff_current:
                log(f"[增量] 新增格式哈希: {list(diff_current)[:2]}", "debug")
            if diff_stored:
                log(f"[增量] 移除格式哈希: {list(diff_stored)[:2]}", "debug")

        if not board_match:
            log("[增量] 留言板请求格式已变更，需要更新", "warning")

        if msg_match and board_match:
            log("[增量] 请求格式校验通过，与本地存储一致", "info")
            return True

        # 格式不一致，更新本地存储
        self._save_request_formats(current_msg_formats, current_board_formats)
        return False

    def _find_changed_messages(
        self,
        fetched_messages: list[Message],
        cached_messages: list[CachedMessage],
    ) -> tuple[list[Message], list[Message], list[CachedMessage]]:
        """对比获取到的消息与本地缓存，找出新增和变更的消息。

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

            current_hash = self._compute_message_hash(msg)
            if current_hash != cached.content_hash:
                log(f"[增量] 消息 {tid} 内容已变更，标记更新", "debug")
                changed_messages.append(msg)
            elif not msg.has_full_content and cached.has_full_content:
                # 本地标记为完整但新获取的不是，可能数据丢失
                log(f"[增量] 消息 {tid} 完整内容标记异常", "warning")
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
        """增量同步说说数据。

        流程：
        1. 加载本地状态
        2. 校验请求格式
        3. 获取远端数据
        4. 对比差异
        5. 合并更新
        6. 保存状态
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

        # 3. 获取远端数据（使用限流器包装）
        async def _fetch_with_rate_limit():
            async with self.rate_limiter:
                return await fetch_all_messages(client, cookies, login_uin, progress_callback)

        try:
            fetched_messages = await self.retry_handler.execute(_fetch_with_rate_limit)
        except Exception as e:
            log(f"[增量] 获取说说数据失败: {e}", "error")
            if has_local:
                log("[增量] 使用本地缓存数据", "warning")
                return self._restore_messages_from_cache(self.state.cached_messages)
            raise

        if not has_local:
            # 首次同步，直接保存全部
            log(f"[增量] 首次同步，保存 {len(fetched_messages)} 条说说", "info")
            self.state.cached_messages = [self._message_to_cache(m) for m in fetched_messages]
            self._save_state()
            return fetched_messages

        # 4. 对比差异
        new_msgs, changed_msgs, removed = self._find_changed_messages(
            fetched_messages, self.state.cached_messages
        )

        log(
            f"[增量] 对比结果: 新增={len(new_msgs)} 变更={len(changed_msgs)} 删除={len(removed)}",
            "info",
        )

        if not new_msgs and not changed_msgs and not removed:
            log("[增量] 数据无变化，跳过更新", "info")
            return self._restore_messages_from_cache(self.state.cached_messages)

        # 5. 合并更新
        existing = self._restore_messages_from_cache(self.state.cached_messages)
        merged = self._merge_messages(existing, new_msgs, changed_msgs)

        # 对变更的消息，尝试获取完整内容
        if changed_msgs:
            log_step("增量补全", f"对 {len(changed_msgs)} 条变更消息获取详情")
            for idx, msg in enumerate(changed_msgs):
                if msg.topic_id:
                    try:
                        host_uin = ""
                        if msg.user and hasattr(msg.user, 'uin'):
                            host_uin = msg.user.uin or ""
                        async with self.rate_limiter:
                            detail_data = await fetch_single_message(
                                client, cookies, msg.topic_id,
                                host_uin=host_uin,
                                need_full_content=True,
                            )
                        if detail_data and detail_data.get("code") == 0:
                            from app.api.qzone import _apply_detail_content
                            detail = detail_data.get("data", {})
                            for m in merged:
                                if m.topic_id == msg.topic_id:
                                    _apply_detail_content(m, detail)
                                    break
                    except Exception as e:
                        log(f"[增量] 获取详情失败 {msg.topic_id}: {e}", "warning")

                if idx % 5 == 0:
                    await asyncio.sleep(0.3)

        # 6. 更新缓存状态
        self.state.cached_messages = [self._message_to_cache(m) for m in merged]
        self._save_state()

        log(f"[增量] 同步完成，当前共 {len(merged)} 条说说", "success")
        return merged

    async def sync_board_messages(
        self,
        client: httpx.AsyncClient,
        cookies: dict,
        progress_callback: Optional[Callable] = None,
    ) -> list[Message]:
        """增量同步留言板数据。"""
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
                return self._restore_messages_from_cache(self.state.cached_board_messages)
            raise

        if not has_local:
            log(f"[增量] 首次同步留言板，保存 {len(fetched_messages)} 条", "info")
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

        if not new_msgs and not changed_msgs:
            log("[增量] 留言板数据无变化", "info")
            return self._restore_board_messages_from_cache(self.state.cached_board_messages)

        existing = self._restore_board_messages_from_cache(self.state.cached_board_messages)
        merged = self._merge_messages(existing, new_msgs, changed_msgs)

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

    def _restore_messages_from_cache(self, cached: list[CachedMessage]) -> list[Message]:
        """从本地 DataStore 恢复完整的消息对象。"""
        qzone_data = self._data_store.load()
        if qzone_data and qzone_data.messages:
            return qzone_data.messages
        return []

    def _restore_board_messages_from_cache(self, cached: list[CachedMessage]) -> list[Message]:
        """从本地 DataStore 恢复留言板消息。"""
        qzone_data = self._data_store.load()
        if qzone_data and qzone_data.messages:
            # 过滤出留言类型的消息
            return [m for m in qzone_data.messages if m.msg_type == "留言"]
        return []

    def save_full_data(self, data: QzoneData):
        """保存完整的 QzoneData 到本地。"""
        self._data_store.save(data)

    def clear_cache(self):
        """清除本地缓存。"""
        try:
            if os.path.exists(self._state_file):
                os.remove(self._state_file)
            if os.path.exists(self._formats_file):
                os.remove(self._formats_file)
            data_file = os.path.join(self.save_path, DataStore.DATA_FILENAME)
            if os.path.exists(data_file):
                os.remove(data_file)
            self.state = IncrementalState(uin=self.uin)
            log("[增量] 本地缓存已清除", "info")
        except Exception as e:
            log(f"[增量] 清除缓存失败: {e}", "error")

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
