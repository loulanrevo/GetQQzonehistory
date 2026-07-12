from __future__ import annotations

import asyncio
import base64
import hashlib
import os
import threading
from pathlib import Path
from typing import Optional

import httpx

from app.utils.logger import log


class ImageCacheResult:
    """图片缓存结果，包含路径和状态信息。"""

    def __init__(self, path: str, original_url: str, download_success: bool = True):
        self.path = path
        self.original_url = original_url
        self.download_success = download_success

    @property
    def is_cached(self) -> bool:
        return self.download_success and self.path != self.original_url


class ImageCache:
    """QQ空间图片本地缓存管理器。

    QQ空间图片有防盗链机制，直接通过URL访问会返回403。
    此缓存器通过HTTP客户端下载图片到本地临时目录，
    然后返回本地文件路径供UI组件显示。

    缓存目录优先级：
    1. 用户数据目录下的 .cache/images（如果已设置）
    2. 系统默认的临时缓存目录（备用）
    """

    _instance: Optional[ImageCache] = None
    _cache_dir: str = ""
    _user_cache_dir: str = ""
    _client: Optional[httpx.AsyncClient] = None
    _memory_cache: dict[str, ImageCacheResult] = {}
    _data_uri_cache: dict[str, str] = {}
    _lock = threading.Lock()
    _semaphore: Optional[asyncio.Semaphore] = None
    _max_concurrent_downloads = 10

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._init_cache_dir()
            return cls._instance

    @classmethod
    def _init_cache_dir(cls):
        """初始化默认缓存目录（系统临时目录，作为备用）。"""
        system = os.name
        if system == "nt":
            base = os.path.join(str(Path.home()), "AppData", "Local", "QzoneHistory", "image_cache")
        else:
            base = os.path.join(str(Path.home()), ".cache", "qzone_history", "images")
        cls._cache_dir = base
        try:
            os.makedirs(cls._cache_dir, exist_ok=True)
        except OSError as e:
            log(f"创建默认图片缓存目录失败: {e}", "error")

    @classmethod
    def set_user_cache_dir(cls, user_dir: str):
        """设置用户专属缓存目录。

        将缓存目录设置到用户数据目录下的 .cache/images 隐藏文件夹中，
        便于用户管理和清理个人数据。

        Args:
            user_dir: 用户数据目录路径（如 Documents/QzoneExport/{uin}/）
        """
        if not user_dir or not os.path.exists(user_dir):
            log(f"用户目录无效，使用默认缓存目录: {cls._cache_dir}", "warning")
            return

        cls._user_cache_dir = os.path.join(user_dir, ".cache", "images")
        try:
            os.makedirs(cls._user_cache_dir, exist_ok=True)
            log(f"图片缓存目录已设置到用户数据目录: {cls._user_cache_dir}", "info")
        except OSError as e:
            log(f"创建用户缓存目录失败: {e}，使用默认目录", "error")
            cls._user_cache_dir = ""

    @classmethod
    def _get_active_cache_dir(cls) -> str:
        """获取当前生效的缓存目录。"""
        return cls._user_cache_dir if cls._user_cache_dir else cls._cache_dir

    @classmethod
    def set_client(cls, client: httpx.AsyncClient):
        """设置HTTP客户端。"""
        cls._client = client

    @classmethod
    def _get_semaphore(cls) -> asyncio.Semaphore:
        """获取下载并发控制信号量。"""
        if cls._semaphore is None:
            cls._semaphore = asyncio.Semaphore(cls._max_concurrent_downloads)
        return cls._semaphore

    @classmethod
    def _get_file_size(cls, path: str) -> int:
        """同步获取文件大小，失败返回 0。"""
        try:
            return os.path.getsize(path)
        except OSError:
            return 0

    @classmethod
    def _write_file(cls, path: str, data: bytes) -> None:
        """同步写入文件。"""
        with open(path, "wb") as f:
            f.write(data)

    @classmethod
    def _read_file(cls, path: str) -> bytes:
        """同步读取文件。"""
        with open(path, "rb") as f:
            return f.read()

    @classmethod
    def _run_io(cls, func, *args):
        """在线程池中执行同步 IO，避免阻塞事件循环。"""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return func(*args)
        return loop.run_in_executor(None, func, *args)

    @classmethod
    def _get_cache_path(cls, url: str) -> str:
        """根据URL生成缓存文件路径。"""
        url_hash = hashlib.md5(url.encode()).hexdigest()
        ext = ".jpg"
        try:
            from urllib.parse import urlparse
            path_part = urlparse(url).path.lower()
        except Exception:
            path_part = url.lower()
        for e in (".png", ".gif", ".webp", ".bmp", ".jpg", ".jpeg"):
            if path_part.endswith(e):
                ext = e if e != ".jpeg" else ".jpg"
                break
        cache_dir = cls._get_active_cache_dir()
        return os.path.join(cache_dir, f"{url_hash}{ext}")

    @classmethod
    async def get_image_path(cls, url: str) -> ImageCacheResult:
        """获取图片的本地路径。如果缓存中不存在则下载。

        Args:
            url: 图片原始URL

        Returns:
            ImageCacheResult 包含本地路径和下载状态
        """
        if not url:
            return ImageCacheResult(path=url, original_url=url, download_success=False)

        if url in cls._memory_cache:
            cached = cls._memory_cache[url]
            size = await cls._run_io(cls._get_file_size, cached.path)
            if size > 0:
                return cached
            del cls._memory_cache[url]

        cache_path = cls._get_cache_path(url)

        size = await cls._run_io(cls._get_file_size, cache_path)
        if size > 0:
            result = ImageCacheResult(path=cache_path, original_url=url, download_success=True)
            cls._memory_cache[url] = result
            return result

        if not cls._client:
            return ImageCacheResult(path=url, original_url=url, download_success=False)

        # 限制并发下载数量，避免大量图片同时请求导致事件循环卡顿
        async with cls._get_semaphore():
            # 获取锁后再次检查，可能其他任务已下载完成
            size = await cls._run_io(cls._get_file_size, cache_path)
            if size > 0:
                result = ImageCacheResult(path=cache_path, original_url=url, download_success=True)
                cls._memory_cache[url] = result
                return result

            try:
                headers = {
                    "referer": "https://user.qzone.qq.com/",
                    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
                }
                resp = await cls._client.get(url, headers=headers, timeout=15.0, follow_redirects=True)
                if resp.status_code == 200 and len(resp.content) > 0:
                    await cls._run_io(cls._write_file, cache_path, resp.content)
                    result = ImageCacheResult(path=cache_path, original_url=url, download_success=True)
                    cls._memory_cache[url] = result
                    log(f"图片缓存成功: {url[:60]}...", "debug")
                    return result
                else:
                    log(f"图片下载失败: {url[:60]}... 状态码={resp.status_code}", "warning")
                    return ImageCacheResult(path=url, original_url=url, download_success=False)
            except Exception as e:
                log(f"图片缓存失败: {url[:60]}... 错误={e}", "warning")
                return ImageCacheResult(path=url, original_url=url, download_success=False)

    @classmethod
    async def get_image_data_uri(cls, url: str) -> str:
        """获取图片的 base64 data URI。如果缓存中不存在则下载。

        该方法适用于 Web 模式或无法直接访问本地文件路径的场景，
        返回的 data URI 可直接作为 ft.Image 的 src 使用。

        Args:
            url: 图片原始URL

        Returns:
            可直接用于 ft.Image.src 的字符串（成功时为 data URI，失败时回退为原始 URL）
        """
        if not url:
            return url

        cache_key = f"data_uri:{url}"
        if cache_key in cls._data_uri_cache:
            return cls._data_uri_cache[cache_key]

        result = await cls.get_image_path(url)
        if not result.download_success or result.path == result.original_url:
            return url

        try:
            ext = os.path.splitext(result.path)[1].lower()
            mime_map = {
                ".png": "image/png",
                ".gif": "image/gif",
                ".webp": "image/webp",
                ".bmp": "image/bmp",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
            }
            mime = mime_map.get(ext, "image/jpeg")

            data = await cls._run_io(cls._read_file, result.path)
            if not data:
                return url

            data_uri = f"data:{mime};base64,{base64.b64encode(data).decode('utf-8')}"
            cls._data_uri_cache[cache_key] = data_uri
            return data_uri
        except Exception as e:
            log(f"生成图片 data URI 失败: {url[:60]}... 错误={e}", "warning")
            return url

    @classmethod
    def clear_cache(cls):
        """清空图片缓存。"""
        cls._memory_cache.clear()
        cls._data_uri_cache.clear()
        cache_dir = cls._get_active_cache_dir()
        if cache_dir and os.path.exists(cache_dir):
            try:
                for f in os.listdir(cache_dir):
                    fp = os.path.join(cache_dir, f)
                    if os.path.isfile(fp):
                        os.remove(fp)
                log("图片缓存已清空", "info")
            except Exception as e:
                log(f"清空图片缓存失败: {e}", "error")

    @classmethod
    def get_cache_count(cls) -> int:
        """获取缓存文件数量。"""
        cache_dir = cls._get_active_cache_dir()
        if not cache_dir or not os.path.exists(cache_dir):
            return 0
        return len([f for f in os.listdir(cache_dir) if os.path.isfile(os.path.join(cache_dir, f))])
