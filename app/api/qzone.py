from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime
from typing import Callable, Optional

import httpx

import app.config as cfg
from app.api.crypto import bkn
from app.models import Comment, Message, User
from app.utils.logger import log


def _parse_timestamp(ts) -> datetime:
    if isinstance(ts, str):
        try:
            return datetime.fromtimestamp(int(ts))
        except (ValueError, OSError):
            return datetime.now()
    if isinstance(ts, (int, float)) and ts > 0:
        try:
            return datetime.fromtimestamp(int(ts))
        except (ValueError, OSError):
            return datetime.now()
    return datetime.now()


async def fetch_single_message(
    client: httpx.AsyncClient, cookies: dict, topic_id: str, host_uin: str = ""
) -> Optional[dict]:
    g_tk = bkn(cookies.get("p_skey", ""))
    uin = host_uin or re.sub(r"o0*", "", cookies.get("uin", ""))
    params = {
        "uin": uin,
        "topicId": topic_id,
        "format": "json",
        "g_tk": g_tk,
        "code_version": 1,
        "need_private_comment": 1,
        "not_trunc_con": 1,
    }
    try:
        resp = await client.get(
            cfg.MSGDETAIL_URL,
            params=params,
            cookies=cookies,
            headers=cfg.DEFAULT_HEADERS,
            timeout=15.0,
        )
        text = resp.text
        if text.startswith("_Callback("):
            text = text[10:-2]
        data = json.loads(text)
        return data
    except Exception as e:
        log(f"获取单条说说详情失败 topicId={topic_id}: {e}", "error")
        return None


async def fetch_all_pics(
    client: httpx.AsyncClient, cookies: dict, topic_id: str, host_uin: str = ""
) -> list[str]:
    g_tk = bkn(cookies.get("p_skey", ""))
    uin = host_uin or re.sub(r"o0*", "", cookies.get("uin", ""))
    params = {
        "uin": uin,
        "tid": topic_id,
        "format": "json",
        "g_tk": g_tk,
    }
    try:
        resp = await client.get(
            cfg.PICS_URL,
            params=params,
            cookies=cookies,
            headers=cfg.DEFAULT_HEADERS,
            timeout=15.0,
        )
        text = resp.text
        if text.startswith("_Callback("):
            text = text[10:-2]
        data = json.loads(text)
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


async def fetch_comment_replies(
    client: httpx.AsyncClient, cookies: dict, topic_id: str, start: int = 0, num: int = 20
) -> Optional[dict]:
    g_tk = bkn(cookies.get("p_skey", ""))
    uin = re.sub(r"o0*", "", cookies.get("uin", ""))
    params = {
        "need_private_comment": 1,
        "uin": uin,
        "hostUin": uin,
        "start": start,
        "num": num,
        "order": 1,
        "topicId": topic_id,
        "format": "json",
        "g_tk": g_tk,
    }
    try:
        resp = await client.get(
            "https://user.qzone.qq.com/proxy/domain/taotao.qzone.qq.com/cgi-bin/emotion_cgi_getcmtreply_v6",
            params=params,
            cookies=cookies,
            headers=cfg.DEFAULT_HEADERS,
            timeout=15.0,
        )
        text = resp.text
        if text.startswith("_Callback("):
            text = text[10:-2]
        data = json.loads(text)
        return data
    except Exception as e:
        log(f"获取评论回复失败 topicId={topic_id}: {e}", "error")
        return None


def _parse_comment_reply(item: dict) -> Optional[Comment]:
    try:
        c_uin = str(item.get("uin", item.get("reply_uin", "")))
        c_name = item.get("nick", item.get("name", ""))
        c_content = item.get("content", "")
        c_time = item.get("create_time", 0)
        c_type = item.get("type", 0)
        c_reply_uin = str(item.get("reply_uin", "")) if item.get("reply_uin") else None
        c_reply_name = item.get("reply_nick", "")

        c_user = User(uin=c_uin, username=c_name) if c_uin else None

        prefix = ""
        if c_type == 1 and c_reply_uin and c_reply_name:
            prefix = f"回复 @{c_reply_name}："

        log(f"[回复解析] {c_name}({c_uin}) | type={c_type} | 回复={c_reply_name}", "debug")

        return Comment(
            user=c_user,
            time=_parse_timestamp(c_time) if c_time else None,
            content=prefix + c_content if c_content else c_content,
            comment_type=c_type,
            reply_to=c_reply_name if c_reply_name else None,
        )
    except Exception as e:
        log(f"解析评论回复失败: {e}", "error")
        return None


