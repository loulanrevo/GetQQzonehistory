from __future__ import annotations

import logging
import os
import time
from typing import Optional

_logger = logging.getLogger("qzone")
_handler: Optional[logging.FileHandler] = None
_log_ref = None
_page_ref = None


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
        _handler.setFormatter(logging.Formatter("[%(asctime)s] - %(message)s"))
        _logger.addHandler(_handler)


def set_ui_refs(log_ref=None, page_ref=None):
    global _log_ref, _page_ref
    _log_ref = log_ref
    _page_ref = page_ref


def log(message: str, level: str = "info"):
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    if _log_ref is not None and _log_ref.current is not None:
        _log_ref.current.value = f"[{now}] - {message}"
        color_map = {"success": "green", "error": "red", "warning": "orange"}
        _log_ref.current.color = color_map.get(level, "blue")
        if _page_ref is not None:
            try:
                _page_ref.update()
            except Exception:
                pass

    level_map = {
        "info": logging.INFO,
        "success": logging.INFO,
        "error": logging.ERROR,
        "warning": logging.WARNING,
    }
    _logger.log(level_map.get(level, logging.INFO), message)
