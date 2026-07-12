from __future__ import annotations

import asyncio
import base64
import html as html_module
import json
import os
import re
from datetime import datetime
from typing import Optional

import httpx
from openpyxl import Workbook

from app.models import Message, QzoneData, User, Video
from app.utils.logger import log


_EMOJI_PATTERN = re.compile(r'\[em\](e?\d+)\[/em\]')


def _escape_yaml_string(s: str) -> str:
    s = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return s


def _clean_emoji(text: str) -> str:
    return _EMOJI_PATTERN.sub('', text).strip()


def _slugify(text: str, max_len: int = 60) -> str:
    text = re.sub(r'[<>:"/\\|?*\n\r\t]', '_', text)
    text = re.sub(r'_+', '_', text).strip('_')
    if len(text) > max_len:
        text = text[:max_len].rstrip('_')
    return text or 'untitled'


def _replace_em_to_img(match: re.Match) -> str:
    emoji_code = match.group(1)
    return f'<img src="https://qzonestyle.gtimg.cn/qzone/em/{emoji_code}.gif" alt="{emoji_code}" style="width:24px;height:24px;vertical-align:middle;">'


class ExportService:
    @staticmethod
    def _get_save_path(data: QzoneData, title: str, ext: str) -> str:
        uin = data.now_login_user.uin if data.now_login_user else "unknown"
        safe_title = re.sub(r'[<>:"/\\|?*]', '_', title)
        return os.path.join(data.save_path or os.getcwd(), f"{uin}_{safe_title}_data.{ext}")

    @staticmethod
    def export_json(data: QzoneData, items: list, title: str):
        json_data = []
        for item in items:
            if isinstance(item, User):
                json_data.append(item.to_dict())
            elif isinstance(item, Message):
                json_data.append(item.to_dict())

        path = ExportService._get_save_path(data, title, "json")
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(json_data, f, ensure_ascii=False, indent=4)
            log(f"导出成功：{path}", "success")
        except Exception as e:
            log(f"导出JSON失败：{e}", "error")

    @staticmethod
    def export_excel(data: QzoneData, items: list, title: str):
        wb = Workbook()
        ws = wb.active
        if ws is None:
            log("创建工作表失败", "error")
            return
        ws.title = title

        if items and isinstance(items[0], User):
            ws.append(["QQ号", "昵称", "头像URL", "空间链接"])
            for item in items:
                ws.append([item.uin, item.username, item.avatar_url, item.link])
        elif items and isinstance(items[0], Message):
            ws.append(["昵称", "类型", "时间", "内容", "图片", "评论数"])
            for item in items:
                comments_text = ""
                if item.comments:
                    comments_text = "; ".join(
                        c.content for c in item.comments if c.content
                    )
                images_text = ", ".join(item.images) if item.images else ""
                time_str = str(item.time) if item.time else ""
                ws.append([
                    item.user.username if item.user else "",
                    item.msg_type or "",
                    time_str,
                    item.content or "",
                    images_text,
                    comments_text,
                ])

        path = ExportService._get_save_path(data, title, "xlsx")
        try:
            wb.save(path)
            log(f"导出成功：{path}", "success")
        except Exception as e:
            log(f"导出Excel失败：{e}", "error")

    @staticmethod
    def export_markdown(data: QzoneData, items: list, title: str):
        lines = [f"# {title}\n"]
        for item in items:
            if isinstance(item, User):
                lines.append(f"## {item.username}\n")
                lines.append(f"- QQ: {item.uin}")
                lines.append(f"- 头像: ![{item.uin}]({item.avatar_url})")
                lines.append(f"- 空间: {item.link}\n")
            elif isinstance(item, Message):
                time_str = item.time.strftime("%Y-%m-%d %H:%M:%S") if isinstance(item.time, datetime) else str(item.time)
                lines.append(f"## {item.user.username if item.user else '未知'}\n")
                lines.append(f"- 时间: {time_str}")
                if item.location:
                    lines.append(f"- 📍 位置: {item.location}")
                lines.append(f"- 内容: {item.content}")
                for img in item.images:
                    lines.append(f"- 图片: ![]({img})")
                for v in item.videos:
                    v_url = v.url if hasattr(v, 'url') else str(v)
                    lines.append(f"- 🎬 视频: {v_url}")
                for m in item.music:
                    m_title = m.get("title", "未知")
                    author = f" - {m.get('author', '')}" if m.get("author") else ""
                    cover = f" ![{m_title}]({m.get('cover', '')})" if m.get("cover") else ""
                    lines.append(f"- 🎵 音乐: **{m_title}**{author}{cover}")
                for c in item.comments:
                    if c.content:
                        c_author = c.user.username if c.user else "未知"
                        avatar = c.user.avatar_url if c.user and c.user.avatar_url else ""
                        c_time_str = c.time.strftime("%Y-%m-%d %H:%M") if isinstance(c.time, datetime) else ""
                        reply_text = f" (回复 @{c.reply_to})" if c.reply_to else ""

                        lines.append(f"  - **{c_author}**{reply_text} ![{c_author}]({avatar}) ({c_time_str})")
                        lines.append(f"    - {c.content}")
                if item.forward_content:
                    lines.append(f"- 转发内容: {item.forward_content}")
                lines.append("")

        path = ExportService._get_save_path(data, title, "md")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            log(f"导出成功：{path}", "success")
        except Exception as e:
            log(f"导出Markdown失败：{e}", "error")

    @staticmethod
    def export_html(data: QzoneData, items: list, title: str):
        html_parts = [
            '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
            f'<title>{html_module.escape(title)}</title>',
            '<style>body{font-family:Arial,sans-serif;background:#f4f4f4;display:flex;justify-content:center;padding:20px}',
            '.container{display:flex;flex-direction:column;gap:20px;width:60%}',
            '.card{background:#fff;border-radius:10px;box-shadow:0 4px 10px rgba(0,0,0,.1);overflow:hidden;padding:15px}',
            '.header{display:flex;align-items:center;gap:15px}',
            '.avatar{width:50px;height:50px;border-radius:50%}',
            '.nickname{font-weight:bold;color:#333}.time{font-size:12px;color:#777}',
            '.content{color:#555;margin:10px 0}.img{max-width:100%;border-radius:8px}',
            '.comment{border-top:1px solid #eee;padding:10px 0;color:#777;font-size:14px}',
            '.comment-item{display:flex;gap:10px;margin-bottom:8px}',
            '.comment-avatar{width:32px;height:32px;border-radius:50%;flex-shrink:0}',
            '.comment-body{flex:1}',
            '.comment-author{font-weight:bold;color:#333;font-size:13px}',
            '.comment-text{color:#555;font-size:14px;margin-top:4px}',
            '.comment-time{color:#999;font-size:12px;margin-top:2px}',
            '.reply-indicator{color:#12B7F5;font-size:12px;margin-left:5px}',
            '.card:hover{transform:translateY(-3px);transition:transform .2s}</style></head>',
            '<body><div class="container">',
        ]

        for item in items:
            if not isinstance(item, Message):
                continue
            msg_avatar = html_module.escape(item.user.avatar_url if item.user else "")
            nickname = html_module.escape(item.user.username if item.user else "未知")
            msg_time_str = html_module.escape(str(item.time) if item.time else "")
            content = html_module.escape(item.content or "")

            img_html = ""
            for img_url in item.images:
                safe_url = html_module.escape(img_url, quote=True)
                img_html += f'<img src="{safe_url}" class="img" alt="图片">'

            video_html = ""
            if item.videos:
                video_html += '<div style="margin:10px 0"><strong>🎬 视频:</strong><br>'
                for v in item.videos:
                    v_url = v.url if hasattr(v, 'url') else str(v)
                    safe_v_url = html_module.escape(v_url, quote=True)
                    video_html += f'<video controls style="max-width:100%;border-radius:8px;margin:5px 0"><source src="{safe_v_url}"></video><br>'
                video_html += '</div>'

            music_html = ""
            if item.music:
                music_html += '<div style="margin:10px 0"><strong>🎵 音乐:</strong><ul>'
                for m in item.music:
                    cover = m.get("cover", "")
                    m_title = m.get("title", "未知")
                    author = m.get("author", "")
                    music_html += f'<li style="display:flex;align-items:center;gap:10px;margin:5px 0">'
                    if cover:
                        safe_cover = html_module.escape(cover, quote=True)
                        music_html += f'<img src="{safe_cover}" style="width:50px;height:50px;border-radius:8px">'
                    music_html += f'<div><strong>{m_title}</strong>{f" - {author}" if author else ""}</div></li>'
                music_html += '</ul></div>'

            location_html = ""
            if item.location:
                location_html = f'<div style="color:#12B7F5;font-size:13px;margin:5px 0">📍 {item.location}</div>'

            comment_html = ""
            if item.comments:
                comment_html += '<div class="comment"><div style="font-weight:bold;color:#333;margin-bottom:10px">评论 (' + str(len(item.comments)) + ')</div>'
                for c in item.comments:
                    if c.content:
                        c_avatar = html_module.escape(c.user.avatar_url if c.user and c.user.avatar_url else "")
                        author = html_module.escape(c.user.username if c.user else "未知")
                        c_time_str = c.time.strftime("%Y-%m-%d %H:%M") if isinstance(c.time, datetime) else ""
                        reply_html = f'<span class="reply-indicator">回复 @{html_module.escape(c.reply_to)}</span>' if c.reply_to else ""

                        comment_html += (
                            f'<div class="comment-item">'
                            f'<img src="{c_avatar}" class="comment-avatar" alt="{author}">'
                            f'<div class="comment-body">'
                            f'<div class="comment-author">{author}{reply_html}</div>'
                            f'<div class="comment-text">{html_module.escape(c.content)}</div>'
                            f'<div class="comment-time">{c_time_str}</div>'
                            f'</div></div>'
                        )
                comment_html += '</div>'

            forward_html = ""
            if item.forward_content:
                forward_html = f'<div class="content" style="color:#999;border-left:3px solid #ddd;padding-left:10px">转发: {html_module.escape(item.forward_content)}</div>'

            html_parts.append(
                f'<div class="card"><div class="header">'
                f'<img src="{msg_avatar}" class="avatar">'
                f'<div><div class="nickname">{nickname}</div><div class="time">{msg_time_str}</div></div>'
                f'</div>{location_html}<div class="content">{content}</div>'
                f'{img_html}{video_html}{music_html}{forward_html}{comment_html}</div>'
            )

        html_parts.append("</div></body></html>")
        path = ExportService._get_save_path(data, title, "html")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("".join(html_parts))
            log(f"导出成功：{path}", "success")
        except Exception as e:
            log(f"导出HTML失败：{e}", "error")

    @staticmethod
    def export_qzone_webpage(data: QzoneData, items: list, title: str = "QQ空间说说"):
        uin = data.now_login_user.uin if data.now_login_user else "unknown"
        avatar_url = data.now_login_user.avatar_url if data.now_login_user else ""
        username = data.now_login_user.username if data.now_login_user else "未知"

        html_template = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        body {{
            font-family: "Microsoft YaHei", Arial, sans-serif;
            background-color: #f5f5f5;
            margin: 0;
            padding: 20px;
        }}
        .container {{
            max-width: 700px;
            margin: 0 auto;
        }}
        .post {{
            background-color: #333;
            color: #fff;
            padding: 20px;
            margin-bottom: 20px;
            border-radius: 10px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.2);
        }}
        .avatar {{
            float: left;
            margin-right: 15px;
        }}
        .avatar img {{
            width: 50px;
            height: 50px;
            border-radius: 50%;
            object-fit: cover;
        }}
        .content {{
            overflow: hidden;
        }}
        .nickname {{
            font-size: 1.1em;
            font-weight: bold;
            color: #fff;
        }}
        .time {{
            color: #999;
            font-size: 0.85em;
            margin-top: 2px;
        }}
        .message {{
            margin-top: 10px;
            font-size: 1em;
            line-height: 1.6;
            word-wrap: break-word;
        }}
        .image {{
            margin-top: 10px;
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            grid-gap: 10px;
            justify-items: center;
        }}
        .image img {{
            width: 100%;
            height: auto;
            max-height: 200px;
            object-fit: cover;
            border-radius: 8px;
            cursor: pointer;
            transition: opacity 0.2s;
        }}
        .image img:hover {{
            opacity: 0.85;
        }}
        .comments {{
            margin-top: 15px;
            background-color: #444;
            padding: 10px 15px;
            border-radius: 8px;
        }}
        .comment {{
            display: flex;
            align-items: flex-start;
            gap: 10px;
            padding: 8px 0;
            border-bottom: 1px solid #555;
        }}
        .comment:last-child {{
            border-bottom: none;
        }}
        .comment .avatar img {{
            width: 32px;
            height: 32px;
            border-radius: 50%;
        }}
        .comment .nickname {{
            font-size: 0.95em;
            font-weight: bold;
            color: #ddd;
        }}
        .comment .time {{
            font-size: 0.75em;
            color: #aaa;
        }}
        .comment .message {{
            margin-top: 2px;
            font-size: 0.9em;
            color: #eee;
        }}
        .forward-box {{
            margin-top: 10px;
            padding: 10px;
            background-color: #3a3a3a;
            border-left: 3px solid #666;
            border-radius: 4px;
            color: #ccc;
            font-size: 0.95em;
        }}
        .location {{
            color: #12B7F5;
            font-size: 0.85em;
            margin-top: 5px;
        }}
        .video-box {{
            margin-top: 10px;
        }}
        .video-box video {{
            max-width: 100%;
            border-radius: 8px;
        }}
        .music-box {{
            margin-top: 10px;
            display: flex;
            align-items: center;
            gap: 10px;
            background-color: #3a3a3a;
            padding: 8px;
            border-radius: 8px;
        }}
        .music-box img {{
            width: 50px;
            height: 50px;
            border-radius: 6px;
        }}
        .clearfix::after {{
            content: "";
            display: table;
            clear: both;
        }}
    </style>