def _extract_pic_url(pic: dict) -> str:
    url = ""
    for key in ("origin_url", "url", "large_url", "pre_url", "url1", "url2", "url3"):
        url = pic.get(key, "")
        if url and "http" in url:
            break
    else:
        url = ""
    if not url:
        for key in pic.keys():
            val = pic.get(key, "")
            if isinstance(val, str) and "http" in val and ("img" in key.lower() or "pic" in key.lower() or "url" in key.lower()):
                url = val
                break
    if url and url.startswith("//"):
        url = "https:" + url
    return url


def _parse_msglist_item(item: dict, _login_uin: str) -> Optional[Message]:
    try:
        userinfo = item.get("userinfo", {})
        uin = str(userinfo.get("uin", ""))
        username = userinfo.get("nick", "")

        content = item.get("content", "")
        if not content:
            conlist = item.get("conlist", [{}])
            if isinstance(conlist, list) and conlist:
                content = conlist[0].get("con", "")
            if not content:
                return None

        has_more_con = item.get("has_more_con", False)
        has_full_content = not has_more_con
        topic_id = str(item.get("tid", item.get("topicId", "")))

        log(f"[内容解析] tid={topic_id} | 内容长度={len(content)} | has_more_con={has_more_con}", "debug")

        created_time = item.get("created_time", 0)
        msg_time = _parse_timestamp(created_time) if created_time else None

        images = []
        pic_infos = item.get("pic", [])
        pic_total = item.get("pictotal", 0)
        log(f"[图片解析] tid={topic_id} | pic字段类型={type(pic_infos).__name__} | 数量={len(pic_infos) if isinstance(pic_infos, list) else 'N/A'} | pictotal={pic_total}", "debug")

        if isinstance(pic_infos, list):
            for idx, pic in enumerate(pic_infos):
                if isinstance(pic, dict):
                    url = _extract_pic_url(pic)
                    if url:
                        images.append(url)
                        log(f"[图片] {idx}: {url[:80]}...", "debug")
                elif isinstance(pic, str) and pic:
                    if pic.startswith("//"):
                        pic = "https:" + pic
                    if "http" in pic:
                        images.append(pic)

        images = list(dict.fromkeys(images))
        log(f"[图片解析完成] tid={topic_id} | 获取到{len(images)}张图片 | pictotal={pic_total}", "info")

        videos = []
        video_infos = item.get("video", [])
        if isinstance(video_infos, list):
            for v in video_infos:
                if isinstance(v, dict):
                    v_url = v.get("url", v.get("playurl", v.get("video_url", "")))
                    if v_url and "http" in v_url:
                        if v_url.startswith("//"):
                            v_url = "https:" + v_url
                        videos.append(v_url)
                elif isinstance(v, str) and v and "http" in v:
                    videos.append(v)
        log(f"[视频检测] tid={topic_id} | 检测到{len(videos)}个视频", "info" if videos else "debug")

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
        log(f"[音乐检测] tid={topic_id} | 检测到{len(music_list)}首音乐", "info" if music_list else "debug")

        location = item.get("source_name", item.get("location", ""))
        if location:
            log(f"[位置信息] tid={topic_id} | 位置: {location}", "info")

        comments = []
        cmnt_list = item.get("commentlist", [])
        log(f"[评论解析] tid={topic_id} | 评论数={len(cmnt_list) if isinstance(cmnt_list, list) else 0}", "debug")

        if isinstance(cmnt_list, list):
            for idx, c in enumerate(cmnt_list):
                if not isinstance(c, dict):
                    continue
                c_uin = str(c.get("uin", c.get("reply_uin", "")))
                c_name = c.get("nick", c.get("name", ""))
                c_content = c.get("content", "")
                c_time = c.get("create_time", 0)
                c_type = c.get("type", 0)
                c_reply_uin = str(c.get("reply_uin", "")) if c.get("reply_uin") else None
                c_reply_name = c.get("reply_nick", "")

                c_user = User(uin=c_uin, username=c_name) if c_uin else None

                log(f"[评论{idx}] {c_name}({c_uin}) | type={c_type} | 回复={c_reply_name}({c_reply_uin}) | 内容长度={len(c_content)}", "debug")

                prefix = ""
                if c_type == 1 and c_reply_uin and c_reply_name:
                    prefix = f"回复 @{c_reply_name}："

                comments.append(
                    Comment(
                        user=c_user,
                        time=_parse_timestamp(c_time) if c_time else None,
                        content=prefix + c_content if c_content else c_content,
                        comment_type=c_type,
                        reply_to=c_reply_name if c_reply_name else None,
                    )
                )

        log(f"[评论解析完成] tid={topic_id} | 解析到{len(comments)}条评论", "info")

        forward_content = None
        rt_uin = item.get("rt_uin", "")
        rt_title = item.get("rt_title", "")
        rt_content = item.get("rt_content", "")
        if rt_uin:
            forward_content = rt_title or rt_content or ""

        msg_type = "说说"
        if forward_content or rt_uin:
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
        msg_time = _parse_timestamp(int(created_time)) if created_time else None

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
    except Exception:
        return None


