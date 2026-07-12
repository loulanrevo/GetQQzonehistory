from __future__ import annotations

import asyncio
import html
import json
import re
import time
from datetime import datetime
from typing import Callable, Optional

import httpx

import app.config as cfg
from app.api.crypto import bkn
from app.models import Comment, Message, User, Video
from app.utils.logger import log, log_section, log_step, log_error_with_trace, log_progress, log_api_request, log_api_response


class RateLimiter:
    """API请求频率限制器，防止触发远端限流。"""

    def __init__(self, max_requests: int = 8, time_window: float = 1.0, min_interval: float = 0.15):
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
        while True:
            async with self._lock:
                now = time.monotonic()

                cutoff = now - self.time_window
                self._request_times = [t for t in self._request_times if t > cutoff]

                if self._request_times and len(self._request_times) >= self.max_requests:
                    sleep_time = self._request_times[0] - cutoff + 0.01
                    if sleep_time > 0:
                        log(f"[限流] 请求频率过高，等待{sleep_time:.2f} 秒", "warning")
                    else:
                        sleep_time = 0
                else:
                    sleep_time = 0

                if sleep_time == 0:
                    elapsed = now - self._last_request_time
                    if elapsed < self.min_interval:
                        await asyncio.sleep(self.min_interval - elapsed)
                        now = time.monotonic()

                    self._request_times.append(now)
                    self._last_request_time = now
                    return

            await asyncio.sleep(sleep_time)

    async def __aenter__(self):
        await self.acquire()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass


def _parse_timestamp(ts) -> Optional[datetime]:
    if ts is None:
        return None
    if isinstance(ts, str):
        ts = ts.strip()
        if not ts:
            return None
        try:
            val = int(ts)
            if val <= 0:
                return None
            return datetime.fromtimestamp(val)
        except (ValueError, OSError, TypeError):
            return None
    if isinstance(ts, (int, float)):
        if ts <= 0:
            return None
        try:
            return datetime.fromtimestamp(int(ts))
        except (ValueError, OSError, TypeError):
            return None
    return None


def _extract_uin(cookies: dict, fallback_uin: str = "") -> str:
    uin = re.sub(r"^o0*", "", cookies.get("uin", ""))
    return uin or fallback_uin


def _validate_cookies(cookies: dict) -> tuple[bool, str]:
    """验证 cookies 是否包含 API 调用所需的关键字段。

    Returns:
        (is_valid, error_message)
    """
    if not cookies or not isinstance(cookies, dict):
        return False, "cookies 为空或类型错误"
    missing = []
    for key in ("p_skey", "uin"):
        if not cookies.get(key):
            missing.append(key)
    if missing:
        return False, f"cookies 缺少关键字段: {', '.join(missing)}"
    return True, ""


def _build_api_headers(cookies: dict, uin: str = "") -> dict:
    p_uin = cookies.get("p_uin", "")
    skey = cookies.get("skey", "")
    pt4_token = cookies.get("pt4_token", "")
    p_skey = cookies.get("p_skey", "")
    cookie_str = f"uin={p_uin};skey={skey};p_uin={p_uin};pt4_token={pt4_token};p_skey={p_skey}"
    clean_uin = uin or _extract_uin(cookies)
    headers = dict(cfg.DEFAULT_HEADERS)
    headers["cookie"] = cookie_str
    headers["referer"] = f"https://user.qzone.qq.com/{clean_uin}/main"
    return headers


def _parse_jsonp(text: str) -> dict:
    text = text.strip()
    if not text:
        return {}
    raw_txt = re.sub(r"^[a-zA-Z_]\w*\((.*)\);?$", r"\1", text, flags=re.S)
    try:
        result = json.loads(raw_txt)
        if not isinstance(result, dict):
            log(f"[API] JSONP解析结果非dict: type={type(result).__name__}", "warning")
            return {}
        return result
    except json.JSONDecodeError:
        log(f"[API] JSONP解析失败: raw={text[:200]}", "warning")
        return {}


async def fetch_single_message(
    client: httpx.AsyncClient, cookies: dict, topic_id: str, host_uin: str = "",
    comment_pos: int = 0, comment_num: int = 0, need_full_content: bool = True
) -> Optional[dict]:
    uin = _extract_uin(cookies, host_uin)
    g_tk = bkn(cookies.get("p_skey", ""))
    params = {
        "uin": f"{uin}",
        "tid": f"{topic_id}",
        "num": f"{comment_num}",
        "pos": f"{comment_pos}",
        "g_tk": f"{g_tk}",
        "not_trunc_con": "1",
        "callback": "_preloadCallback",
        "code_version": "1",
        "format": "jsonp",
        "need_private_comment": "1",
    }
    log_api_request("fetch_single_message", {"topic_id": topic_id, "uin": uin, "need_full_content": need_full_content})
    last_error = None
    for attempt in range(cfg.MAX_RETRIES):
        try:
            resp = await client.get(
                cfg.MSGDETAIL_H5_URL,
                params=params,
                cookies=cookies,
                headers=_build_api_headers(cookies, uin),
                timeout=15.0,
            )
            data = _parse_jsonp(resp.text)

            if data.get("code") == 0:
                detail = data.get("data", {})
                content = _extract_message_content(detail)
                has_more_con = _has_more_content(detail)
                log_api_response("fetch_single_message", resp.status_code, f"tid={topic_id} content_len={len(content)} has_more_con={has_more_con}")
                return data

            msg = data.get("message", "未知错误")
            last_error = msg
            if "使用人数过多" in msg or "频繁" in msg or "限制" in msg:
                delay = cfg.RETRY_DELAY_BASE * (2 ** attempt)
                log(f"[API限流] 获取详情被限流 tid={topic_id}，将在{delay} 秒后重试 ({attempt + 1}/{cfg.MAX_RETRIES})", "warning")
                await asyncio.sleep(delay)
                continue
            log(f"[API错误] 获取详情失败 tid={topic_id} | code={data.get('code')} msg={msg}", "warning")
            return None
        except Exception as e:
            last_error = str(e)
            log(f"[API异常] 获取详情 tid={topic_id} (尝试 {attempt + 1}/{cfg.MAX_RETRIES}): {e}", "warning")
            if attempt < cfg.MAX_RETRIES - 1:
                await asyncio.sleep(cfg.RETRY_DELAY_BASE * (2 ** attempt))
    log_error_with_trace(f"获取详情最终失败 tid={topic_id}: {last_error}")
    return None


