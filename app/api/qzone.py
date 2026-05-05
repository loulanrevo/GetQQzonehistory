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


def _parse_timestamp(ts: int) -> datetime:
    return datetime.fromtimestamp(ts)


def _parse_msglist_item(item: dict, login_uin: str) -> Optional[Message]:
    try:
        userinfo = item.get("userinfo", {})
        uin = str(userinfo.get("uin", ""))
        username = userinfo.get("nick", "")

        content = item.get("content", "")
        if not content:
            return None

        created_time = item.get("created_time", 0)
        msg_time = _parse_timestamp(created_time) if created_time else None

        images = []
        pic_infos = item.get("pic", item.get("picinfo", []))
        if isinstance(pic_infos, list):
            for pic in pic_infos:
                if isinstance(pic, dict):
                    url = pic.get("url", pic.get("origin_url", pic.get("large_url", "")))
                    if url:
                        if url.startswith("//"):
                            url = "https:" + url
                        images.append(url)
                elif isinstance(pic, str) and pic:
                    if pic.startswith("//"):
                        pic = "https:" + pic
                    images.append(pic)

        comments = []
        cmnt_list = item.get("commentlist", [])
        if isinstance(cmnt_list, list):
            for c in cmnt_list:
                if not isinstance(c, dict):
                    continue
                c_uin = str(c.get("uin", c.get("reply_uin", "")))
                c_name = c.get("nick", c.get("name", ""))
                c_content = c.get("content", "")
                c_time = c.get("create_time", 0)
                c_user = User(uin=c_uin, username=c_name) if c_uin else None
                comments.append(
                    Comment(
                        user=c_user,
                        time=_parse_timestamp(c_time) if c_time else None,
                        content=c_content,
                    )
                )

        forward_content = None
        rt = item.get("rt_uin", "")
        if rt:
            forward_content = item.get("rt_content", "")

        msg_type = "说说"
        if forward_content:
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
        )
    except Exception:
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

        user = User(uin=uin, username=username) if uin else None
        return Message(
            user=user,
            msg_type="留言",
            time=msg_time,
            content=content,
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
        "replynum": 10,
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
    except Exception:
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


async def fetch_all_messages(
    client: httpx.AsyncClient,
    cookies: dict,
    login_uin: str,
    progress_callback: Optional[Callable] = None,
) -> list[Message]:
    all_msgs: list[Message] = []
    pos = 0
    empty_count = 0

    while True:
        data = await fetch_messages(client, cookies, pos=pos, num=cfg.PAGE_SIZE)
        if data is None:
            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                break
            pos += cfg.PAGE_SIZE
            continue

        msglist = data.get("msglist", [])
        if not msglist:
            empty_count += 1
            if empty_count >= cfg.MAX_EMPTY_PAGES:
                break
            pos += cfg.PAGE_SIZE
            continue

        empty_count = 0
        page_count = 0
        for item in msglist:
            msg = _parse_msglist_item(item, login_uin)
            if msg:
                all_msgs.append(msg)
                page_count += 1

        if progress_callback:
            await progress_callback(len(all_msgs), pos, page_count)

        more = data.get("more", "")
        if more == "" or more == "0":
            break

        pos += cfg.PAGE_SIZE
        await asyncio.sleep(0.2)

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

        if progress_callback:
            await progress_callback(len(all_msgs), pos, page_count)

        total = data.get("data", {}).get("total", 0)
        if pos + cfg.PAGE_SIZE >= total:
            break

        pos += cfg.PAGE_SIZE
        await asyncio.sleep(0.2)

    return all_msgs