def _parse_friend(f: dict) -> Optional[User]:
    try:
        uin = str(f.get("uin", ""))
        username = f.get("nick", f.get("name", ""))
        if not uin:
            return None
        return User(uin=uin, username=username)
    except Exception:
        return None


async def fetch_messages(
    client: httpx.AsyncClient, cookies: dict, pos: int = 0, num: int = cfg.PAGE_SIZE
) -> Optional[dict]:
    g_tk = bkn(cookies.get("p_skey", ""))
    uin = re.sub(r"o0*", "", cookies.get("uin", ""))
    params = {
        "uin": uin,
        "ftype": 0,
        "sort": 0,
        "pos": pos,
        "num": num,
        "replynum": 100,
        "g_tk": g_tk,
        "code_version": 1,
        "format": "json",
        "need_private_comment": 1,
    }
    try:
        resp = await client.get(
            cfg.MSGLIST_URL,
            params=params,
            cookies=cookies,
            headers=cfg.DEFAULT_HEADERS,
            timeout=15.0,
        )
        text = resp.text
        if text.startswith("_Callback("):
            text = text[10:-2]
        data = json.loads(text)
        return data
    except Exception as e:
        log(f"请求消息列表失败 pos={pos}: {e}", "error")
        return None


async def fetch_board_messages(
    client: httpx.AsyncClient, cookies: dict, pos: int = 0, num: int = cfg.PAGE_SIZE
) -> Optional[dict]:
    g_tk = bkn(cookies.get("p_skey", ""))
    uin = re.sub(r"o0*", "", cookies.get("uin", ""))
    params = {
        "hostUin": uin,
        "uin": uin,
        "format": "json",
        "inCharset": "utf-8",
        "outCharset": "utf-8",
        "g_tk": g_tk,
        "pos": pos,
        "num": num,
    }
    try:
        resp = await client.get(
            cfg.BOARD_URL,
            params=params,
            cookies=cookies,
            headers=cfg.DEFAULT_HEADERS,
            timeout=15.0,
        )
        text = resp.text
        if text.startswith("_Callback("):
            text = text[10:-2]
        data = json.loads(text)
        return data
    except Exception:
        return None


async def fetch_friends(
    client: httpx.AsyncClient, cookies: dict
) -> list[User]:
    g_tk = bkn(cookies.get("p_skey", ""))
    uin = re.sub(r"o0*", "", cookies.get("uin", ""))
    params = {
        "uin": uin,
        "g_tk": g_tk,
        "format": "json",
    }
    try:
        resp = await client.get(
            cfg.FRIENDS_URL,
            params=params,
            cookies=cookies,
            headers=cfg.DEFAULT_HEADERS,
            timeout=15.0,
        )
        text = resp.text
        if text.startswith("_Callback("):
            text = text[10:-2]
        data = json.loads(text)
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
        return unique
    except Exception:
        return []


