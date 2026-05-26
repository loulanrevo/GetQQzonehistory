from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime
from typing import Callable, Optional

import httpx

import app.config as cfg
from app.api.crypto import bkn
from app.models import Comment, Message, User, Video
from app.utils.logger import log


def _parse_timestamp(ts) -> datetime:
    if ts is None:
        return datetime.now()
    if isinstance(ts, str):
        ts = ts.strip()
        if not ts:
            return datetime.now()
        try:
            return datetime.fromtimestamp(int(ts))
        except (ValueError, OSError, TypeError):
            return datetime.now()
    if isinstance(ts, (int, float)) and ts > 0:
        try:
            return datetime.fromtimestamp(int(ts))
        except (ValueError, OSError, TypeError):
            return datetime.now()
    return datetime.now()


def _extract_uin(cookies: dict, fallback_uin: str = "") -> str:
    uin = re.sub(r"^o0*", "", cookies.get("uin", ""))
    return uin or fallback_uin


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
    raw_txt = re.sub(r"^_(?:preloadCallback|Callback)\((.*)\);?$", r"\1", text, flags=re.S)
    try:
        return json.loads(raw_txt)
    except json.JSONDecodeError:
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
        "callback": "_preloadCallback",
        "code_version": "1",
        "format": "jsonp",
        "need_private_comment": "1",
    }
    # 仅在确实需要完整内容时才添加 not_trunc_con=1 参数
    # 如果只是为了补全图片/视频，不添加此参数可减少响应大小和服务器压力
    if need_full_content:
        params["not_trunc_con"] = "1"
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
                content = detail.get("content", "")
                has_more_con = detail.get("has_more_con", 0)
                log(f"[API详情] tid={topic_id} content_len={len(content)} has_more_con={has_more_con}", "debug")
                return data

            msg = data.get("message", "未知错误")
            last_error = msg
            if "使用人数过多" in msg or "频繁" in msg or "限制" in msg:
                delay = cfg.RETRY_DELAY_BASE * (2 ** attempt)
                log(f"获取详情被限流 tid={topic_id}，将在 {delay} 秒后重试 ({attempt + 1}/{cfg.MAX_RETRIES})", "warning")
                await asyncio.sleep(delay)
                continue
            log(f"获取详情失败 tid={topic_id} | code={data.get('code')} msg={msg}", "warning")
            return None
        except Exception as e:
            last_error = str(e)
            log(f"获取详情异常 tid={topic_id} (尝试 {attempt + 1}/{cfg.MAX_RETRIES}): {e}", "warning")
            if attempt < cfg.MAX_RETRIES - 1:
                await asyncio.sleep(cfg.RETRY_DELAY_BASE * (2 ** attempt))
    log(f"获取详情最终失败 tid={topic_id}: {last_error}", "error")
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

        c_reply_uin = str(c.get("reply_uin", "")) if c.get("reply_uin") else ""

        c_user = User(uin=c_uin, username=c_name) if c_uin else None

        sub_list_3 = c.get("list_3", [])
        sub_list = c.get("list", [])
        active_sub = sub_list_3 if isinstance(sub_list_3, list) and sub_list_3 else sub_list
        try:
            parsed_time = _parse_timestamp(c_time) if c_time else None
        except Exception:
            parsed_time = None

        comment = Comment(
            user=c_user,
            time=parsed_time,
            content=c_content or "",
            comment_type=c_type,
            reply_to=c_reply_name if c_reply_name else None,
            reply_to_uin=c_reply_uin,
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


def _extract_video_url(v: dict) -> str:
    url = ""
    for key in ("url1", "url3", "url", "playurl", "video_url", "url2"):
        val = v.get(key, "")
        if val:
            val = _normalize_url(val)
            if "http" in val or val.startswith("https"):
                url = val
                break
    if not url:
        for key in v.keys():
            val = v.get(key, "")
            if isinstance(val, str) and val and ("http" in val or val.startswith("//")):
                if "url" in key.lower() or "video" in key.lower() or "play" in key.lower():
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
    for key in ("origin_url", "url", "large_url", "pre_url", "url1", "url2", "url3"):
        url = pic.get(key, "")
        if url and ("http" in url or url.startswith("//")):
            break
    else:
        url = ""
    if not url:
        for key in pic.keys():
            val = pic.get(key, "")
            if isinstance(val, str) and ("http" in val or val.startswith("//")) and ("img" in key.lower() or "pic" in key.lower() or "url" in key.lower()):
                url = val
                break
    return _normalize_url(url)


def _parse_pics_and_videos(item: dict) -> tuple[list[str], list[Video]]:
    """从 item 的 pic 和 video 字段解析图片URL列表和视频列表。"""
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
                if "http" in url:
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
                if "http" in url:
                    videos.append(Video(url=url))

    return images, videos


def _parse_comments_from_list(cmnt_list: list) -> list:
    """从 commentlist 字段解析评论列表。"""
    comments = []
    if isinstance(cmnt_list, list):
        for c in cmnt_list:
            if not isinstance(c, dict):
                continue
            parsed = _parse_single_comment(c)
            if parsed:
                comments.append(parsed)
    return comments


def _parse_msglist_item(item: dict, _login_uin: str) -> Optional[Message]:
    try:
        userinfo = item.get("userinfo", {})
        uin = str(userinfo.get("uin", ""))
        username = userinfo.get("nick", "")

        content = item.get("content", "")
        # 只有content为空时才从conlist拼接作为备选
        # 不再用 len(content) < 10 作为阈值，因为短说说（如"好开心"）是完整内容
        if not content or not content.strip():
            conlist = item.get("conlist", [])
            if isinstance(conlist, list) and conlist:
                parts = []
                for seg in conlist:
                    if isinstance(seg, dict):
                        con_text = seg.get("con", "")
                        if con_text:
                            parts.append(con_text)
                    elif isinstance(seg, str) and seg:
                        parts.append(seg)
                conlist_content = "".join(parts)
                if conlist_content:
                    content = conlist_content
            if not content:
                return None

        has_more_con = item.get("has_more_con", 0)
        if isinstance(has_more_con, str):
            has_more_con = has_more_con.strip() not in ("", "0", "false", "False")
        elif isinstance(has_more_con, int):
            has_more_con = has_more_con != 0
        else:
            has_more_con = bool(has_more_con)

        has_full_content = not has_more_con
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
    }
    try:
        resp = await client.get(
            cfg.MSGLIST_URL,
            params=params,
            cookies=cookies,
            headers=_build_api_headers(cookies, uin),
            timeout=15.0,
        )
        data = _parse_jsonp(resp.text)
        return data
    except httpx.TimeoutException:
        log(f"请求消息列表超时 pos={pos}", "warning")
        return None
    except httpx.HTTPStatusError as e:
        log(f"请求消息列表HTTP错误 pos={pos}: {e.response.status_code}", "error")
        return None
    except Exception as e:
        log(f"请求消息列表失败 pos={pos}: {e}", "error")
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
            return None
        data = _parse_jsonp(text)
        return data
    except httpx.TimeoutException:
        log(f"请求留言板消息超时 pos={pos}", "warning")
        return None
    except json.JSONDecodeError:
        return None
    except Exception as e:
        log(f"请求留言板消息失败 pos={pos}: {e}", "error")
        return None


