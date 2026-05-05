from __future__ import annotations

import json
import os
import re
from datetime import datetime
from typing import Optional

from openpyxl import Workbook

from app.models import Message, QzoneData, User
from app.utils.logger import log


class ExportService:
    @staticmethod
    def _get_save_path(data: QzoneData, title: str, ext: str) -> str:
        uin = data.now_login_user.uin if data.now_login_user else "unknown"
        return os.path.join(data.save_path or os.getcwd(), f"{uin}_{title}_data.{ext}")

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
                lines.append(f"- 内容: {item.content}")
                for img in item.images:
                    lines.append(f"- 图片: ![]({img})")
                for c in item.comments:
                    if c.content:
                        lines.append(f"- 评论: {c.content}")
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
            f'<title>{title}</title>',
            '<style>body{font-family:Arial,sans-serif;background:#f4f4f4;display:flex;justify-content:center;padding:20px}',
            '.container{display:flex;flex-direction:column;gap:20px;width:60%}',
            '.card{background:#fff;border-radius:10px;box-shadow:0 4px 10px rgba(0,0,0,.1);overflow:hidden;padding:15px}',
            '.header{display:flex;align-items:center;gap:15px}',
            '.avatar{width:50px;height:50px;border-radius:50%}',
            '.nickname{font-weight:bold;color:#333}.time{font-size:12px;color:#777}',
            '.content{color:#555;margin:10px 0}.img{max-width:100%;border-radius:8px}',
            '.comment{border-top:1px solid #eee;padding-top:10px;color:#777;font-size:14px}',
            '.card:hover{transform:translateY(-3px);transition:transform .2s}</style></head>',
            '<body><div class="container">',
        ]

        for item in items:
            if not isinstance(item, Message):
                continue
            avatar = item.user.avatar_url if item.user else ""
            nickname = item.user.username if item.user else "未知"
            time_str = str(item.time) if item.time else ""
            content = item.content or ""

            img_html = ""
            for img_url in item.images:
                img_html += f'<img src="{img_url}" class="img" alt="图片">'

            comment_html = ""
            for c in item.comments:
                if c.content:
                    comment_html += f'<div class="comment">{c.content}</div>'

            html_parts.append(
                f'<div class="card"><div class="header">'
                f'<img src="{avatar}" class="avatar">'
                f'<div><div class="nickname">{nickname}</div><div class="time">{time_str}</div></div>'
                f'</div><div class="content">{content}</div>'
                f'{img_html}{comment_html}</div>'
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
    def export_hexo_markdown(data: QzoneData, items: list):
        output_dir = os.path.join(os.getcwd(), "hexo_posts")
        os.makedirs(output_dir, exist_ok=True)
        count = 0
        for idx, item in enumerate(items):
            if not isinstance(item, Message):
                continue
            time_str = item.time.strftime("%Y-%m-%d %H:%M:%S") if isinstance(item.time, datetime) else str(item.time)
            date_str = item.time.strftime("%Y-%m-%d") if isinstance(item.time, datetime) else str(item.time)[:10]
            content = item.content or ""
            title_text = content[:50] + "..." if len(content) > 50 else content
            title_text = title_text.replace('"', "'").replace("\n", " ")

            hexo = f'---\ntitle: "{title_text}"\ndate: {time_str}\ntags: [QQ空间, 说说]\ncategories: [生活记录]\n---\n\n'
            hexo += f"**发布者**: {item.user.username if item.user else '未知'}\n**时间**: {time_str}\n\n{content}\n\n"
            for img_url in item.images:
                hexo += f"![图片]({img_url})\n\n"
            for c in item.comments:
                if c.content:
                    hexo += f"> **评论**: {c.content}\n\n"

            safe_name = re.sub(r'[<>:"/\\|?*]', '_', f"qzone_post_{idx}_{date_str}")
            with open(os.path.join(output_dir, f"{safe_name}.md"), "w", encoding="utf-8") as f:
                f.write(hexo)
            count += 1

        log(f"Hexo导出完成！共 {count} 篇到 {output_dir}", "success")