def _has_more_pages(more) -> bool:
    if more is None:
        return False
    if isinstance(more, int):
        return more != 0
    if isinstance(more, str):
        return more.strip() not in ("", "0")
    return bool(more)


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

    while True:
        data = await fetch_messages(client, cookies, pos=pos, num=cfg.PAGE_SIZE)
        if data is None:
            empty_count += 1
            log(f"消息列表请求失败 (连续第{empty_count}次), pos={pos}", "warning")
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                log(f"连续{cfg.MAX_EMPTY_PAGES}次请求失败，停止获取", "error")
                break
            pos += cfg.PAGE_SIZE
            continue

        code = data.get("code", -1)
        if code != 0:
            log(f"API返回错误 code={code}, msg={data.get('message', '')}, pos={pos}", "error")
            log(f"API完整响应（前500字符）: {str(data)[:500]}", "debug")
            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                break
            pos += cfg.PAGE_SIZE
            continue

        msglist = data.get("msglist", [])
        total_in_api = data.get("total", total_in_api)
        more = data.get("more", "")

        log(f"pos={pos} | API返回: code={code} | total={total_in_api} | more='{more}' | msglist长度={len(msglist) if msglist else 0}", "info")

        if msglist:
            first_time = _parse_timestamp(msglist[0].get("created_time", 0)) if msglist[0].get("created_time") else None
            last_time = _parse_timestamp(msglist[-1].get("created_time", 0)) if msglist[-1].get("created_time") else None
            log(f"本页时间范围: {first_time} ~ {last_time}", "debug")

        if not msglist:
            empty_count += 1
            log(f"pos={pos} 无消息数据 (连续第{empty_count}次空页)", "info")
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                log(f"连续{cfg.MAX_EMPTY_PAGES}页无数据，停止获取", "info")
                break
            if not _has_more_pages(more):
                log(f"API返回more={more}（无更多数据），停止获取", "info")
                break
            pos += cfg.PAGE_SIZE
            continue

        empty_count = 0
        page_count = 0
        earliest_time = None
        latest_time = None

        for item in msglist:
            msg = _parse_msglist_item(item, login_uin)
            if msg:
                all_msgs.append(msg)
                page_count += 1
                if msg.time:
                    if earliest_time is None or msg.time < earliest_time:
                        earliest_time = msg.time
                    if latest_time is None or msg.time > latest_time:
                        latest_time = msg.time

        time_info = ""
        if earliest_time and latest_time:
            time_info = f" | 时间范围: {latest_time.strftime('%Y-%m-%d %H:%M')} ~ {earliest_time.strftime('%Y-%m-%d %H:%M')}"

        log(f"pos={pos} 获取{page_count}条 | 累计{len(all_msgs)}条 | API总数={total_in_api}{time_info}")

        if progress_callback:
            await progress_callback(len(all_msgs), pos, page_count)

        if not _has_more_pages(more):
            log(f"API返回more={more}（已到末尾或无更多数据）| total={total_in_api} | 已获取{len(all_msgs)}条", "info")
            break

        log(f"继续获取下一页: pos={pos} -> {pos + cfg.PAGE_SIZE} | more={more}", "info")

        pos += cfg.PAGE_SIZE
        await asyncio.sleep(0.3)

    if all_msgs:
        times = [m.time for m in all_msgs if m.time]
        if times:
            log(f"消息列表获取完成！共{len(all_msgs)}条 | 时间范围: {max(times).strftime('%Y-%m-%d %H:%M')} ~ {min(times).strftime('%Y-%m-%d %H:%M')}", "success")

        need_expand_msgs = [m for m in all_msgs if m.topic_id and not m.has_full_content]
        need_pics_msgs = [m for m in all_msgs if m.topic_id and m.pic_total > len(m.images)]
        msgs_need_detail = list(dict.fromkeys(need_expand_msgs + need_pics_msgs))

        if msgs_need_detail:
            log(f"检测到{len(msgs_need_detail)}条需要获取详情的说说（{len(need_expand_msgs)}条需展开全文 + {len(need_pics_msgs)}条需获取全部图片），开始获取完整内容...", "info")
            for idx, msg in enumerate(msgs_need_detail):
                need_expand = not msg.has_full_content
                need_pics = msg.pic_total > len(msg.images)
                log(f"[获取详情] {idx+1}/{len(msgs_need_detail)} tid={msg.topic_id} | 已有图片{len(msg.images)}/{msg.pic_total}张 | 需展开={need_expand} | 需获取图片={need_pics}", "info")

                host_uin = msg.user.uin if msg.user else ""

                if need_expand:
                    detail_data = await fetch_single_message(client, cookies, msg.topic_id, host_uin=host_uin)
                    if detail_data and detail_data.get("code") == 0:
                        detail = detail_data.get("data", {})
                        full_content = detail.get("content", "")
                        if full_content and len(full_content) > len(msg.content or ""):
                            old_len = len(msg.content or "")
                            msg.content = full_content
                            msg.has_full_content = True
                            log(f"[展开成功] tid={msg.topic_id} | {old_len} -> {len(full_content)} 字符", "success")

                        detail_images = []
                        pic_infos = detail.get("pic", [])
                        if isinstance(pic_infos, list):
                            for pic in pic_infos:
                                if isinstance(pic, dict):
                                    url = _extract_pic_url(pic)
                                    if url:
                                        detail_images.append(url)
                        if detail_images:
                            merged_images = list(dict.fromkeys(msg.images + detail_images))
                            if len(merged_images) > len(msg.images):
                                log(f"[图片更新-详情] tid={msg.topic_id} | 新增{len(merged_images) - len(msg.images)}张图片 | 总计{len(merged_images)}张", "info")
                            msg.images = merged_images

                        detail_comments = []
                        cmnt_list = detail.get("commentlist", [])
                        if isinstance(cmnt_list, list):
                            for c in cmnt_list:
                                if not isinstance(c, dict):
                                    continue
                                c_uin = str(c.get("uin", c.get("reply_uin", "")))
                                c_name = c.get("nick", c.get("name", ""))
                                c_content = c.get("content", "")
                                c_time = c.get("create_time", 0)
                                c_type = c.get("type", 0)
                                c_reply_uin = str(c.get("reply_uin", "")) if c.get("reply_uin") else None
                                c_reply_name = c.get("reply_nick", "")

                                c_user = User(uin=c_uin, username=c_name) if c_uin else None

                                prefix = ""
                                if c_type == 1 and c_reply_uin and c_reply_name:
                                    prefix = f"回复 @{c_reply_name}："

                                detail_comments.append(
                                    Comment(
                                        user=c_user,
                                        time=_parse_timestamp(c_time) if c_time else None,
                                        content=prefix + c_content if c_content else c_content,
                                        comment_type=c_type,
                                        reply_to=c_reply_name if c_reply_name else None,
                                    )
                                )
                        if detail_comments:
                            msg.comments = detail_comments
                            log(f"[评论更新] tid={msg.topic_id} | 更新为{len(detail_comments)}条评论", "info")

                        reply_data = await fetch_comment_replies(client, cookies, msg.topic_id)
                        if reply_data and reply_data.get("code") == 0:
                            reply_list = reply_data.get("data", {}).get("reply_list", [])
                            if isinstance(reply_list, list) and reply_list:
                                for r in reply_list:
                                    if not isinstance(r, dict):
                                        continue
                                    reply_comment = _parse_comment_reply(r)
                                    if reply_comment:
                                        msg.comments.append(reply_comment)
                                log(f"[评论回复] tid={msg.topic_id} | 新增{len(reply_list)}条回复 | 总计{len(msg.comments)}条", "success")

                if need_pics:
                    all_pic_urls = await fetch_all_pics(client, cookies, msg.topic_id, host_uin=host_uin)
                    if all_pic_urls:
                        merged_images = list(dict.fromkeys(msg.images + all_pic_urls))
                        added = len(merged_images) - len(msg.images)
                        if added > 0:
                            log(f"[全部图片] tid={msg.topic_id} | 新增{added}张图片 | 总计{len(merged_images)}/{msg.pic_total}张", "success")
                        msg.images = merged_images

                await asyncio.sleep(0.2)

            log(f"说说详情获取完成！共处理{len(msgs_need_detail)}条", "success")

    return all_msgs


async def fetch_all_board_messages(
    client: httpx.AsyncClient,
    cookies: dict,
    progress_callback: Optional[Callable] = None,
) -> list[Message]:
    all_msgs: list[Message] = []
    pos = 0
    empty_count = 0

    while True:
        data = await fetch_board_messages(client, cookies, pos=pos, num=cfg.PAGE_SIZE)
        if data is None:
            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                break
            pos += cfg.PAGE_SIZE
            continue

        msglist = data.get("data", {}).get("comment_list", [])
        if not msglist:
            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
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

        total = data.get("data", {}).get("total", 0)
        if total > 0 and pos + cfg.PAGE_SIZE >= total:
            break

        pos += cfg.PAGE_SIZE
        await asyncio.sleep(0.3)

    log(f"留言获取完成！共{len(all_msgs)}条", "success")
    return all_msgs