async def fetch_all_pics(
    client: httpx.AsyncClient, cookies: dict, topic_id: str, host_uin: str = ""
) -> list[str]:
    uin = _extract_uin(cookies, host_uin)
    g_tk = bkn(cookies.get("p_skey", ""))
    params = {
        "uin": f"{uin}",
        "tid": f"{topic_id}",
        "format": "jsonp",
        "g_tk": f"{g_tk}",
        "callback": "_preloadCallback",
    }
    try:
        resp = await client.get(
            cfg.PICS_URL,
            params=params,
            cookies=cookies,
            headers=_build_api_headers(cookies, uin),
            timeout=15.0,
        )
        data = _parse_jsonp(resp.text)
        if data.get("code") == 0:
            image_urls = data.get("imageUrls", [])
            result = []
            for url in image_urls:
                if isinstance(url, str) and url:
                    if url.startswith("//"):
                        url = "https:" + url
                    elif not url.startswith("http://") and not url.startswith("https://"):
                        continue
                    result.append(url)
            return result
        return []
    except Exception as e:
        log(f"获取全部图片失败 topicId={topic_id}: {e}", "error")
        return []


def _parse_at_mention(content: str) -> tuple:
    if not content:
        return content, None
    at_pattern = re.compile(r'@\{uin:\d+,nick:([^,]*),who:\d+,auto:\d+\}\s*')
    match = at_pattern.search(content)
    if match:
        reply_nick = match.group(1)
        cleaned = at_pattern.sub('', content).strip()
        return cleaned, reply_nick
    return content, None


def _parse_comment_images(c: dict) -> list[str]:
    """从评论数据中提取图片URL列表。"""
    images: list[str] = []

    # 1. 直接 pic 字段
    pic_list = c.get("pic", [])
    if isinstance(pic_list, list):
        for pic in pic_list:
            if isinstance(pic, dict):
                url = _extract_pic_url(pic)
                if url:
                    images.append(url)
            elif isinstance(pic, str) and pic:
                url = _normalize_url(pic)
                if _is_valid_url(url):
                    images.append(url)

    # 2. rich_info 字段中的图片
    rich_info = c.get("rich_info", [])
    if isinstance(rich_info, list):
        for info in rich_info:
            if isinstance(info, dict):
                # rich_info 中type=2 通常是图片
                info_type = info.get("type", 0)
                if info_type == 2:
                    url = info.get("url", "")
                    if url:
                        url = _normalize_url(url)
                        if _is_valid_url(url):
                            images.append(url)

    # 3. content 字段中可能包含图片URL（HTML格式）
    content = c.get("content", "")
    if isinstance(content, str) and "[img]" in content:
        img_pattern = re.compile(r'\[img\](.*?)\[/img\]', re.IGNORECASE)
        for match in img_pattern.findall(content):
            url = _normalize_url(match)
            if _is_valid_url(url):
                images.append(url)

    return list(dict.fromkeys(images))


def _parse_single_comment(c: dict) -> Optional[Comment]:
    try:
        c_uin = str(c.get("uin", c.get("reply_uin", "")))
        c_name = c.get("nick", c.get("name", ""))
        c_content = c.get("content", "")
        c_time = c.get("create_time", 0)
        c_type = c.get("type", 0)
        c_reply_name = c.get("reply_nick", "")
        if not c_reply_name:
            c_reply_name = c.get("reply_name", "")

        if c_content:
            c_content, at_nick = _parse_at_mention(c_content)
            if at_nick and not c_reply_name:
                c_reply_name = at_nick

        c_reply_uin = str(c.get("reply_uin", "")) if c.get("reply_uin") is not None else ""

        c_user = User(uin=c_uin, username=c_name) if c_uin else None

        sub_list_3 = c.get("list_3", [])
        sub_list = c.get("list", [])
        active_sub = sub_list_3 if isinstance(sub_list_3, list) and sub_list_3 else sub_list
        try:
            parsed_time = _parse_timestamp(c_time) if c_time else None
        except Exception:
            parsed_time = None

        comment_images = _parse_comment_images(c)

        comment = Comment(
            user=c_user,
            time=parsed_time,
            content=c_content or "",
            comment_type=c_type,
            reply_to=c_reply_name if c_reply_name else None,
            reply_to_uin=c_reply_uin,
            images=comment_images,
        )

        if isinstance(active_sub, list):
            for sub in active_sub:
                if not isinstance(sub, dict):
                    continue
                parsed_sub = _parse_single_comment(sub)
                if parsed_sub:
                    comment.children.append(parsed_sub)

        return comment
    except Exception as e:
        log(f"解析单条评论失败: {e}", "error")
        return None


def _normalize_url(url: str) -> str:
    if not url:
        return ""
    if url.startswith("//"):
        url = "https:" + url
    return url


def _is_valid_url(val: str) -> bool:
    return bool(val) and (val.startswith("http://") or val.startswith("https://") or val.startswith("//"))


def _normalize_message_text(text: str) -> str:
    if not isinstance(text, str):
        return ""
    text = html.unescape(text)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</p\s*>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def _extract_conlist_text(conlist) -> str:
    if not isinstance(conlist, list):
        return ""

    parts: list[str] = []
    for seg in conlist:
        if isinstance(seg, str):
            if seg:
                parts.append(seg)
            continue
        if not isinstance(seg, dict):
            continue
        for key in ("con", "content", "text", "txt", "title", "summary"):
            value = seg.get(key)
            if isinstance(value, str) and value:
                parts.append(value)
                break
    return _normalize_message_text("".join(parts))


def _extract_message_content(item: dict) -> str:
    """从列表详情响应中尽量提取完整正文。"""
    if not isinstance(item, dict):
        return ""

    candidates: list[str] = []
    conlist_text = _extract_conlist_text(item.get("conlist", []))
    if conlist_text:
        candidates.append(conlist_text)

    for key in (
        "content",
        "htmlContent",
        "html_content",
        "text",
        "summary",
        "title",
        "msg",
    ):
        value = item.get(key)
        if isinstance(value, str):
            text = _normalize_message_text(value)
            if text:
                candidates.append(text)

    # QQ空间详情API有时把完整内容放在data.content 下的嵌套结构中
    # 例如: {"content": "截断内容...", "full_content": "完整内容"}
    for extra_key in ("full_content", "fullContent", "origin_content", "originContent", "raw_content", "rawContent"):
        extra_value = item.get(extra_key)
        if isinstance(extra_value, str) and extra_value.strip():
            candidates.append(_normalize_message_text(extra_value))

    # 有时完整内容在嵌套的 dict 中
    content_dict = item.get("content_dict") or item.get("contentDict")
    if isinstance(content_dict, dict):
        for key in ("full_content", "fullContent", "content", "text", "con"):
            val = content_dict.get(key)
            if isinstance(val, str) and val.strip():
                candidates.append(_normalize_message_text(val))

    # 去重后返回最长的
    unique_candidates = []
    seen = set()
    for c in candidates:
        if c not in seen:
            seen.add(c)
            unique_candidates.append(c)

    return max(unique_candidates, key=len, default="")


def _has_more_content(item: dict) -> bool:
    val = item.get("has_more_con", item.get("hasMoreCon", item.get("is_trunc", 0)))
    if isinstance(val, str):
        return val.strip() not in ("", "0", "false", "False", "none", "None")
    if isinstance(val, int):
        return val != 0
    return bool(val)


