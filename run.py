import os
import sys
import traceback

from app.main import main
from app.utils.logger import setup_logger

if __name__ == "__main__":
    try:
        log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
        setup_logger(log_dir)
    except Exception as e:
        print(f"日志系统初始化失败: {e}", file=sys.stderr)

    try:
        import flet as ft
        ft.run(main)
    except Exception as e:
        print(f"程序启动失败: {e}", file=sys.stderr)
        traceback.print_exc()
        sys.exit(1)
