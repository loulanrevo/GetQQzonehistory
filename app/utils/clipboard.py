from __future__ import annotations

import subprocess
import sys


def copy_to_clipboard(text: str):
    if not text:
        return
    try:
        if sys.platform == "win32":
            # Windows clip.exe 需要 \r\n 换行，且使用 utf-16-le 编码
            processed = text.replace("\n", "\r\n")
            subprocess.run(["clip"], input=processed.encode("utf-16-le"), check=True)
        elif sys.platform == "darwin":
            subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)
        else:
            # 优先尝试 xclip，失败则尝试 xsel
            try:
                subprocess.run(["xclip", "-selection", "clipboard"], input=text.encode("utf-8"), check=True)
            except FileNotFoundError:
                subprocess.run(["xsel", "--clipboard", "--input"], input=text.encode("utf-8"), check=True)
    except Exception:
        pass
