from __future__ import annotations

import asyncio
import json
import os
from datetime import datetime
from typing import Callable, Optional

import httpx

from app.api.qzone import fetch_single_message, _apply_detail_content, _msg_needs_detail
from app.models import Message, QzoneData
from app.utils.logger import log


class DetailDownloader:
    """本地数据检测和增量详情下载器。

    功能：
    1. 扫描本地已保存的 JSON 数据，识别被截断的说说
    2. 支持断点续传，记录已处理的 topic_id
    3. 增量下载截断说说的完整内容
    4. 保存进度到本地文件，避免重复下载
    """

    def __init__(self, qzone_data: QzoneData, client: httpx.AsyncClient, cookies: dict):
        self.qzone_data = qzone_data
        self.client = client
        self.cookies = cookies
        self.progress_file = self._get_progress_file_path()
        self._processed_ids: set[str] = set()
        self._load_progress()

    def _get_progress_file_path(self) -> str:
        """获取进度文件路径。"""
        if self.qzone_data.save_path:
            return os.path.join(self.qzone_data.save_path, ".detail_download_progress.json")
        return os.path.join(os.getcwd(), ".detail_download_progress.json")

    def _load_progress(self):
        """加载已处理的 topic_id 列表。"""
        if os.path.exists(self.progress_file):
            try:
                with open(self.progress_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._processed_ids = set(data.get("processed_ids", []))
                log(f"加载进度文件: 已处理 {len(self._processed_ids)} 条", "info")
            except Exception as e:
                log(f"加载进度文件失败: {e}", "warning")
                self._processed_ids = set()

    def _save_progress(self):
        """保存已处理的 topic_id 列表。"""
        try:
            with open(self.progress_file, "w", encoding="utf-8") as f:
                json.dump({
                    "processed_ids": list(self._processed_ids),
                    "last_update": datetime.now().isoformat(),
                }, f, ensure_ascii=False, indent=2)
        except Exception as e:
            log(f"保存进度文件失败: {e}", "warning")

    def find_truncated_messages(self) -> list[Message]:
        """查找所有被截断的说说（排除已处理的）。"""
        truncated = []
        for msg in self.qzone_data.messages:
            if not msg.topic_id:
                continue
            if msg.topic_id in self._processed_ids:
                continue
            needs = _msg_needs_detail(msg)
            if any(needs):
                truncated.append(msg)
        return truncated

    def get_progress_stats(self) -> dict:
        """获取进度统计信息。"""
        truncated = self.find_truncated_messages()
        total_truncated = sum(
            1 for msg in self.qzone_data.messages
            if msg.topic_id and any(_msg_needs_detail(msg))
        )
        return {
            "total_truncated": total_truncated,
            "remaining": len(truncated),
            "processed": len(self._processed_ids),
            "completed": total_truncated - len(truncated),
        }

    async def download_details(
        self,
        max_count: int = 0,
        delay: float = 1.0,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
    ) -> dict:
        """增量下载截断说说的详情。

        Args:
            max_count: 最大下载数量，0 表示不限量
            delay: 每次请求之间的延迟（秒）
            progress_callback: 进度回调函数 (current, total, status_msg)

        Returns:
            下载结果统计
        """
        truncated = self.find_truncated_messages()
        if not truncated:
            log("没有需要补全的截断说说", "success")
            return {"downloaded": 0, "failed": 0, "skipped": 0, "total": 0}

        total = len(truncated)
        if max_count > 0 and max_count < total:
            truncated = truncated[:max_count]
            total = max_count
            log(f"限制下载数量: 本次处理 {total} 条", "info")

        log(f"开始增量详情下载: 共 {total} 条截断说说需要补全", "info")

        downloaded = 0
        failed = 0
        skipped = 0

        for idx, msg in enumerate(truncated):
            if msg.topic_id in self._processed_ids:
                skipped += 1
                continue

            need_expand, need_pics, need_videos = _msg_needs_detail(msg)
            host_uin = msg.user.uin if msg.user else ""

            status_msg = f"处理中 {idx + 1}/{total} | topicId={msg.topic_id}"
            if progress_callback:
                progress_callback(idx + 1, total, status_msg)

            try:
                detail_data = await fetch_single_message(
                    self.client,
                    self.cookies,
                    msg.topic_id,
                    host_uin=host_uin,
                    need_full_content=need_expand,
                )

                if detail_data and detail_data.get("code") == 0:
                    detail = detail_data.get("data", {})

                    # 补全截断内容
                    if need_expand:
                        if _apply_detail_content(msg, detail):
                            downloaded += 1

                    # 补全图片和视频
                    if need_pics or need_videos:
                        from app.api.qzone import _parse_pics_and_videos

                        detail_images, detail_videos = _parse_pics_and_videos(detail)
                        if need_pics and detail_images:
                            merged_images = list(dict.fromkeys(msg.images + detail_images))
                            msg.images = merged_images
                        if need_videos and detail_videos:
                            existing_urls = {v.url for v in msg.videos if v.url}
                            for dv in detail_videos:
                                if dv.url and dv.url not in existing_urls:
                                    msg.videos.append(dv)
                                    existing_urls.add(dv.url)

                    self._processed_ids.add(msg.topic_id)
                    self._save_progress()
                else:
                    failed += 1
                    log(f"获取详情失败 topicId={msg.topic_id}", "warning")

            except Exception as e:
                failed += 1
                log(f"获取详情异常 topicId={msg.topic_id}: {e}", "error")

            if idx < len(truncated) - 1:
                await asyncio.sleep(delay)

        log(
            f"增量详情下载完成: 成功 {downloaded} 条, 失败 {failed} 条, 跳过 {skipped} 条",
            "success",
        )
        return {
            "downloaded": downloaded,
            "failed": failed,
            "skipped": skipped,
            "total": total,
        }

    def reset_progress(self):
        """重置进度，允许重新下载所有截断说说。"""
        self._processed_ids.clear()
        if os.path.exists(self.progress_file):
            try:
                os.remove(self.progress_file)
            except Exception as e:
                log(f"删除进度文件失败: {e}", "warning")
        log("已重置详情下载进度", "info")