def _apply_detail_content(msg: Message, detail: dict, raw_response: dict | None = None) -> bool:
    """将详情接口返回的内容应用到消息对象。

    采用保守更新策略：只有新内容明显更长、或旧内容明显截断而新内容不截断时
    才更新，避免已有完整内容因格式差异（空白、HTML 转义等）被反复覆盖。

    完整性判定优化：
    - 当详情内容长度 <= 列表内容长度时，说明列表接口已经返回了完整内容，
      即使 API 标记 has_more_con=1 也是误报，应标记为已完整。
    - 只有当详情内容明显更长（差值 >= 5 字符）时才认为详情提供了更多内容。
    """
    full_content = _extract_message_content(detail)
    if not full_content and raw_response:
        full_content = _extract_message_content(raw_response)
    if not full_content:
        return False

    original_content = msg.content or ""
    original_len = len(original_content)
    new_len = len(full_content)

    api_says_full = not _has_more_content(detail) and not _has_more_content(raw_response or {})
    new_looks_truncated = _looks_truncated(full_content)
    old_looks_truncated = _looks_truncated(original_content)

    # 关键优化：如果详情内容不比列表内容长（差值 < 5 字符），
    # 说明列表接口已经返回了完整内容，has_more_con 是 API 误报。
    # 此时直接标记为完整，避免后续重复请求详情。
    detail_not_longer = new_len <= original_len + 5

    should_update = False
    if not original_content:
        # 本地没有内容，直接采用新内容
        should_update = True
    elif new_len > original_len + 5:
        # 新内容明显更长（差值 > 5），认为更完整
        should_update = True
    elif old_looks_truncated and not new_looks_truncated:
        # 旧内容看起来被截断，新内容没有截断标记，更新
        should_update = True
    elif new_len == original_len and full_content != original_content:
        # 长度相同但文本不同：优先选择不含截断标记的
        if old_looks_truncated and not new_looks_truncated:
            should_update = True

    if should_update:
        log(f"[详情] 内容更新: {original_len}字 -> {new_len}字", "debug")
        msg.content = full_content
        # 完整性判定：如果详情内容不比列表长，说明列表已是完整内容
        # 即使 API 说 has_more_con=1，也认为是误报
        if detail_not_longer:
            msg.has_full_content = not new_looks_truncated
        else:
            msg.has_full_content = api_says_full and not new_looks_truncated
        return True

    # 没有更新内容，但修正完整内容标记
    # 如果详情内容不比列表长，说明列表已是完整内容
    if detail_not_longer:
        msg.has_full_content = not old_looks_truncated
    else:
        msg.has_full_content = api_says_full and not old_looks_truncated
    return False


def _extract_video_url(v: dict) -> str:
    url = ""
    for key in ("url1", "url3", "url", "playurl", "video_url", "url2"):
        val = v.get(key, "")
        if val:
            val = _normalize_url(val)
            if _is_valid_url(val):
                url = val
                break
    if not url:
        for key in v.keys():
            val = v.get(key, "")
            if isinstance(val, str) and val and ("url" in key.lower() or "video" in key.lower() or "play" in key.lower()):
                if _is_valid_url(val):
                    url = _normalize_url(val)
                    break
    return url


def _extract_video_cover(v: dict) -> str:
    cover = ""
    for key in ("url1", "cover", "pic", "url2"):
        val = v.get(key, "")
        if val:
            cover = _normalize_url(val)
            break
    if not cover:
        vi = v.get("video_info", {})
        if isinstance(vi, dict):
            for key in ("url1", "cover", "pic"):
                val = vi.get(key, "")
                if val:
                    cover = _normalize_url(val)
                    break
    return cover


def _extract_pic_url(pic: dict) -> str:
    url = ""
    for key in ("origin_url", "url", "large_url", "pre_url", "url1", "url2", "url3", "thumb", "thumbnail"):
        url = pic.get(key, "")
        if url and _is_valid_url(url):
            break
    else:
        url = ""
    if not url:
        for key in pic.keys():
            val = pic.get(key, "")
            if isinstance(val, str) and _is_valid_url(val) and ("img" in key.lower() or "pic" in key.lower() or "url" in key.lower() or "thumb" in key.lower()):
                url = val
                break
    return _normalize_url(url)


def _parse_pics_and_videos(item: dict) -> tuple[list[str], list[Video]]:
    """从item 的pic 和video 字段解析图片URL列表和视频列表。"""
    images: list[str] = []
    videos: list[Video] = []

    pic_infos = item.get("pic", [])
    if isinstance(pic_infos, list):
        for pic in pic_infos:
            if isinstance(pic, dict):
                video_info = pic.get("video_info", {})
                if isinstance(video_info, dict) and video_info:
                    vid_url = _normalize_url(video_info.get("url3", video_info.get("url", "")))
                    vid_cover = _extract_pic_url(pic)
                    if vid_url:
                        videos.append(Video(
                            url=vid_url,
                            title=video_info.get("title", ""),
                            duration=int(video_info.get("duration", 0)),
                            cover=vid_cover,
                        ))
                        continue
                url = _extract_pic_url(pic)
                if url:
                    images.append(url)
            elif isinstance(pic, str) and pic:
                url = _normalize_url(pic)
                if _is_valid_url(url):
                    images.append(url)

    images = list(dict.fromkeys(images))

    video_infos = item.get("video", [])
    if isinstance(video_infos, list):
        for v in video_infos:
            if isinstance(v, dict):
                vid_url = _extract_video_url(v)
                vid_cover = _extract_video_cover(v)
                video = Video(
                    url=vid_url,
                    title=v.get("title", ""),
                    duration=int(v.get("duration", 0)),
                    cover=vid_cover,
                    size=int(v.get("size", 0)),
                    format=v.get("format", ""),
                    vid=str(v.get("vid", "")),
                    vtype=int(v.get("vtype", 0)),
                    width=int(v.get("width", 0)),
                    height=int(v.get("height", 0)),
                    source=v.get("source", ""),
                )
                if video.url:
                    videos.append(video)
            elif isinstance(v, str) and v:
                url = _normalize_url(v)
                if _is_valid_url(url):
                    videos.append(Video(url=url))

    return images, videos


def _parse_comments_from_list(cmnt_list: list) -> list:
    """从commentlist 字段解析评论列表。"""
    comments = []
    if isinstance(cmnt_list, list):
        for c in cmnt_list:
            if not isinstance(c, dict):
                continue
            parsed = _parse_single_comment(c)
            if parsed:
                comments.append(parsed)
    return comments


