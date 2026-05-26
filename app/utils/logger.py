from __future__ import annotations

import logging
import os
import time
from typing import Optional

_logger = logging.getLogger("qzone")
_handler: Optional[logging.FileHandler] = None
_log_ref = None
_page_ref = None

_level_icons = {
    "info": "ℹ️",
    "success": "✅",
    "error": "❌",
    "warning": "⚠️",
    "debug": "🔍",
}


def setup_logger(save_dir: Optional[str] = None):
    global _handler
    _logger.setLevel(logging.DEBUG)
    if _handler:
        _logger.removeHandler(_handler)

    if save_dir:
        os.makedirs(save_dir, exist_ok=True)
        _handler = logging.FileHandler(
            os.path.join(save_dir, "log.txt"), encoding="utf-8"
        )
        _handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] - %(message)s"))
        _logger.addHandler(_handler)


def set_ui_refs(log_ref=None, page_ref=None):
    global _log_ref, _page_ref
    _log_ref = log_ref
    _page_ref = page_ref


def log(message: str, level: str = "info"):
    if not isinstance(message, str):
        message = str(message)
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    icon = _level_icons.get(level, "")
    display_msg = message
    if "\n" in display_msg:
        first_line = display_msg.split("\n")[0]
        display_msg = first_line + " (详情见日志文件)"

    try:
        if _log_ref is not None and _log_ref.current is not None:
            _log_ref.current.value = f"[{now}] {icon} {display_msg}"
            color_map = {"success": "green", "error": "red", "warning": "orange", "debug": "grey"}
            _log_ref.current.color = color_map.get(level, "blue")
            if _page_ref is not None:
                try:
                    _page_ref.update()
                except Exception:
                    pass
    except Exception:
        pass

    level_map = {
        "info": logging.INFO,
        "success": logging.INFO,
        "error": logging.ERROR,
        "warning": logging.WARNING,
        "debug": logging.DEBUG,
    }
    _logger.log(level_map.get(level, logging.INFO), message)

    if level in ("error", "warning"):
        for h in _logger.handlers:
            try:
                h.flush()
            except Exception:
                pass
