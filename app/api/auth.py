from __future__ import annotations

import base64
import json
import re
import time
from typing import Optional

import httpx

import app.config as cfg
from app.api.crypto import bkn, ptqr_token
from app.models import User
from app.utils.logger import log, log_section, log_step, log_error_with_trace, log_api_request, log_api_response


async def fetch_qrcode(client: httpx.AsyncClient) -> tuple[Optional[str], Optional[str]]:
    log_api_request("fetch_qrcode", {"appid": cfg.APP_ID, "daid": cfg.DAID})
    url = cfg.QRCODE_URL
    params = {
        "appid": cfg.APP_ID,
        "e": 2,
        "l": "M",
        "s": 3,
        "d": 72,
        "v": 4,
        "t": "0.1",
        "daid": cfg.DAID,
        "pt_3rd_aid": 0,
    }
    try:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        base64_image = base64.b64encode(resp.content).decode("utf-8")
        qrsig = resp.cookies.get("qrsig")
        log_api_response("fetch_qrcode", resp.status_code, f"qrsig={'已获取' if qrsig else '未获取'}")
        return base64_image, qrsig
    except Exception as e:
        log_error_with_trace(f"获取二维码失败: {e}")
        return None, None


async def poll_qr_status(
    client: httpx.AsyncClient, qrsig: str
) -> tuple[str, Optional[dict], Optional[str], Optional[dict]]:
    try:
        token = ptqr_token(qrsig)
    except Exception as e:
        log_error_with_trace(f"生成ptqr_token失败: {e}")
        return "unknown", None, None, None
    url = cfg.QRCHECK_URL
    params = {
        "u1": cfg.LOGIN_SUCCESS_URL,
        "ptqrtoken": str(token),
        "ptredirect": 0,
        "h": 1,
        "t": 1,
        "g": 1,
        "from_ui": 1,
        "ptlang": 2052,
        "action": "0-0-" + str(int(time.time())),
        "js_ver": 20032614,
        "js_type": 1,
        "login_sig": "",
        "pt_uistyle": 40,
        "aid": cfg.APP_ID,
        "daid": cfg.DAID,
    }
    cookies = {"qrsig": qrsig}
    try:
        resp = await client.get(url, params=params, cookies=cookies)
        text = resp.text
    except Exception as e:
        log_error_with_trace(f"轮询二维码状态请求失败: {e}")
        return "unknown", None, None, None

    if "二维码未失效" in text:
        return "waiting", None, None, None
    elif "二维码认证中" in text:
        log_step("扫码登录", "二维码已扫描，等待手机确认")
        return "scanning", None, None, None
    elif "二维码已失效" in text:
        log("[扫码] 二维码已过期", "warning")
        return "expired", None, None, None
    elif "本次登录已被拒绝" in text:
        log("[扫码] 登录已被拒绝", "warning")
        return "rejected", None, None, None
    elif "登录成功" in text:
        resp_cookies = dict(resp.cookies)
        uin = resp_cookies.get("uin", "")
        sigx_match = re.findall(r"ptsigx=([^&]+)", text)
        sigx = sigx_match[0] if sigx_match else ""
        log_step("扫码登录", f"登录成功 | uin={uin}")
        return "success", resp_cookies, uin, {"sigx": sigx}
    return "unknown", None, None, None


async def exchange_cookies(
    client: httpx.AsyncClient, uin: str, sigx: str, resp_cookies: dict
) -> Optional[dict]:
    log_api_request("exchange_cookies", {"uin": uin})
    url = cfg.CHECK_SIG_URL
    params = {
        "pttype": 1,
        "uin": uin,
        "service": "ptqrlogin",
        "nodirect": 0,
        "ptsigx": sigx,
        "s_url": cfg.LOGIN_SUCCESS_URL,
        "f_url": "",
        "ptlang": 2052,
        "ptredirect": 100,
        "aid": cfg.APP_ID,
        "daid": cfg.DAID,
        "j_later": 0,
        "low_login_hour": 0,
        "regmaster": 0,
        "pt_login_type": 3,
        "pt_aid": 0,
        "pt_aaid": 16,
        "pt_light": 0,
        "pt_3rd_aid": 0,
    }
    try:
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as temp_client:
            response = await temp_client.get(url, params=params, cookies=resp_cookies)
            all_cookies = dict(resp_cookies)
            all_cookies.update(dict(response.cookies))
            all_cookies.update(dict(temp_client.cookies))
            cookie_keys = list(all_cookies.keys()) if all_cookies else []
            log_api_response("exchange_cookies", response.status_code, f"cookies_keys={cookie_keys}")
            return all_cookies if all_cookies else None
    except Exception as e:
        log_error_with_trace(f"交换Cookies失败: {e}")
        return None


async def get_user_info(client: httpx.AsyncClient, cookies: dict) -> Optional[User]:
    if not cookies:
        log("[错误] 获取用户信息失败: cookies为空", "error")
        return None
    p_skey = cookies.get("p_skey", "")
    g_tk = bkn(p_skey)
    uin = re.sub(r"^o0*", "", cookies.get("uin", ""))
    if not uin:
        log("[错误] 获取用户信息失败: uin为空", "error")
        return None
    url = cfg.PORTRAIT_URL
    params = {"g_tk": str(g_tk), "uins": uin}
    log_api_request("get_user_info", {"uin": uin})
    try:
        resp = await client.get(url, params=params, cookies=cookies, headers=cfg.DEFAULT_HEADERS)
        try:
            info = resp.content.decode("GBK")
        except UnicodeDecodeError:
            info = resp.content.decode("utf-8", errors="replace")
        info = info.strip()
        jsonp_match = re.sub(r"^[a-zA-Z_]\w*\((.*)\);?$", r"\1", info, flags=re.S)
        try:
            data = json.loads(jsonp_match)
        except json.JSONDecodeError:
            log_error_with_trace(f"获取用户信息JSONP解析失败: raw={info[:200]}")
            return User(uin=uin, username=uin)
        if not isinstance(data, dict):
            log_error_with_trace(f"获取用户信息响应格式异常: type={type(data).__name__}")
            return User(uin=uin, username=uin)
        user_data = data.get(uin)
        username = str(uin)
        if isinstance(user_data, list) and len(user_data) > 6 and user_data[6]:
            username = user_data[6]
        elif isinstance(user_data, dict):
            username = user_data.get("nick", user_data.get("name", str(uin)))
        log_api_response("get_user_info", resp.status_code, f"uin={uin} username={username}")
        return User(uin=uin, username=username)
    except Exception as e:
        log_error_with_trace(f"获取用户信息失败 uin={uin}: {e}")
        return User(uin=uin, username=uin)