def _parse_msglist_item(item: dict) -> Optional[Message]:
    try:
        userinfo = item.get("userinfo", {})
        uin = str(userinfo.get("uin", ""))
        username = userinfo.get("nick", "")

        content = _extract_message_content(item)
        if not content or not content.strip():
            return None

        # 结合API标记和启发式检测判断内容是否完整
        api_says_full = not _has_more_content(item)
        heuristic_truncated = _looks_truncated(content)
        has_full_content = api_says_full and not heuristic_truncated
        topic_id = str(item.get("tid", item.get("topicId", "")))

        created_time = item.get("created_time", 0)
        msg_time = _parse_timestamp(created_time) if created_time else None

        pic_total = item.get("pictotal", 0)
        images, videos = _parse_pics_and_videos(item)

        # 检测视频痕迹：原始数据中有video字段或pic中有video_info，但视频URL为空
        has_video_hint = False
        if not videos:
            video_infos = item.get("video", [])
            if isinstance(video_infos, list) and video_infos:
                has_video_hint = True
            else:
                pic_infos = item.get("pic", [])
                if isinstance(pic_infos, list):
                    for pic in pic_infos:
                        if isinstance(pic, dict) and pic.get("video_info"):
                            has_video_hint = True
                            break

        music_list = []
        music_infos = item.get("music", [])
        if isinstance(music_infos, list):
            for m in music_infos:
                if isinstance(m, dict):
                    music_data = {
                        "title": m.get("title", ""),
                        "author": m.get("author", m.get("singer", "")),
                        "url": m.get("url", m.get("playurl", "")),
                        "cover": m.get("cover", m.get("pic", "")),
                    }
                    if music_data.get("title") or music_data.get("url"):
                        music_list.append(music_data)

        location = item.get("source_name", item.get("location", ""))

        comments = _parse_comments_from_list(item.get("commentlist", []))

        forward_content = None
        rt_uin = item.get("rt_uin", "")
        rt_title = item.get("rt_title", "")
        rt_content = item.get("rt_content", "")
        if rt_uin:
            forward_content = rt_title or rt_content or None

        msg_type = "说说"
        if forward_content or (rt_uin and (rt_title or rt_content)):
            msg_type = "转发"

        user = User(uin=uin, username=username) if uin else None

        return Message(
            user=user,
            msg_type=msg_type,
            time=msg_time,
            content=content,
            images=images,
            comments=comments,
            forward_content=forward_content,
            topic_id=topic_id,
            videos=videos,
            music=music_list,
            location=location,
            has_full_content=has_full_content,
            pic_total=pic_total,
            has_video_hint=has_video_hint,
        )
    except Exception as e:
        log(f"解析消息失败: {e}", "error")
        return None


def _parse_board_item(item: dict) -> Optional[Message]:
    try:
        uin = str(item.get("uin", item.get("reply_uin", "")))
        username = item.get("nick", item.get("name", ""))
        content = item.get("content", "")
        if not content:
            return None

        created_time = item.get("pubtime", item.get("create_time", 0))
        try:
            created_time = int(created_time)
        except (ValueError, TypeError):
            created_time = 0
        msg_time = _parse_timestamp(created_time) if created_time else None

        comments = []
        reply_list = item.get("reply_list", [])
        if isinstance(reply_list, list):
            for r in reply_list:
                if not isinstance(r, dict):
                    continue
                r_uin = str(r.get("uin", r.get("reply_uin", "")))
                r_name = r.get("nick", r.get("name", ""))
                r_content = r.get("content", "")
                r_time = r.get("create_time", r.get("pubtime", 0))
                r_user = User(uin=r_uin, username=r_name) if r_uin else None
                comments.append(
                    Comment(
                        user=r_user,
                        time=_parse_timestamp(r_time) if r_time else None,
                        content=r_content,
                    )
                )

        user = User(uin=uin, username=username) if uin else None
        return Message(
            user=user,
            msg_type="留言",
            time=msg_time,
            content=content,
            comments=comments,
        )
    except Exception as e:
        log(f"解析留言板消息失败: {e} | item_keys={list(item.keys()) if isinstance(item, dict) else type(item).__name__}", "error")
        return None


def _parse_friend(f: dict) -> Optional[User]:
    try:
        uin = str(f.get("uin", ""))
        username = f.get("nick", f.get("name", ""))
        if not uin:
            return None
        return User(uin=uin, username=username)
    except Exception as e:
        log(f"解析好友数据失败: {e} | f_keys={list(f.keys()) if isinstance(f, dict) else type(f).__name__}", "error")
        return None


async def fetch_messages(
    client: httpx.AsyncClient, cookies: dict, pos: int = 0, num: int = cfg.PAGE_SIZE
) -> Optional[dict]:
    uin = _extract_uin(cookies)
    g_tk = bkn(cookies.get("p_skey", ""))
    params = {
        "uin": f"{uin}",
        "ftype": "0",
        "sort": "0",
        "pos": f"{pos}",
        "num": f"{num}",
        "replynum": "100",
        "g_tk": f"{g_tk}",
        "callback": "_preloadCallback",
        "code_version": "1",
        "format": "jsonp",
        "need_private_comment": "1",
        "not_trunc_con": "1",
    }
    log_api_request("fetch_messages", {"pos": pos, "num": num, "uin": uin})
    last_error = None
    for attempt in range(cfg.MAX_RETRIES):
        try:
            resp = await client.get(
                cfg.MSGLIST_URL,
                params=params,
                cookies=cookies,
                headers=_build_api_headers(cookies, uin),
                timeout=15.0,
            )
            data = _parse_jsonp(resp.text)
            if not data:
                last_error = "JSONP解析返回空结果"
                log(f"[API警告] 说说列表JSONP解析失败 pos={pos} (尝试 {attempt + 1}/{cfg.MAX_RETRIES})", "warning")
                if attempt < cfg.MAX_RETRIES - 1:
                    await asyncio.sleep(cfg.RETRY_DELAY_BASE * (2 ** attempt))
                continue
            code = data.get("code", -1)
            msg_count = len(data.get("msglist", [])) if isinstance(data, dict) else 0
            log_api_response("fetch_messages", resp.status_code, f"code={code} msgs={msg_count}")
            return data
        except httpx.TimeoutException:
            last_error = "timeout"
            log(f"[API超时] 请求消息列表 pos={pos} (尝试 {attempt + 1}/{cfg.MAX_RETRIES})", "warning")
            if attempt < cfg.MAX_RETRIES - 1:
                await asyncio.sleep(cfg.RETRY_DELAY_BASE * (2 ** attempt))
        except httpx.HTTPStatusError as e:
            log(f"[API错误] 请求消息列表HTTP错误 pos={pos}: {e.response.status_code}", "error")
            return None
        except Exception as e:
            last_error = str(e)
            log(f"[API异常] 请求消息列表 pos={pos} (尝试 {attempt + 1}/{cfg.MAX_RETRIES}): {e}", "warning")
            if attempt < cfg.MAX_RETRIES - 1:
                await asyncio.sleep(cfg.RETRY_DELAY_BASE * (2 ** attempt))
    log_error_with_trace(f"请求消息列表最终失败 pos={pos}: {last_error}")
    return None


