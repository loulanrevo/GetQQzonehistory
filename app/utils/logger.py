from __future__ import annotations

import logging
import os
import sys
import time
import traceback
from datetime import datetime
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

_level_names = {
    "info": "INFO",
    "success": "SUCCESS",
    "error": "ERROR",
    "warning": "WARN",
    "debug": "DEBUG",
}


def setup_logger(save_dir: Optional[str] = None):
    global _handler
    _logger.setLevel(logging.DEBUG)
    # 清除已有处理器避免重复
    for h in list(_logger.handlers):
        _logger.removeHandler(h)

    # 控制台处理器 - 使用结构化格式
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)
    console_handler.setFormatter(logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))
    _logger.addHandler(console_handler)

    if save_dir:
        os.makedirs(save_dir, exist_ok=True)
        _handler = logging.FileHandler(
            os.path.join(save_dir, "log.txt"), encoding="utf-8"
        )
        _handler.setFormatter(logging.Formatter(
            "[%(asctime)s] [%(levelname)s] [%(name)s] - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        ))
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


def log_section(title: str):
    """输出章节分隔线，用于区分不同业务阶段"""
    separator = "=" * 50
    log(f"{separator}", "info")
    log(f"【{title}】", "info")
    log(f"{separator}", "info")


def log_step(step_name: str, detail: str = ""):
    """记录业务步骤"""
    if detail:
        log(f"[步骤] {step_name} | {detail}", "info")
    else:
        log(f"[步骤] {step_name}", "info")


def log_api_request(api_name: str, params: dict = None, status: str = "请求中"):
    """记录API请求日志"""
    params_str = ""
    if params:
        # 过滤敏感信息
        safe_params = {k: v for k, v in params.items() if k not in ("skey", "p_skey", "pt4_token", "g_tk")}
        params_str = f" | 参数: {safe_params}"
    log(f"[API] {api_name} | 状态: {status}{params_str}", "debug")


def log_api_response(api_name: str, status_code: int = None, data_summary: str = ""):
    """记录API响应日志"""
    status_str = f"状态码: {status_code}" if status_code is not None else ""
    summary_str = f" | 摘要: {data_summary}" if data_summary else ""
    log(f"[API响应] {api_name} | {status_str}{summary_str}", "debug")


def log_error_with_trace(error_msg: str, exception: Exception = None):
    """记录错误并附带堆栈跟踪"""
    log(f"[错误] {error_msg}", "error")
    if exception:
        tb_str = traceback.format_exception(type(exception), exception, exception.__traceback__)
        log(f"[堆栈跟踪]\n{''.join(tb_str)}", "error")
    else:
        tb_str = traceback.format_exc()
        if tb_str and tb_str != "NoneType: None\n":
            log(f"[堆栈跟踪]\n{tb_str}", "error")


def log_data_stats(**kwargs):
    """记录数据统计信息"""
    stats_str = " | ".join([f"{k}={v}" for k, v in kwargs.items()])
    log(f"[统计] {stats_str}", "info")


def log_progress(current: int, total: int, operation: str = "处理中"):
    """记录进度信息"""
    percentage = (current / total * 100) if total > 0 else 0
    log(f"[进度] {operation}: {current}/{total} ({percentage:.1f}%)", "info")


def log_report():
    """输出运行报告摘要"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log(f"", "info")
    log(f"{'='*50}", "info")
    log(f"【运行报告】生成时间: {now}", "info")
    log(f"{'='*50}", "info")
