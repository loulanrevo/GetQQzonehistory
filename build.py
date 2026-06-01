import os
import sys
import shutil
import subprocess


def clean_build():
    """清理构建产物"""
    dirs_to_remove = ["build", "dist"]
    for d in dirs_to_remove:
        if os.path.exists(d):
            shutil.rmtree(d)
            print(f"已清理: {d}")


def get_hidden_imports():
    """收集所有需要显式声明的隐式导入"""
    return [
        "app.api.auth",
        "app.api.crypto",
        "app.api.qzone",
        "app.services.data_manager",
        "app.services.data_store",
        "app.services.detail_downloader",
        "app.services.exporter",
        "app.services.incremental_downloader",
        "app.ui.app",
        "app.ui.theme",
        "app.ui.components.paginated_list",
        "app.ui.components.image_viewer",
        "app.ui.pages.dashboard",
        "app.ui.pages.detail_download",
        "app.ui.pages.friends",
        "app.ui.pages.local_files",
        "app.ui.pages.login",
        "app.ui.pages.messages",
        "app.ui.pages.pictures",
        "app.ui.pages.settings",
        "app.ui.pages.welcome",
        "app.utils.clipboard",
        "app.utils.file_utils",
        "app.utils.image_cache",
        "app.utils.logger",
        "app.models",
        "app.config",
        "httpx",
        "openpyxl",
        "flet",
    ]


def get_datas():
    """收集需要打包的数据文件"""
    datas = []
    assets_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
    if os.path.exists(assets_dir):
        datas.append((assets_dir, "assets"))
    return datas


def build():
    """执行 PyInstaller 打包"""
    clean_build()

    hidden_imports = get_hidden_imports()
    datas = get_datas()

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name=QzoneHistory",
        "--onefile",
        "--windowed",
        "--icon=assets/icon.ico",
        "--clean",
        "--noconfirm",
    ]

    for imp in hidden_imports:
        cmd.extend(["--hidden-import", imp])

    for src, dst in datas:
        cmd.extend(["--add-data", f"{src}{os.pathsep}{dst}"])

    cmd.append("run.py")

    print("执行命令:")
    print(" ".join(cmd))
    print()

    result = subprocess.run(cmd, shell=False)
    if result.returncode != 0:
        print("打包失败！")
        sys.exit(1)

    print("打包成功！输出目录: dist/")


if __name__ == "__main__":
    build()