async def fetch_friends(
    client: httpx.AsyncClient, cookies: dict
) -> list[User]:
    uin = _extract_uin(cookies)
    g_tk = bkn(cookies.get("p_skey", ""))
    params = {
        "uin": f"{uin}",
        "g_tk": f"{g_tk}",
        "format": "jsonp",
        "callback": "_preloadCallback",
    }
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
            log(f"好友列表去重完成: 原始{len(friends)}人, 去重后{len(unique)}人", "debug")
            return unique
        except Exception as e:
            last_error = str(e)
            log(f"获取好友列表失败 (尝试 {attempt + 1}/{cfg.MAX_RETRIES}): {e}", "warning")
            if attempt < cfg.MAX_RETRIES - 1:
                await asyncio.sleep(cfg.RETRY_DELAY_BASE * (2 ** attempt))
    log(f"获取好友列表最终失败: {last_error}", "error")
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


# QQ空间说说内容截断阈值经验值：约250字
# 小于此长度的内容即使标记为截断，也很可能是完整内容（API标记误差）
CONTENT_TRUNCATE_THRESHOLD = 250


def _msg_needs_detail(msg: Message) -> tuple[bool, bool, bool]:
    """判断消息是否需要获取详情API。

    仅在以下条件为真时才调用详情API：
    - need_expand: 内容被截断 (has_more_con=1) 且当前内容长度>=截断阈值，需要获取完整文本
    - need_pics: 图片数量不完整 (pic_total > len(images))
    - need_videos: 原始数据中有视频痕迹但视频URL缺失 (has_video_hint=True)

    优化点：
    - 短文本（<250字）即使标记截断也不请求详情，减少大量冗余API调用
    - 评论不再作为获取详情的理由，因为列表API已返回评论数据
    - 没有视频痕迹的说说不应触发need_videos，因为它们本来就没有视频
    """
    content_len = len(msg.content or "")
    # 只有内容确实较长且被截断时才请求展开，短文本的截断标记通常是API误差
    need_expand = not msg.has_full_content and content_len >= CONTENT_TRUNCATE_THRESHOLD
    need_pics = msg.pic_total > len(msg.images)
    # 只有原始数据中有视频痕迹（video字段非空或pic中有video_info）但视频URL缺失时才请求
    need_videos = msg.has_video_hint
    return need_expand, need_pics, need_videos