async def fetch_board_messages(
    client: httpx.AsyncClient, cookies: dict, pos: int = 0, num: int = cfg.PAGE_SIZE
) -> Optional[dict]:
    uin = _extract_uin(cookies)
    g_tk = bkn(cookies.get("p_skey", ""))
    params = {
        "hostUin": f"{uin}",
        "uin": f"{uin}",
        "format": "jsonp",
        "inCharset": "utf-8",
        "outCharset": "utf-8",
        "g_tk": f"{g_tk}",
        "pos": f"{pos}",
        "num": f"{num}",
        "callback": "_preloadCallback",
    }
    log_api_request("fetch_board_messages", {"pos": pos, "num": num, "uin": uin})
    last_error = None
    for attempt in range(min(cfg.MAX_RETRIES, 3)):
        try:
            resp = await client.get(
                cfg.BOARD_URL,
                params=params,
                cookies=cookies,
                headers=_build_api_headers(cookies, uin),
                timeout=15.0,
            )
            text = resp.text.strip()
            if not text:
                last_error = "响应为空"
                log(f"[API警告] 留言板响应为空 pos={pos} (尝试 {attempt + 1}/3)", "warning")
                if attempt < 2:
                    await asyncio.sleep(cfg.RETRY_DELAY_BASE * (2 ** attempt))
                continue
            data = _parse_jsonp(text)
            if not data:
                last_error = "JSONP解析返回空结果"
                log(f"[API警告] 留言板JSONP解析失败 pos={pos} (尝试 {attempt + 1}/3)", "warning")
                if attempt < 2:
                    await asyncio.sleep(cfg.RETRY_DELAY_BASE * (2 ** attempt))
                continue
            code = data.get("code", -1)
            msg_count = len(data.get("data", {}).get("comment_list", [])) if isinstance(data, dict) else 0
            log_api_response("fetch_board_messages", resp.status_code, f"code={code} msgs={msg_count}")
            return data
        except httpx.TimeoutException:
            last_error = "timeout"
            log(f"[API超时] 请求留言板消息 pos={pos} (尝试 {attempt + 1}/3)", "warning")
            if attempt < 2:
                await asyncio.sleep(cfg.RETRY_DELAY_BASE * (2 ** attempt))
        except json.JSONDecodeError:
            log(f"[API错误] 留言板JSON解析失败 pos={pos}", "error")
            return None
        except Exception as e:
            last_error = str(e)
            log(f"[API异常] 请求留言板消息 pos={pos} (尝试 {attempt + 1}/3): {e}", "warning")
            if attempt < 2:
                await asyncio.sleep(cfg.RETRY_DELAY_BASE * (2 ** attempt))
    if last_error:
        log_error_with_trace(f"请求留言板消息最终失败 pos={pos}: {last_error}")
    return None


async def fetch_friends(
    client: httpx.AsyncClient, cookies: dict
) -> list[User]:
    is_valid, err_msg = _validate_cookies(cookies)
    if not is_valid:
        log_error_with_trace(f"获取好友列表失败: {err_msg}")
        return []

    uin = _extract_uin(cookies)
    g_tk = bkn(cookies.get("p_skey", ""))
    params = {
        "uin": f"{uin}",
        "g_tk": f"{g_tk}",
        "format": "jsonp",
        "callback": "_preloadCallback",
    }
    log_api_request("fetch_friends", {"uin": uin})
    last_error = None
    for attempt in range(cfg.MAX_RETRIES):
        try:
            resp = await client.get(
                cfg.FRIENDS_URL,
                params=params,
                cookies=cookies,
                headers=_build_api_headers(cookies, uin),
                timeout=15.0,
            )
            text = resp.text.strip()
            if not text:
                last_error = "响应为空"
                log(f"[API警告] 好友列表响应为空 (尝试 {attempt + 1}/{cfg.MAX_RETRIES})", "warning")
                await asyncio.sleep(cfg.RETRY_DELAY_BASE * (2 ** attempt))
                continue
            try:
                data = _parse_jsonp(text)
            except json.JSONDecodeError:
                decoder = json.JSONDecoder()
                data = {}
                text_stripped = text.lstrip()
                pos = 0
                while pos < len(text_stripped):
                    try:
                        obj, end = decoder.raw_decode(text_stripped, pos)
                        if isinstance(obj, dict):
                            data = obj
                            break
                        pos = end
                    except json.JSONDecodeError:
                        pos += 1
                if not data:
                    last_error = "好友列表JSON解析失败"
                    log(f"[API错误] 好友列表JSON解析失败 (尝试 {attempt + 1}/{cfg.MAX_RETRIES})", "error")
                    await asyncio.sleep(cfg.RETRY_DELAY_BASE * (2 ** attempt))
                    continue
            items = data.get("data", {}).get("items", [])
            friends = []
            for item in items:
                if isinstance(item, dict):
                    f = _parse_friend(item)
                    if f:
                        friends.append(f)
                    for g in item.get("groups", []):
                        for friend in g.get("items", []):
                            fu = _parse_friend(friend)
                            if fu:
                                friends.append(fu)
            seen = set()
            unique = []
            for f in friends:
                if f.uin not in seen:
                    seen.add(f.uin)
                    unique.append(f)
            log_api_response("fetch_friends", resp.status_code, f"原始={len(friends)} 去重后={len(unique)}")
            return unique
        except Exception as e:
            last_error = str(e)
            log(f"[API异常] 获取好友列表 (尝试 {attempt + 1}/{cfg.MAX_RETRIES}): {e}", "warning")
            if attempt < cfg.MAX_RETRIES - 1:
                await asyncio.sleep(cfg.RETRY_DELAY_BASE * (2 ** attempt))
    log_error_with_trace(f"获取好友列表最终失败: {last_error}")
    return []


def _has_more_pages(more, total: int = 0, fetched: int = 0) -> bool:
    if total > 0 and fetched < total:
        return True
    if isinstance(more, bool):
        return more
    if isinstance(more, int) and more != 0:
        return True
    if isinstance(more, str) and more.strip() not in ("", "0", "false", "False", "none", "None"):
        return True
    return False


# QQ空间说说内容截断阈值经验值
# 小于此长度的内容即使标记为截断，也很可能是完整内容（API标记误差）
# 设置合理的阈值以减少不必要的详情API调用，降低限流风险
CONTENT_TRUNCATE_THRESHOLD = 150

# 常见的截断后缀标记，用于启发式判断内容是否被截断
_TRUNCATION_MARKERS = ("查看全文", "展开全文", "全文")

_TRUNCATION_CONTENT_MARKERS = (
    "查看全文",
    "展开全文",
)


def _looks_truncated(content: str | None) -> bool:
    """启发式判断内容是否看起来被截断了。"""
    if not content:
        return False
    content = content.strip()

    # 检查后缀标记
    for marker in _TRUNCATION_MARKERS:
        if content.endswith(marker):
            return True

    # 检查内容中是否包含截断提示标记（可能在内容中间）
    for marker in _TRUNCATION_CONTENT_MARKERS:
        if marker in content:
            return True

    # 如果内容以非完整句子结尾（如没有标点符号），也可能被截断
    # 但这种情况误判率较高，暂时只检查后缀标记
    return False