</head>
<body>
    <div class="container">
        {posts}
    </div>
    <script>
        document.querySelectorAll(".image img").forEach(img => {{
            img.addEventListener("click", function() {{
                window.open(this.src, '_blank');
            }});
        }});
    </script>
</body>
</html>"""

        post_template_parts = {
            "open": '<div class="post clearfix"><div class="avatar"><img src="',
            "avatar_url_end": '" alt="头像"></div><div class="content"><div class="nickname">',
            "nickname_end": '</div><div class="time">',
            "time_end": '</div><div class="message">',
            "message_end": '</div>',
            "close": '</div></div>',
        }

        comment_template_parts = {
            "open": '<div class="comment"><div class="avatar"><img src="',
            "avatar_url_end": '" alt="评论头像"></div><div><div class="nickname">',
            "nickname_end": '</div><div class="time">',
            "time_end": '</div><div class="message">',
            "message_end": '</div></div></div>',
        }

        sorted_items = sorted(
            [item for item in items if isinstance(item, Message)],
            key=lambda x: x.time if x.time else datetime.min,
            reverse=True,
        )

        posts_html = ""
        for item in sorted_items:
            time_str = ""
            if item.time:
                if isinstance(item.time, datetime):
                    time_str = item.time.strftime("%Y年%m月%d日 %H:%M:%S")
                else:
                    time_str = str(item.time)

            content = item.content or ""
            content = _EMOJI_PATTERN.sub(_replace_em_to_img, content)
            content = content.replace("\n", "<br>")

            img_html = ""
            if item.images:
                img_parts = ['<div class="image">']
                for img_url in item.images:
                    if img_url and img_url.startswith("http"):
                        safe_url = html_module.escape(img_url.replace("/m&ek=1&kp=1", "/s&ek=1&kp=1").replace("!/m/", "!/s/"), quote=True)
                        img_parts.append(f'<img src="{safe_url}" alt="图片">')
                img_parts.append("</div>")
                img_html = "\n".join(img_parts)

            video_html = ""
            if item.videos:
                video_parts = ['<div class="video-box">']
                for v in item.videos:
                    v_url = v.url if hasattr(v, "url") else str(v)
                    if v_url:
                        safe_v_url = html_module.escape(v_url, quote=True)
                        video_parts.append(f'<video controls><source src="{safe_v_url}"></video>')
                video_parts.append("</div>")
                video_html = "\n".join(video_parts)

            music_html = ""
            if item.music:
                music_parts = []
                for m in item.music:
                    cover = m.get("cover", "")
                    m_title = m.get("title", "未知")
                    author = m.get("author", "")
                    part = '<div class="music-box">'
                    if cover:
                        part += f'<img src="{html_module.escape(cover, quote=True)}" alt="封面">'
                    part += f'<div><strong>{html_module.escape(m_title)}</strong>'
                    if author:
                        part += f'<br><span style="color:#aaa;font-size:0.85em;">{html_module.escape(author)}</span>'
                    part += "</div></div>"
                    music_parts.append(part)
                music_html = "\n".join(music_parts)

            location_html = ""
            if item.location:
                location_html = f'<div class="location">📍 {html_module.escape(item.location)}</div>'

            comment_html = ""
            if item.comments:
                comment_parts = ['<div class="comments">']
                for c in item.comments:
                    if not c.content:
                        continue
                    c_avatar = html_module.escape(c.user.avatar_url if c.user and c.user.avatar_url else "")
                    c_name = html_module.escape(c.user.username if c.user else "未知")
                    c_time = ""
                    if c.time:
                        c_time = c.time.strftime("%Y-%m-%d %H:%M") if isinstance(c.time, datetime) else str(c.time)
                    c_content = _EMOJI_PATTERN.sub(_replace_em_to_img, c.content)
                    c_content = c_content.replace("\n", "<br>")
                    comment_parts.append(
                        comment_template_parts["open"]
                        + c_avatar
                        + comment_template_parts["avatar_url_end"]
                        + c_name
                        + comment_template_parts["nickname_end"]
                        + c_time
                        + comment_template_parts["time_end"]
                        + c_content
                        + comment_template_parts["message_end"]
                    )
                comment_parts.append("</div>")
                comment_html = "\n".join(comment_parts)

            forward_html = ""
            if item.forward_content:
                fwd = _EMOJI_PATTERN.sub(_replace_em_to_img, item.forward_content)
                fwd = fwd.replace("\n", "<br>")
                forward_html = f'<div class="forward-box">{fwd}</div>'

            posts_html += (
                post_template_parts["open"]
                + html_module.escape(item.user.avatar_url if item.user and item.user.avatar_url else avatar_url, quote=True)
                + post_template_parts["avatar_url_end"]
                + html_module.escape(item.user.username if item.user and item.user.username else username)
                + post_template_parts["nickname_end"]
                + html_module.escape(time_str)
                + post_template_parts["time_end"]
                + content
                + post_template_parts["message_end"]
                + location_html
                + img_html
                + video_html
                + music_html
                + forward_html
                + comment_html
                + post_template_parts["close"]
            )

        final_html = html_template.replace("{title}", html_module.escape(title)).replace("{posts}", posts_html)
        path = os.path.join(data.save_path or os.getcwd(), f"{uin}_说说网页版.html")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(final_html)
            log(f"导出QQ空间网页版成功：{path}", "success")
        except Exception as e:
            log(f"导出QQ空间网页版失败：{e}", "error")

    @staticmethod
    def export_hexo_markdown(data: QzoneData, items: list, client: Optional[httpx.AsyncClient] = None):
        output_dir = os.path.join(data.save_path or os.getcwd(), "hexo_posts")
        try:
            os.makedirs(output_dir, exist_ok=True)
        except OSError as e:
            log(f"创建Hexo输出目录失败: {e}", "error")
            return

        async def _download_images():
            """并行下载所有图片 URL 并返回 {url: data_uri} 映射。"""
            effective_client = client
            own_client = effective_client is None
            if own_client:
                effective_client = httpx.AsyncClient(timeout=60.0, follow_redirects=True)
            try:
                if not effective_client or not items:
                    return {}
                all_urls = set()
                for item in items:
                    if isinstance(item, Message):
                        for img_url in item.images:
                            if img_url and "http" in img_url:
                                all_urls.add(img_url)
                if not all_urls:
                    return {}

                async def _fetch_one(url: str) -> tuple[str, str]:
                    ext = ".jpg"
                    if ".png" in url.lower():
                        ext = ".png"
                    elif ".gif" in url.lower():
                        ext = ".gif"
                    elif ".webp" in url.lower():
                        ext = ".webp"
                    data_uri = await ExportService._download_as_data_uri(effective_client, url, ext)
                    return url, data_uri or url

                tasks = [_fetch_one(u) for u in all_urls]
                results = await asyncio.gather(*tasks, return_exceptions=True)
                url_map = {}
                for r in results:
                    if isinstance(r, tuple):
                        url_map[r[0]] = r[1]
                return url_map
            finally:
                if own_client and effective_client is not None:
                    await effective_client.aclose()

        url_map = {}
        try:
            url_map = asyncio.run(_download_images())
        except Exception:
            url_map = {}

        count = 0
        for idx, item in enumerate(items):
            if not isinstance(item, Message):
                continue
            time_str = item.time.strftime("%Y-%m-%d %H:%M:%S") if isinstance(item.time, datetime) else str(item.time)
            date_str = item.time.strftime("%Y-%m-%d") if isinstance(item.time, datetime) else str(item.time)[:10]
            content = item.content or ""
            title_text = content[:50] + "..." if len(content) > 50 else content
            title_text = title_text.replace("\n", " ")

            hexo = f'---\ntitle: "{_escape_yaml_string(title_text)}"\ndate: {time_str}\ntags: [QQ空间, 说说]\ncategories: [生活记录]\n---\n\n'
            hexo += f"**发布者**: {item.user.username if item.user else '未知'}\n**时间**: {time_str}\n\n{content}\n\n"
            for img_url in item.images:
                embedded = url_map.get(img_url, img_url) if url_map else img_url
                hexo += f"![图片]({embedded})\n\n"
            def _render_comment(c, depth=0):
                indent = "  " * depth
                child_parts = [_render_comment(child, depth + 1) for child in c.children if child.content]
                return f"{indent}- {c.display_text()}\n" + "".join(child_parts)

            for c in item.comments:
                if c.content:
                    hexo += _render_comment(c, 0) + "\n"

            safe_name = re.sub(r'[<>:"/\\|?*]', '_', f"qzone_post_{idx}_{date_str}")
            try:
                with open(os.path.join(output_dir, f"{safe_name}.md"), "w", encoding="utf-8") as f:
                    f.write(hexo)
            except OSError as e:
                log(f"写入Hexo文件失败 {safe_name}: {e}", "error")
                continue
            count += 1

        log(f"Hexo导出完成！共 {count} 篇到 {output_dir}", "success")

    @staticmethod
    async def _download_file(client: httpx.AsyncClient, url: str, save_path: str) -> bool:
        try:
            resp = await client.get(url, timeout=60.0, follow_redirects=True)
            if resp.status_code == 200 and len(resp.content) > 0:
                with open(save_path, "wb") as f:
                    f.write(resp.content)
                return True
            return False
        except Exception:
            return False

    @staticmethod
    def _image_to_data_uri(image_data: bytes, ext: str = ".jpg") -> str:
        """将图片字节数据转换为 Base64 Data URI，可直接嵌入 Markdown。"""
        mime_map = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".gif": "image/gif",
            ".webp": "image/webp",
            ".bmp": "image/bmp",
            ".svg": "image/svg+xml",
        }
        mime = mime_map.get(ext.lower(), "image/jpeg")
        b64 = base64.b64encode(image_data).decode("ascii")
        return f"data:{mime};base64,{b64}"

    @staticmethod
    async def _download_as_data_uri(client: httpx.AsyncClient, url: str, ext: str = ".jpg") -> str:
        """下载图片并返回 Data URI，失败时返回空字符串。"""
        try:
            resp = await client.get(url, timeout=60.0, follow_redirects=True)
            if resp.status_code == 200 and len(resp.content) > 0:
                # 尝试从响应头获取更准确的 MIME 类型
                content_type = resp.headers.get("content-type", "")
                if "png" in content_type:
                    ext = ".png"
                elif "gif" in content_type:
                    ext = ".gif"
                elif "webp" in content_type:
                    ext = ".webp"
                return ExportService._image_to_data_uri(resp.content, ext)
            return ""
        except Exception:
            return ""

    @staticmethod
    def _build_hexo_post_content(item: Message, asset_map: dict) -> str:
        content = _clean_emoji(item.content or "")

        lines = []
        lines.append(content)
        lines.append("")

        if item.location:
            lines.append(f"📍 {item.location}")
            lines.append("")

        img_assets = asset_map.get("images", [])
        for local_name in img_assets:
            lines.append(f"![图片]({local_name})")
            lines.append("")

        vid_assets = asset_map.get("videos", [])
        for local_name in vid_assets:
            lines.append(f'<video controls style="max-width:100%;" preload="metadata">')
            lines.append(f'  <source src="{local_name}" type="video/mp4">')
            lines.append(f'  您的浏览器不支持视频播放')
            lines.append(f'</video>')
            lines.append("")

        for m in item.music:
            m_title = m.get("title", "未知")
            author = m.get("author", "")
            m_url = m.get("url", "")
            cover = m.get("cover", "")
            author_str = f" - {author}" if author else ""
            lines.append(f"🎵 **{m_title}**{author_str}")
            if m_url:
                lines.append(f'<audio controls style="max-width:100%;" preload="metadata">')
                lines.append(f'  <source src="{m_url}" type="audio/mpeg">')
                lines.append(f'</audio>')
            if cover:
                lines.append(f"![{m_title}封面]({cover})")
            lines.append("")

        if item.forward_content:
            lines.append("> **转发内容**")
            fwd = _clean_emoji(item.forward_content)
            for line in fwd.split("\n"):
                lines.append(f"> {line}")
            lines.append("")

        if item.comments:
            def _count_all(c):
                count = 1 if c.content else 0
                for child in c.children:
                    count += _count_all(child)
                return count

            def _render_comment(c, depth=0):
                rows = []
                if not c.content:
                    return rows
                c_author = c.user.username if c.user else "未知"
                c_time = c.time.strftime("%Y-%m-%d %H:%M") if isinstance(c.time, datetime) else ""
                reply_str = f" 回复 @{c.reply_to}" if c.reply_to else ""
                c_content = _clean_emoji(c.content)
                prefix = "  " * depth
                rows.append(f"{prefix}- **{c_author}**{reply_str} ({c_time})：{c_content}")
                for child in c.children:
                    rows.extend(_render_comment(child, depth + 1))
                return rows

            total = sum(_count_all(c) for c in item.comments)
            lines.append("---")
            lines.append("")
            lines.append(f"**💬 评论 ({total})**")
            lines.append("")
            for c in item.comments:
                lines.extend(_render_comment(c, 0))
            lines.append("")

        return "\n".join(lines)

    @staticmethod
    async def export_hexo_markdown_full(
        data: QzoneData,
        items: list,
        client: Optional[httpx.AsyncClient] = None,
        download_assets: bool = True,
    ):
        output_dir = os.path.join(data.save_path or os.getcwd(), "hexo_blog")
        try:
            os.makedirs(output_dir, exist_ok=True)
        except OSError as e:
            log(f"创建Hexo博客目录失败: {e}", "error")
            return

        own_client = client is None
        if own_client:
            client = httpx.AsyncClient(timeout=60.0, follow_redirects=True)

        count = 0
        img_ok = 0
        img_fail = 0
        vid_ok = 0
        vid_fail = 0

        try:
            for item in items:
                if not isinstance(item, Message):
                    continue

                time_str = item.time.strftime("%Y-%m-%d %H:%M:%S") if isinstance(item.time, datetime) else str(item.time)
                date_str = item.time.strftime("%Y-%m-%d") if isinstance(item.time, datetime) else str(item.time)[:10]

                content = _clean_emoji(item.content or "")
                title_text = _slugify(content[:50] if len(content) > 50 else content) or "说说"

                post_name = f"{date_str}-{title_text}"
                post_dir = os.path.join(output_dir, post_name)
                try:
                    os.makedirs(post_dir, exist_ok=True)
                except OSError as e:
                    log(f"创建文章目录失败 {post_name}: {e}", "error")
                    continue

                asset_map: dict[str, list[str]] = {"images": [], "videos": []}

                if download_assets:
                    for img_url in item.images:
                        if not img_url or "http" not in img_url:
                            continue
                        ext = ".jpg"
                        if ".png" in img_url.lower():
                            ext = ".png"
                        elif ".gif" in img_url.lower():
                            ext = ".gif"
                        elif ".webp" in img_url.lower():
                            ext = ".webp"
                        data_uri = await ExportService._download_as_data_uri(client, img_url, ext)
                        if data_uri:
                            asset_map["images"].append(data_uri)
                            img_ok += 1
                        else:
                            asset_map["images"].append(img_url)
                            img_fail += 1

                    for vid_idx, vid_obj in enumerate(item.videos):
                        vid_url = vid_obj.url if hasattr(vid_obj, 'url') else str(vid_obj)
                        if not vid_url or "http" not in vid_url:
                            continue
                        ext = ".mp4"
                        if ".mov" in vid_url.lower():
                            ext = ".mov"
                        elif ".webm" in vid_url.lower():
                            ext = ".webm"
                        local_name = f"video_{vid_idx + 1}{ext}"
                        local_path = os.path.join(post_dir, local_name)
                        success = await ExportService._download_file(client, vid_url, local_path)
                        if success:
                            asset_map["videos"].append(local_name)
                            vid_ok += 1
                        else:
                            asset_map["videos"].append(vid_url)
                            vid_fail += 1
                else:
                    asset_map["images"] = list(item.images)
                    asset_map["videos"] = [v.url if isinstance(v, Video) else str(v) for v in item.videos]

                tags = ["生活记录"]
                categories = ["生活记录"]

                front_matter_lines = [
                    "---",
                    f'title: "{_escape_yaml_string(title_text)}"',
                    f"date: {time_str}",
                    f"tags:",
                ]
                for tag in tags:
                    front_matter_lines.append(f"  - {tag}")
                front_matter_lines.append("categories:")
                for cat in categories:
                    front_matter_lines.append(f"  - {cat}")
                if item.topic_id:
                    front_matter_lines.append(f"topic_id: {item.topic_id}")
                front_matter_lines.append("---")
                front_matter = "\n".join(front_matter_lines)

                body = ExportService._build_hexo_post_content(item, asset_map)

                md_content = front_matter + "\n\n" + body

                md_path = os.path.join(post_dir, "index.md")
                try:
                    with open(md_path, "w", encoding="utf-8") as f:
                        f.write(md_content)
                except OSError as e:
                    log(f"写入文章失败 {post_name}: {e}", "error")
                    continue

                count += 1
                if count % 10 == 0:
                    log(f"Hexo导出进度: {count}/{len(items)}", "info")

        finally:
            if own_client:
                await client.aclose()

        log(
            f"Hexo博客导出完成！共 {count} 篇 | "
            f"图片: {img_ok}内嵌成功/{img_fail}失败 | "
            f"视频: {vid_ok}下载成功/{vid_fail}失败 | "
            f"输出目录: {output_dir}",
            "success",
        )