async def fetch_all_messages(
    client: httpx.AsyncClient,
    cookies: dict,
    login_uin: str,
    progress_callback: Optional[Callable] = None,
) -> list[Message]:
    all_msgs: list[Message] = []
    pos = 0
    empty_count = 0
    total_in_api = 0
    page_num = 0

    while True:
        data = await fetch_messages(client, cookies, pos=pos, num=cfg.PAGE_SIZE)
        if data is None:
            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                log(f"连续{cfg.MAX_EMPTY_PAGES}次请求失败，停止获取", "error")
                break
            pos += cfg.PAGE_SIZE
            continue

        code = data.get("code", -1)
        if code != 0:
            raw_json = json.dumps(data, ensure_ascii=False)
            msg = data.get("message", "")
            log(f"API返回错误 code={code}, msg={msg}, pos={pos}", "error")
            log(f"服务器原始返回: {raw_json}", "error")

            # 限流重试
            if "使用人数过多" in msg or "频繁" in msg or "限制" in msg:
                retry_delay = 5.0
                log(f"消息列表被限流 pos={pos}，将在 {retry_delay} 秒后重试", "warning")
                await asyncio.sleep(retry_delay)
                continue

            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                break
            pos += cfg.PAGE_SIZE
            continue

        msglist = data.get("msglist", [])
        total_in_api = data.get("total", total_in_api)
        more = data.get("more", "")

        if not msglist:
            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                break
            if not _has_more_pages(more, total=total_in_api, fetched=len(all_msgs)):
                break
            pos += cfg.PAGE_SIZE
            continue

        empty_count = 0
        page_num += 1
        page_count = 0

        for item in msglist:
            msg = _parse_msglist_item(item, login_uin)
            if msg:
                all_msgs.append(msg)
                page_count += 1

        time_info = ""
        times_in_page = [m.time for m in all_msgs[-page_count:] if m.time]
        if times_in_page:
            time_info = f" | {max(times_in_page).strftime('%Y-%m-%d')} ~ {min(times_in_page).strftime('%Y-%m-%d')}"

        log(f"第{page_num}页: 获取{page_count}条 | 累计{len(all_msgs)}/{total_in_api}条{time_info}")

        if progress_callback:
            await progress_callback(len(all_msgs), pos, page_count)

        if not _has_more_pages(more, total=total_in_api, fetched=len(all_msgs)):
            break

        pos += cfg.PAGE_SIZE
        await asyncio.sleep(0.3)

    if all_msgs:
        times = [m.time for m in all_msgs if m.time]
        if times:
            log(f"说说获取完成！共{len(all_msgs)}条 | {max(times).strftime('%Y-%m-%d')} ~ {min(times).strftime('%Y-%m-%d')}", "success")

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
            log(f"开始获取详情: 共{len(msgs_need_detail)}条 (展开{need_expand_count} 补图{need_pics_count} 补视频{need_video_count})", "info")
            for idx, msg in enumerate(msgs_need_detail):
                need_expand, need_pics, need_videos = _msg_needs_detail(msg)
                content_len = len(msg.content or "") if msg.content else 0
                log(f"[详情] {idx+1}/{len(msgs_need_detail)} | topicId={msg.topic_id} | need_expand={need_expand} | 图片{len(msg.images)}/{msg.pic_total} | 视频{len(msg.videos)}条 | 内容{content_len}字", "debug")

                host_uin = msg.user.uin if msg.user else ""

                # 仅在需要展开内容时才请求完整内容，减少服务器压力和响应时间
                detail_data = await fetch_single_message(
                    client, cookies, msg.topic_id, host_uin=host_uin,
                    need_full_content=need_expand
                )
                if detail_data and detail_data.get("code") == 0:
                    detail = detail_data.get("data", {})

                    # 补全截断内容
                    if need_expand:
                        full_content = detail.get("content", "")
                        if not full_content:
                            conlist = detail.get("conlist", [])
                            if isinstance(conlist, list) and conlist:
                                parts = []
                                for seg in conlist:
                                    if isinstance(seg, dict):
                                        con_text = seg.get("con", "")
                                        if con_text:
                                            parts.append(con_text)
                                    elif isinstance(seg, str) and seg:
                                        parts.append(seg)
                                full_content = "".join(parts)
                        if full_content:
                            original_len = len(msg.content or "")
                            if not msg.content or len(full_content) > original_len:
                                log(f"[详情] 内容更新: {original_len}字 -> {len(full_content)}字", "debug")
                                msg.content = full_content
                                msg.has_full_content = True

                    # 补全图片和视频
                    if need_pics or need_videos:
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
                            log(f"[详情] 视频更新: 新增{len(detail_videos)}个 = 总计{len(msg.videos)}个", "debug")

                # 仅当详情API失败且图片不全时，才使用备用图片API
                if not (detail_data and detail_data.get("code") == 0) and msg.pic_total > len(msg.images):
                    all_pic_urls = await fetch_all_pics(client, cookies, msg.topic_id, host_uin=host_uin)
                    if all_pic_urls:
                        merged_images = list(dict.fromkeys(msg.images + all_pic_urls))
                        msg.images = merged_images

                await asyncio.sleep(0.5)

            log(f"详情获取完成，共处理{len(msgs_need_detail)}条", "success")

    return all_msgs