def _msg_needs_detail(msg: Message) -> tuple[bool, bool, bool]:
    """判断消息是否需要获取详情API。

    仅在以下条件为真时才调用详情API：
    - need_expand: 内容被截断(has_more_con=1) 或看起来被截断，且当前内容长度>=截断阈值，需要获取完整文本
    - need_pics: 图片数量不完整(pic_total > len(images))
    - need_videos: 原始数据中有视频痕迹但视频URL缺失 (has_video_hint=True)

    优化点：
    - 短文本（<80字）即使标记截断也不请求详情，减少大量冗余API调用
    - 评论不再作为获取详情的理由，因为列表API已返回评论数据
    - 没有视频痕迹的说说不应触发need_videos，因为它们本来就没有视频
    - 增加启发式截断检测：检查后缀是否为"..."或"查看全文"等
    """
    content_len = len(msg.content or "")
    # 只有内容确实较长且被截断时才请求展开，短文本的截断标记通常是API误差
    api_says_truncated = not msg.has_full_content
    looks_truncated = _looks_truncated(msg.content)
    need_expand = (api_says_truncated or looks_truncated) and content_len >= CONTENT_TRUNCATE_THRESHOLD
    need_pics = msg.pic_total > len(msg.images)
    # 只有原始数据中有视频痕迹（video字段非空或pic中有video_info）但视频URL缺失时才请求
    need_videos = msg.has_video_hint
    return need_expand, need_pics, need_videos


def _content_similarity(text1: str, text2: str) -> float:
    """计算两段文本的相似度，用于判断是否为同一条说说。

    使用简单的最长公共子串比例作为相似度指标。
    """
    if not text1 or not text2:
        return 0.0

    # 提取纯文本内容（去除昵称前缀）
    def extract_content(text: str) -> str:
        if "：" in text:
            return text.split("：", 1)[1]
        if ":" in text:
            return text.split(":", 1)[1]
        return text

    c1 = extract_content(text1).strip()
    c2 = extract_content(text2).strip()

    if not c1 or not c2:
        return 0.0

    # 如果一方完全包含另一方，认为是同一条
    if c1 in c2 or c2 in c1:
        return 1.0

    # 计算最长公共子串长度
    m, n = len(c1), len(c2)
    if m == 0 or n == 0:
        return 0.0

    # 使用动态规划计算最长公共子串
    max_len = 0
    dp = [[0] * (n + 1) for _ in range(2)]
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if c1[i - 1] == c2[j - 1]:
                dp[i % 2][j] = dp[(i - 1) % 2][j - 1] + 1
                max_len = max(max_len, dp[i % 2][j])
            else:
                dp[i % 2][j] = 0

    # 相似度 = 最长公共子串 / min(长度)
    similarity = max_len / min(m, n)
    return similarity


def _is_same_message(msg1: Message, msg2: Message) -> bool:
    """判断两条消息是否为同一条说说。

    基于 topic_id 或内容相似性判断。
    """
    # 如果有topic_id且相同，直接认为是同一条
    if msg1.topic_id and msg2.topic_id and msg1.topic_id == msg2.topic_id:
        return True

    # 基于时间和内容相似性判断
    if msg1.time and msg2.time and msg1.time == msg2.time:
        similarity = _content_similarity(msg1.content or "", msg2.content or "")
        if similarity >= 0.6:
            return True

    # 仅基于内容相似性（兜底）
    similarity = _content_similarity(msg1.content or "", msg2.content or "")
    return similarity >= 0.8


def _merge_message_content(target: Message, source: Message) -> bool:
    """从source 中更完整的内容合并到 target 中。

    Returns:
        True 如果 target 被更新
    """
    updated = False

    # 合并内容：保留更长的版本
    target_content = target.content or ""
    source_content = source.content or ""
    if len(source_content) > len(target_content):
        target.content = source_content
        target.has_full_content = source.has_full_content
        updated = True
    elif len(source_content) == len(target_content) and source_content != target_content:
        # 长度相同但内容不同，选择不包含截断标记的
        if _looks_truncated(target_content) and not _looks_truncated(source_content):
            target.content = source_content
            target.has_full_content = source.has_full_content
            updated = True

    # 合并图片：取并集
    if source.images:
        existing = set(target.images)
        for img in source.images:
            if img not in existing:
                target.images.append(img)
                existing.add(img)
                updated = True

    # 合并视频：取并集
    if source.videos:
        existing_urls = {v.url for v in target.videos if v.url}
        for vid in source.videos:
            if vid.url and vid.url not in existing_urls:
                target.videos.append(vid)
                existing_urls.add(vid.url)
                updated = True

    # 合并评论：如果source有更多评论
    if len(source.comments) > len(target.comments):
        target.comments = source.comments
        updated = True

    return updated


def smart_merge_messages(primary_msgs: list[Message], secondary_msgs: list[Message]) -> list[Message]:
    """智能合并两个数据源的消息列表。

    参考main.py 中的合并逻辑。
    1. 基于内容相似性识别重复消息
    2. 保留更完整的内容版本
    3. 合并图片、视频、评论等数据

    Args:
        primary_msgs: 主数据源（优先保留）
        secondary_msgs: 辅助数据源（用于补充更完整的内容）

    Returns:
        合并后的消息列表
    """
    if not secondary_msgs:
        return list(primary_msgs)

    result = list(primary_msgs)
    merged_indices = set()

    for sec_msg in secondary_msgs:
        found_match = False
        for idx, pri_msg in enumerate(result):
            if idx in merged_indices:
                continue
            if _is_same_message(pri_msg, sec_msg):
                found_match = True
                pri_len = len(pri_msg.content or "")
                sec_len = len(sec_msg.content or "")

                if sec_len > pri_len:
                    log(f"[智能合并] 发现更完整版本: {pri_len} -> {sec_len} 字", "debug")
                    _merge_message_content(pri_msg, sec_msg)
                else:
                    # 主数据源已经足够完整，但可能辅助数据源有其他信息
                    _merge_message_content(pri_msg, sec_msg)

                merged_indices.add(idx)
                break

        # 如果辅助数据源中的消息在primary中不存在，添加它
        if not found_match:
            result.append(sec_msg)

    return result


