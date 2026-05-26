# GetQzoneHistory-GUI 打包为 EXE 并发布 GitHub Release 指南

## 项目概况

- **框架**: Flet 0.84.0 (基于 Flutter 的 Python GUI 框架)
- **入口**: `run.py`
- **版本**: 在 `app/config.py` 中定义 `VERSION = "2.0.0"`
- **图标**: `assets/icon.ico` (已有)

---

## 一、本地打包为 EXE

### 1.1 安装 PyInstaller

```bash
pip install pyinstaller
```

### 1.2 打包命令

Flet 官方推荐使用 `flet pack` 命令打包，它是对 PyInstaller 的封装，自动处理 Flet 依赖：

```bash
flet pack run.py --name GetQzoneHistory --icon assets/icon.ico --windowed
```

参数说明：
| 参数 | 说明 |
|---|---|
| `--name` | 输出的 exe 文件名 |
| `--icon` | 应用图标（.ico 格式） |
| `--windowed` | 隐藏控制台窗口（GUI 应用必须加） |

如果需要额外包含数据文件（如 assets 目录），添加：

```bash
flet pack run.py --name GetQzoneHistory --icon assets/icon.ico --windowed --add-data "assets;assets"
```

> **注意**: `--add-data` 的分隔符在 Windows 上是 `;`，在 Linux/macOS 上是 `:`。

### 1.3 使用 PyInstaller 直接打包（备选方案）

如果 `flet pack` 遇到问题，可以直接使用 PyInstaller：

```bash
pyinstaller --name GetQzoneHistory ^
  --onefile ^
  --windowed ^
  --icon assets/icon.ico ^
  --add-data "assets;assets" ^
  --hidden-import=flet ^
  --hidden-import=flet_core ^
  --hidden-import=flet_runtime ^
  run.py
```

参数说明：
| 参数 | 说明 |
|---|---|
| `--onefile` | 打包成单个 exe |
| `--windowed` | 不显示控制台 |
| `--hidden-import` | 显式包含可能被遗漏的模块 |

### 1.4 打包产物

打包完成后，在 `dist/` 目录下会生成 `GetQzoneHistory.exe`。

### 1.5 本地验证

1. 双击 `dist/GetQzoneHistory.exe` 确认能正常启动
2. 测试登录、获取数据、导出等核心功能
3. 检查图标是否正确显示

---

## 二、使用 GitHub Actions 自动打包（推荐）

手动打包只能生成当前操作系统的 exe。使用 GitHub Actions 可以实现跨平台自动构建。

### 2.1 创建 Workflow 文件

创建文件 `.github/workflows/build.yml`：

```yaml
name: Build and Release

on:
  push:
    tags:
      - 'v*'

jobs:
  build:
    strategy:
      matrix:
        include:
          - os: windows-latest
            artifact_name: GetQzoneHistory.exe
            asset_name: GetQzoneHistory-Windows-x64.exe
          - os: macos-latest
            artifact_name: GetQzoneHistory
            asset_name: GetQzoneHistory-macOS-x64
          - os: ubuntu-latest
            artifact_name: GetQzoneHistory
            asset_name: GetQzoneHistory-Linux-x64

    runs-on: ${{ matrix.os }}

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt
          pip install pyinstaller

      - name: Build with PyInstaller (Windows)
        if: runner.os == 'Windows'
        run: |
          pyinstaller --name GetQzoneHistory --onefile --windowed --icon assets/icon.ico --add-data "assets;assets" --hidden-import=flet --hidden-import=flet_core --hidden-import=flet_runtime run.py

      - name: Build with PyInstaller (macOS/Linux)
        if: runner.os != 'Windows'
        run: |
          pyinstaller --name GetQzoneHistory --onefile --windowed --icon assets/icon.ico --add-data "assets:assets" --hidden-import=flet --hidden-import=flet_core --hidden-import=flet_runtime run.py

      - name: Upload artifact
        uses: actions/upload-artifact@v4
        with:
          name: ${{ matrix.asset_name }}
          path: dist/${{ matrix.artifact_name }}

  release:
    needs: build
    runs-on: ubuntu-latest
    permissions:
      contents: write

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Download all artifacts
        uses: actions/download-artifact@v4
        with:
          path: artifacts/

      - name: Create Release
        uses: softprops/action-gh-release@v2
        with:
          files: artifacts/**/*
          generate_release_notes: true
          draft: false
          prerelease: false
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

### 2.2 触发自动构建

```bash
# 1. 提交所有代码
git add .
git commit -m "feat: add build workflow"
git push

# 2. 打标签触发构建
git tag v2.0.0
git push origin v2.0.0
```

推送标签后，GitHub Actions 会自动：
1. 在 Windows / macOS / Linux 三个平台分别构建
2. 创建 GitHub Release
3. 将三个平台的可执行文件上传到 Release

---

## 三、手动创建 GitHub Release

如果不使用 CI/CD，也可以手动操作：

### 3.1 打包

在 Windows 机器上执行 1.2 节的打包命令，得到 `dist/GetQzoneHistory.exe`。

### 3.2 创建 Release

1. 打开 GitHub 仓库页面
2. 点击右侧 **Releases** → **Create a new release**
3. 点击 **Choose a tag**，输入新标签如 `v2.0.0`，选择 **Create new tag**
4. 填写 Release 标题，如 `GetQzoneHistory v2.0.0`
5. 填写 Release 说明（changelog / 更新内容）
6. 在 **Attach binaries** 区域拖入 `GetQzoneHistory.exe`
7. 点击 **Publish release**

### 3.3 使用 GitHub CLI（备选）

```bash
# 安装 GitHub CLI: https://cli.github.com/
gh auth login
gh release create v2.0.0 dist/GetQzoneHistory.exe --title "GetQzoneHistory v2.0.0" --notes "发布说明内容"
```

---

## 四、注意事项

### 4.1 Flet 打包特殊说明

Flet 应用在打包时需要注意：
- Flet 运行时会下载 Flutter 引擎，首次打包可能需要联网
- `--onefile` 模式下启动速度会比 `--onedir` 慢（需要先解压临时文件）
- 如果遇到 `--onefile` 启动过慢，可改用 `--onedir` 模式，然后压缩整个目录发布

### 4.2 杀毒软件误报

PyInstaller 打包的 exe 常被杀毒软件误报为病毒，解决方案：
- **代码签名**：购买代码签名证书对 exe 签名（费用较高）
- **提交白名单**：向主流杀软厂商提交误报申请
- **在 Release 说明中提醒用户**：告知可能误报，建议添加信任

### 4.3 版本号管理

当前版本号硬编码在 `app/config.py` 中：
```python
VERSION = "2.0.0"
```

发布新版本时，记得同步修改此值。

### 4.4 .gitignore 补充

当前 `.gitignore` 已包含 `*.spec`、`build/`、`dist/`，无需额外修改。

### 4.5 文件体积优化

- Flet + PyInstaller 打包后 exe 体积通常在 30-50 MB
- 如需减小体积，可考虑使用 UPX 压缩：`pip install pyinstaller[encryption]` 并添加 `--upx-dir` 参数
- 下载 UPX: https://upx.github.io/

---

## 五、完整操作流程总结

```
1. 修改 app/config.py 中的 VERSION
2. git add . && git commit -m "release: v2.0.0"
3. git tag v2.0.0
4. git push && git push origin v2.0.0
5. 等待 GitHub Actions 构建完成（自动方式）
   或
   本地打包后手动创建 Release（手动方式）
6. 在 Release 页面确认产物已上传
```