async def fetch_all_board_messages(
    client: httpx.AsyncClient,
    cookies: dict,
    progress_callback: Optional[Callable] = None,
) -> list[Message]:
    all_msgs: list[Message] = []
    pos = 0
    empty_count = 0
    total_in_api = 0

    while True:
        data = await fetch_board_messages(client, cookies, pos=pos, num=cfg.PAGE_SIZE)
        if data is None:
            empty_count += 1
            if pos == 0 and empty_count >= 1:
                log("留言板无数据，可能未开启留言板功能", "info")
                break
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                break
            pos += cfg.PAGE_SIZE
            continue

        msglist = data.get("data", {}).get("comment_list", [])
        total_in_api = data.get("data", {}).get("total", total_in_api)

        # 如果API返回total且我们已经获取完所有数据，提前终止
        if total_in_api > 0 and pos >= total_in_api:
            log(f"留言板已获取全部 {total_in_api} 条数据", "info")
            break

        if not msglist:
            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                break
            # 如果已知total且当前位置已超过total，终止循环
            if total_in_api > 0 and pos >= total_in_api:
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

        log(f"留言 pos={pos} 获取{page_count}条 | 累计{len(all_msgs)}条")

        if progress_callback:
            await progress_callback(len(all_msgs), pos, page_count)

        # 优先使用total判断终止条件
        if total_in_api > 0:
            if pos + cfg.PAGE_SIZE >= total_in_api or len(all_msgs) >= total_in_api:
                log(f"留言板获取完成！共{len(all_msgs)}条", "success")
                break
        else:
            # 无total时回退到空页判断
            if page_count < cfg.PAGE_SIZE:
                break

        pos += cfg.PAGE_SIZE
        await asyncio.sleep(0.3)

    return all_msgs
