from dataclasses import dataclass, field

VERSION = "2.0.0"
APP_ID = 549000912
DAID = 5

QRCODE_URL = "https://ssl.ptlogin2.qq.com/ptqrshow"
QRCHECK_URL = "https://ssl.ptlogin2.qq.com/ptqrlogin"
CHECK_SIG_URL = "https://ptlogin2.qzone.qq.com/check_sig"
LOGIN_SUCCESS_URL = "https://qzs.qq.com/qzone/v5/loginsucc.html?para=izone"
PORTRAIT_URL = "https://r.qzone.qq.com/fcg-bin/cgi_get_portrait.fcg"

MSGLIST_URL = "https://user.qzone.qq.com/proxy/domain/taotao.qq.com/cgi-bin/emotion_cgi_msglist_v6"
MSGDETAIL_URL = "https://user.qzone.qq.com/proxy/domain/taotao.qq.com/cgi-bin/emotion_cgi_msgdetail_v6"
PICS_URL = "https://user.qzone.qq.com/proxy/domain/taotao.qq.com/cgi-bin/emotion_cgi_get_pics_v6"
BOARD_URL = "https://user.qzone.qq.com/proxy/domain/m.qzone.qq.com/cgi-bin/new/get_msglist"
FRIENDS_URL = "https://user.qzone.qq.com/proxy/domain/r.qzone.qq.com/cgi-bin/tfriend/friend_show_qqfriends.cgi"
VISITOR_URL = "https://user.qzone.qq.com/proxy/domain/g.qzone.qq.com/cgi-bin/getVisitorList"

AVATAR_URL_TEMPLATE = "http://q1.qlogo.cn/g?b=qq&nk={uin}&s=100"
USER_SPACE_TEMPLATE = "https://user.qzone.qq.com/{uin}/"

PAGE_SIZE = 20
CONCURRENT_REQUESTS = 5
POLL_INTERVAL = 2.0
MAX_EMPTY_PAGES = 3

DEFAULT_HEADERS = {
    "authority": "user.qzone.qq.com",
    "accept": "application/json, text/plain, */*",
    "accept-language": "zh-CN,zh;q=0.9,en;q=0.8",
    "cache-control": "no-cache",
    "pragma": "no-cache",
    "sec-ch-ua": '"Not A(Brand";v="99", "Microsoft Edge";v="121", "Chromium";v="121"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-origin",
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 Edg/121.0.0.0",
}
