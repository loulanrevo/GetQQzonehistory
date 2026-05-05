# QQ空间历史内容获取工具 — 彻底重构计划 v2

## 一、重构核心思路：彻底重写，不局限于原有实现

原项目使用 HTML 抓取 + BeautifulSoup 解析的方式获取QQ空间数据，这是最慢最脆弱的方案。
QQ空间有 **JSON API** 可以直接返回结构化数据，速度提升数倍且无需 HTML 解析。

### 关键技术变更

| 维度 | 旧方案 | 新方案 | 提升 |
|------|--------|--------|------|
| HTTP库 | `requests`（同步阻塞） | `httpx`（异步并发） | 并发请求，速度数倍提升 |
| 数据获取 | HTML抓取 + BeautifulSoup解析 | JSON API 直接获取结构化数据 | 无需解析，数据完整 |
| 说说获取 | feeds2_html_pav_all（HTML） | emotion_cgi_msglist_v6（JSON） | 直接获取说说+评论+图片 |
| 留言获取 | 从feeds HTML中提取 | get_msglist（JSON） | 专用API，数据完整 |
| 好友获取 | 从feeds HTML中提取 | friend_show_qqfriends.cgi（JSON） | 完整好友列表 |
| Excel导出 | pandas（重依赖） | openpyxl（轻量） | 去除pandas依赖 |
| HTML解析 | BeautifulSoup（重依赖） | 不需要 | 去除BS4依赖 |
| 并发策略 | 逐页串行请求 | asyncio并发+信号量控制 | 多页同时获取 |

### 依赖变更

| 旧依赖 | 新依赖 | 说明 |
|--------|--------|------|
| `requests` | `httpx` | 异步HTTP客户端 |
| `beautifulsoup4` | **删除** | 不再需要HTML解析 |
| `pandas[clipboard]` | **删除** | 用openpyxl直接写Excel |
| `openpyxl` | `openpyxl` | 保留，直接用于Excel导出 |
| `flet` | `flet` | 保留，UI框架 |
| `requests-file` | **删除** | 未使用 |
| `requests-oauthlib` | **删除** | 未使用 |
| `requests-toolbelt` | **删除** | 未使用 |
| — | `aiofiles` | 异步文件写入 |

---

## 二、QQ空间 JSON API 清单

### 2.1 登录相关（保留原有逻辑，改用httpx）

| API | URL | 说明 |
|-----|-----|------|
| 二维码获取 | `https://ssl.ptlogin2.qq.com/ptqrshow` | 获取二维码图片+qrsig |
| 二维码状态 | `https://ssl.ptlogin2.qq.com/ptqrlogin` | 轮询扫码状态 |
| Cookie交换 | `https://ptlogin2.qzone.qq.com/check_sig` | 换取p_skey等Cookie |
| 用户信息 | `https://r.qzone.qq.com/fcg-bin/cgi_get_portrait.fcg` | 获取昵称头像 |

### 2.2 数据获取（全新JSON API）

| API | URL | 参数 | 返回 |
|-----|-----|------|------|
| 说说列表 | `https://user.qzone.qq.com/proxy/domain/taotao.qq.com/cgi-bin/emotion_cgi_msglist_v6` | uin, pos, num, g_tk | JSON：说说内容+图片+评论 |
| 留言板 | `https://user.qzone.qq.com/proxy/domain/m.qzone.qq.com/cgi-bin/new/get_msglist` | hostUin, uin, g_tk | JSON：留言列表 |
| 好友列表 | `https://user.qzone.qq.com/proxy/domain/r.qzone.qq.com/cgi-bin/tfriend/friend_show_qqfriends.cgi` | uin, g_tk | JSON：完整好友列表 |
| 最近访客 | `https://user.qzone.qq.com/proxy/domain/g.qzone.qq.com/cgi-bin/getVisitorList` | uin, g_tk | JSON：访客列表 |

---

## 三、新项目架构

```
GetQzonehistory-gui/
├── app/
│   ├── __init__.py
│   ├── main.py                  # 应用入口
│   ├── config.py                # 配置管理
│   ├── models.py                # 数据模型
│   ├── api/
│   │   ├── __init__.py
│   │   ├── auth.py              # 登录API（二维码+Cookie）
│   │   ├── qzone.py             # QQ空间JSON API
│   │   └── crypto.py            # 加密计算（bkn, ptqrToken）
│   ├── services/
│   │   ├── __init__.py
│   │   ├── data_manager.py      # 数据管理
│   │   └── exporter.py          # 导出服务
│   ├── ui/
│   │   ├── __init__.py
│   │   ├── app.py               # 主应用布局
│   │   ├── pages/
│   │   │   ├── __init__.py
│   │   │   ├── welcome.py       # 欢迎页
│   │   │   ├── login.py         # 登录页
│   │   │   ├── dashboard.py     # 数据概览
│   │   │   ├── messages.py      # 消息列表
│   │   │   ├── friends.py       # 好友列表
│   │   │   ├── pictures.py      # 照片墙
│   │   │   └── local_files.py   # 本地文件管理
│   │   └── components/
│   │       ├── __init__.py
│   │       ├── paginated_list.py
│   │       ├── message_card.py
│   │       └── image_viewer.py
│   └── utils/
│       ├── __init__.py
│       ├── logger.py
│       └── file_utils.py
├── assets/
│   ├── icon.ico
│   ├── icon.png
│   ├── loading.gif
│   └── logo.jpg
├── Dockerfile
├── nginx.conf
├── requirements.txt
├── .gitignore
└── README.md
```

注意：**去除了 `parser/` 目录**，因为JSON API直接返回结构化数据，无需HTML解析。

---

## 四、清理清单

### 需要删除的文件
- `.flutter_custom_devices.json` — Flutter配置，与项目无关
- `.flutter_tool_state` — Flutter状态，与项目无关
- `2724709493/` — 运行时用户数据，含隐私
- `error_log.txt` — 旧错误日志
- `log.txt` — 运行时日志
- `main.py` — 旧代码，重构后删除

### 需要删除的代码引用
- 所有 `Powered by LibraHp` / `LibraHp` 引用
- 所有 `raw.gitmirror.com/LibraHp/...` 远程URL
- `get_hitokoto()` 一言API
- 远程README拉取逻辑

### 需要清理的依赖
- `beautifulsoup4` → 删除
- `pandas[clipboard]` → 删除
- `requests-file` → 删除
- `requests-oauthlib` → 删除
- `requests-toolbelt` → 删除
- `requests` → 替换为 `httpx`

---

## 五、实施步骤

### 阶段一：项目清理
### 阶段二：创建模块结构 + 实现核心层（config, models, api, services, utils）
### 阶段三：实现UI层（pages + components）
### 阶段四：实现入口 + 删除旧代码 + 验证