async def fetch_message_list_only(
    client: httpx.AsyncClient,
    cookies: dict,
    login_uin: str,
    progress_callback: Optional[Callable] = None,
) -> list[Message]:
    """仅获取说说列表（不触发详情补全）。

    与 fetch_all_messages 的区别：
    - 只拉取列表分页，不对截断说说调用详情接口
    - 返回的消息可能包含截断内容（has_full_content=False）
    - 供 IncrementalDownloader 做真正的增量对比，避免每次同步都全量重抓详情

    详情补全由调用方（IncrementalDownloader.sync_messages）按需触发，
    只对"本地缺失完整内容"的消息请求详情，大幅减少 API 调用次数。
    """
    is_valid, err_msg = _validate_cookies(cookies)
    if not is_valid:
        log_error_with_trace(f"获取说说列表失败: {err_msg}")
        return []

    log_section("获取说说列表(仅列表)")
    all_msgs: list[Message] = []
    pos = 0
    empty_count = 0
    total_in_api = 0
    page_num = 0
    rate_limit_retries = 0
    MAX_RATE_LIMIT_RETRIES = 10

    log_step("批量获取", f"开始获取说说列表数据 | 每页{cfg.PAGE_SIZE}条")

    while True:
        data = await fetch_messages(client, cookies, pos=pos, num=cfg.PAGE_SIZE)
        if data is None:
            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                log_error_with_trace(f"连续{cfg.MAX_EMPTY_PAGES}次请求失败，停止获取说说列表")
                break
            pos += cfg.PAGE_SIZE
            continue

        code = data.get("code", -1)
        if code != 0:
            msg = data.get("message", "")
            log(f"[API错误] 说说列表返回错误 code={code}, msg={msg}, pos={pos}", "error")

            if "使用人数过多" in msg or "频繁" in msg or "限制" in msg:
                rate_limit_retries += 1
                if rate_limit_retries >= MAX_RATE_LIMIT_RETRIES:
                    log_error_with_trace(f"限流重试已达{MAX_RATE_LIMIT_RETRIES}次上限，停止获取说说列表")
                    break
                retry_delay = cfg.RETRY_DELAY_BASE * (2 ** min(rate_limit_retries, 5))
                log(f"[API限流] 说说列表被限流 pos={pos}，将在{retry_delay} 秒后重试 ({rate_limit_retries}/{MAX_RATE_LIMIT_RETRIES})", "warning")
                await asyncio.sleep(retry_delay)
                continue

            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                break
            pos += cfg.PAGE_SIZE
            continue

        rate_limit_retries = 0

        msglist = data.get("msglist", [])
        total_in_api = data.get("total", total_in_api)
        more = data.get("more", "")

        if not msglist:
            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                log(f"[完成] 说说列表获取完毕，共{len(all_msgs)}条", "info")
                break
            if not _has_more_pages(more, total=total_in_api, fetched=len(all_msgs)):
                break
            pos += cfg.PAGE_SIZE
            continue

        empty_count = 0
        page_num += 1
        page_count = 0

        for item in msglist:
            msg = _parse_msglist_item(item)
            if msg:
                all_msgs.append(msg)
                page_count += 1

        time_info = ""
        times_in_page = [m.time for m in all_msgs[-page_count:] if m.time]
        if times_in_page:
            time_info = f" | {max(times_in_page).strftime('%Y-%m-%d')} ~ {min(times_in_page).strftime('%Y-%m-%d')}"

        log_progress(len(all_msgs), total_in_api or len(all_msgs), f"第{page_num}页获取{page_count}条{time_info}")

        if progress_callback:
            await progress_callback(len(all_msgs), pos, page_count)

        if not _has_more_pages(more, total=total_in_api, fetched=len(all_msgs)):
            break

        pos += cfg.PAGE_SIZE
        await asyncio.sleep(0.5)

    if all_msgs:
        times = [m.time for m in all_msgs if m.time]
        if times:
            log(f"[完成] 说说列表获取完成！共{len(all_msgs)}条 | 时间范围: {max(times).strftime('%Y-%m-%d')} ~ {min(times).strftime('%Y-%m-%d')}", "success")

        need_expand_count = sum(1 for m in all_msgs if m.topic_id and not m.has_full_content)
        if need_expand_count > 0:
            log(f"[列表] 其中 {need_expand_count} 条可能需要详情补全（由增量同步按需处理）", "info")

    return all_msgs


