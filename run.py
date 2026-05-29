import os

from app.main import main
from app.utils.logger import setup_logger

if __name__ == "__main__":
    # 初始化日志系统，日志文件保存在程序运行目录
    log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
    setup_logger(log_dir)

    import flet as ft
    ft.run(main)