async def fetch_all_messages(
    client: httpx.AsyncClient,
    cookies: dict,
    login_uin: str,
    progress_callback: Optional[Callable] = None,
) -> list[Message]:
    """获取说说列表并自动补全详情（全量模式）。

    保留用于首次全量获取或不使用增量缓存的场景。
    增量同步请优先使用 fetch_message_list_only + IncrementalDownloader.sync_messages。
    """
    is_valid, err_msg = _validate_cookies(cookies)
    if not is_valid:
        log_error_with_trace(f"获取说说列表失败: {err_msg}")
        return []

    log_section("获取说说列表")
    all_msgs: list[Message] = []
    pos = 0
    empty_count = 0
    total_in_api = 0
    page_num = 0
    rate_limit_retries = 0
    MAX_RATE_LIMIT_RETRIES = 10

    log_step("批量获取", f"开始获取说说数据 | 每页{cfg.PAGE_SIZE}条")

    while True:
        data = await fetch_messages(client, cookies, pos=pos, num=cfg.PAGE_SIZE)
        if data is None:
            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                log_error_with_trace(f"连续{cfg.MAX_EMPTY_PAGES}次请求失败，停止获取说说")
                break
            pos += cfg.PAGE_SIZE
            continue

        code = data.get("code", -1)
        if code != 0:
            raw_json = json.dumps(data, ensure_ascii=False)
            msg = data.get("message", "")
            log(f"[API错误] 说说列表返回错误 code={code}, msg={msg}, pos={pos}", "error")
            log(f"[API详情] 服务器原始返回: {raw_json}", "error")

            if "使用人数过多" in msg or "频繁" in msg or "限制" in msg:
                rate_limit_retries += 1
                if rate_limit_retries >= MAX_RATE_LIMIT_RETRIES:
                    log_error_with_trace(f"限流重试已达{MAX_RATE_LIMIT_RETRIES}次上限，停止获取说说")
                    break
                retry_delay = cfg.RETRY_DELAY_BASE * (2 ** min(rate_limit_retries, 5))
                log(f"[API限流] 说说列表被限流 pos={pos}，将在{retry_delay} 秒后重试 ({rate_limit_retries}/{MAX_RATE_LIMIT_RETRIES})", "warning")
                await asyncio.sleep(retry_delay)
                continue

            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                break
            pos += cfg.PAGE_SIZE
            continue

        rate_limit_retries = 0

        msglist = data.get("msglist", [])
        total_in_api = data.get("total", total_in_api)
        more = data.get("more", "")

        if not msglist:
            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                log(f"[完成] 说说列表获取完毕，共{len(all_msgs)}条", "info")
                break
            if not _has_more_pages(more, total=total_in_api, fetched=len(all_msgs)):
                break
            pos += cfg.PAGE_SIZE
            continue

        empty_count = 0
        page_num += 1
        page_count = 0

        for item in msglist:
            msg = _parse_msglist_item(item)
            if msg:
                all_msgs.append(msg)
                page_count += 1

        time_info = ""
        times_in_page = [m.time for m in all_msgs[-page_count:] if m.time]
        if times_in_page:
            time_info = f" | {max(times_in_page).strftime('%Y-%m-%d')} ~ {min(times_in_page).strftime('%Y-%m-%d')}"

        log_progress(len(all_msgs), total_in_api or len(all_msgs), f"第{page_num}页获取{page_count}条{time_info}")

        if progress_callback:
            await progress_callback(len(all_msgs), pos, page_count)

        if not _has_more_pages(more, total=total_in_api, fetched=len(all_msgs)):
            break

        pos += cfg.PAGE_SIZE
        await asyncio.sleep(0.5)

    if all_msgs:
        times = [m.time for m in all_msgs if m.time]
        if times:
            log(f"[完成] 说说获取完成！共{len(all_msgs)}条 | 时间范围: {max(times).strftime('%Y-%m-%d')} ~ {min(times).strftime('%Y-%m-%d')}", "success")

        need_expand_count = sum(1 for m in all_msgs if m.topic_id and not m.has_full_content)
        need_pics_count = sum(1 for m in all_msgs if m.topic_id and m.pic_total > len(m.images))
        need_video_count = sum(1 for m in all_msgs if m.topic_id and m.has_video_hint)
        seen_detail_ids = set()
        msgs_need_detail = []
        for msg in all_msgs:
            if msg.topic_id and msg.topic_id not in seen_detail_ids:
                needs = _msg_needs_detail(msg)
                if any(needs):
                    seen_detail_ids.add(msg.topic_id)
                    msgs_need_detail.append(msg)

        if msgs_need_detail:
            log_section("获取说说详情")
            log_step("详情补全", f"共{len(msgs_need_detail)}条需要补全(展开{need_expand_count} 补图{need_pics_count} 补视频{need_video_count})")

            detail_rate_limiter = RateLimiter(max_requests=3, time_window=2.0, min_interval=0.5)
            consecutive_rate_limits = 0
            MAX_CONSECUTIVE_RATE_LIMITS = 5
            DETAIL_BATCH_SIZE = 5
            DETAIL_BATCH_DELAY = 2.0

            idx = -1
            for idx, msg in enumerate(msgs_need_detail):
                need_expand, need_pics, need_videos = _msg_needs_detail(msg)
                content_len = len(msg.content or "") if msg.content else 0
                log(f"[详情] {idx+1}/{len(msgs_need_detail)} | topicId={msg.topic_id} | 需展开={need_expand} | 图片{len(msg.images)}/{msg.pic_total} | 视频{len(msg.videos)}个 | 内容{content_len}字", "debug")

                host_uin = msg.user.uin if msg.user else ""

                await detail_rate_limiter.acquire()

                detail_data = await fetch_single_message(
                    client, cookies, msg.topic_id, host_uin=host_uin,
                    need_full_content=need_expand
                )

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
                        log(f"[API限流] 连续{MAX_CONSECUTIVE_RATE_LIMITS}次被限流，暂停详情获取。已处理 {idx}/{len(msgs_need_detail)} 条", "warning")
                        for remaining_msg in msgs_need_detail[idx:]:
                            if not remaining_msg.has_full_content:
                                remaining_msg.has_full_content = False
                        break

                    extra_delay = cfg.RETRY_DELAY_BASE * (2 ** min(consecutive_rate_limits, 4))
                    log(f"[API限流] 详情获取被限流，额外等待 {extra_delay:.1f} 秒", "warning")
                    await asyncio.sleep(extra_delay)
                    continue
                else:
                    consecutive_rate_limits = max(0, consecutive_rate_limits - 1)

                if detail_data and detail_data.get("code") == 0:
                    detail = detail_data.get("data", {})
                    if not detail:
                        detail = detail_data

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
                            log(f"[详情] 视频更新: 新增{len(detail_videos)}个 = 总计{len(msg.videos)}个", "debug")

                if not (detail_data and detail_data.get("code") == 0) and msg.pic_total > len(msg.images):
                    await detail_rate_limiter.acquire()
                    all_pic_urls = await fetch_all_pics(client, cookies, msg.topic_id, host_uin=host_uin)
                    if all_pic_urls:
                        merged_images = list(dict.fromkeys(msg.images + all_pic_urls))
                        msg.images = merged_images

                if (idx + 1) % DETAIL_BATCH_SIZE == 0 and idx < len(msgs_need_detail) - 1:
                    log(f"[详情] 批次休息 {DETAIL_BATCH_DELAY:.1f}秒(已处理{idx+1}/{len(msgs_need_detail)})", "debug")
                    await asyncio.sleep(DETAIL_BATCH_DELAY)

            log(f"[完成] 详情获取完成，共处理{min(idx + 1, len(msgs_need_detail))}条", "success")

    return all_msgs


async def fetch_all_board_messages(
    client: httpx.AsyncClient,
    cookies: dict,
    progress_callback: Optional[Callable] = None,
) -> list[Message]:
    is_valid, err_msg = _validate_cookies(cookies)
    if not is_valid:
        log_error_with_trace(f"获取留言板失败: {err_msg}")
        return []

    log_section("获取留言板")
    all_msgs: list[Message] = []
    pos = 0
    empty_count = 0
    total_in_api = 0

    log_step("批量获取", "开始获取留言板数据")

    while True:
        data = await fetch_board_messages(client, cookies, pos=pos, num=cfg.PAGE_SIZE)
        if data is None:
            empty_count += 1
            if pos == 0 and empty_count >= 1:
                log("[完成] 留言板无数据，可能未开启留言板功能", "info")
                break
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                log(f"[完成] 留言板获取结束，共{len(all_msgs)}条", "info")
                break
            pos += cfg.PAGE_SIZE
            continue

        msglist = data.get("data", {}).get("comment_list", [])
        total_in_api = data.get("data", {}).get("total", total_in_api)

        if total_in_api > 0 and len(all_msgs) >= total_in_api:
            log(f"[完成] 留言板已获取全部 {total_in_api} 条数据", "info")
            break

        if not msglist:
            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                break
            if total_in_api > 0 and len(all_msgs) >= total_in_api:
                break
            pos += cfg.PAGE_SIZE
            continue

        empty_count = 0
        page_count = 0
        for item in msglist:
            msg = _parse_board_item(item)
            if msg:
                all_msgs.append(msg)
                page_count += 1

        log_progress(len(all_msgs), total_in_api or len(all_msgs), f"留言 pos={pos} 获取{page_count}条")

        if progress_callback:
            await progress_callback(len(all_msgs), pos, page_count)

        if total_in_api > 0:
            if pos + cfg.PAGE_SIZE >= total_in_api or len(all_msgs) >= total_in_api:
                log(f"[完成] 留言板获取完成！共{len(all_msgs)}条", "success")
                break
        else:
            if page_count < cfg.PAGE_SIZE:
                break

        pos += cfg.PAGE_SIZE
        await asyncio.sleep(0.3)

    return all_msgs
