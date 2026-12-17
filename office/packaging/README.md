# 重建方寸 Linux AppImage

目标为 x86_64 的 Linux 桌面。交付镜像是带 SquashFS 的 Type 2 AppImage。启动器通过系统默认浏览器展示本机 UI，无需系统 Python、Node、FFmpeg、Tesseract 或用户账号。普通双击仅启动服务，安装应用菜单是独立的可选操作。

## 依赖与构建

参考构建环境为 Debian 13、Python 3.12、Bash、curl、GNU 构建工具、desktop-file-utils、fonts-noto-cjk。具体静态程序的工具链见 [音视频](media/README.md) 和 [OCR](ocr/README.md)。所有路径示例从 office 源码目录运行。构建过程不会操作桌面菜单。

```bash
set -eu
stage="$(mktemp -d)"
python3.12 -m venv "$stage/venv"
"$stage/venv/bin/python" -m pip download --only-binary=:all: --require-hashes -r packaging/linux-x86_64.lock -d "$stage/wheels"
(cd packaging/media && bash fetch.sh && bash build.sh "$stage/media")
bash packaging/ocr/build.sh "$stage/ocr"
"$stage/venv/bin/python" packaging/build_appimage.py --download \\
  --cache "$stage/cache" --wheels "$stage/wheels" \\
  --media "$stage/media" --ocr "$stage/ocr" --output "$stage/release"
```

- `inputs.tsv` 的三列依次为本地文件名、SHA-256 和上游 HTTPS 地址。脚本从已核对摘要的 appimagetool 中提取 mksquashfs 4.6.1。持续发布的工具地址可能滚动更新，摘要不符时需使用已归档的同一构建工具，或自行审查新版本后调整哈希。不要跳过校验。源代码归档与运行时兼容版本见同一清单。
- `runtime-libraries.sha256` 固定了两个静态辅助程序所用的压缩库等依赖树。下载器按各上游 build.sh 内的提交号获取。缓存齐全后可去掉 `--download` 进行断网封装。内置 Python 3.12.16 仅保留应用所需的解释器、标准库和依赖。没有附带开发机虚拟环境、pip、用户数据库或密钥。
- 分发时一并提供 `THIRD-PARTY-NOTICES.txt` 和客户包内的 `sources` 目录。音视频命令行程序为单独的 GPL 程序。解压辅助工具也有独立许可。`uruntime` 的 MIT 授权不覆盖全部辅助程序。第三方组件的使用、复制、修改和再分发权由各自许可决定。重新构建、更换组件后请同时更新声明、对应源码和校验值。
- 当前包使用 Debian fonts-noto-cjk 的 NotoSansCJK-Regular.ttc，附上该包版权和 OFL 声明。音视频编解码相关专利授权需按销售地区及使用场景另行核对。此次没有绑定任何商户、支付平台、付费模型或代码签名身份。

## 验证

```bash
image="$stage/release/Fangcun-2.0.0-x86_64.AppImage"
"$image" --appimage-offset
"$image" --version
"$image" --self-test
"$image" cli --list
```

`--self-test` 使用内置数据，执行 47 个工具与 6 个预设工作流，校验成功及输出非空。另在临时目录跑通订单配对和隐私处理，共 55 项。功能语义另由项目的单元测试验证。具备 Playwright、Chromium、openpyxl 和 desktop-file-utils 的构建机还可运行 `python3 packaging/check_release.py "$image" --captures /tmp/fangcun-screens`。测试临时复制成品至含中文和空格的目录，用临时 XDG 用户目录检查菜单安装与移除、转交浏览器的地址、端口冲突和实例复用，再用真正的 Chromium 验证预览、工作簿下载、退出与清理。它不会打开用户的默认浏览器。

### AppImage 使用选项

| 命令行参数 | 作用 |
| --- | --- |
| 不传参数 | 尝试打开系统默认浏览器，端口 3000 被占用时自动换端口 |
| `--no-browser --port 0` | 只打印动态分配的本机地址，适合诊断 |
| `--install-desktop` / `--remove-desktop` | 为当前用户添加或移除菜单及图标，不修改系统目录 |
| `--appimage-extract-and-run` | 显式使用解压模式；运行时在无 FUSE 时也会自动回退 |
| `--licenses` | 输出内嵌的第三方声明 |
| `--station` / `--privacy` | 直接进入自动化工作站或隐私脱敏界面 |
| `cli --info sheet_reconcile` | 查看指定工具名称、字段及默认值 |
| `cli --flow 工作流.json -o 结果 文件1 文件2` | 在当前工作目录批处理，输出目录和输入路径由用户指定 |

另用 `python3 packaging/check_v2.py "$image"` 运行 2.0 整体验收。测试使用独立临时用户目录，验证队列、收件配对、去重、下载、归档、退出重启和隐私子进程。构建时请保留与 office 同级的 privacy 源码，本项目的单独压缩包已附带该目录。

本机服务只绑定 127.0.0.1，适用于信任当前电脑的单用户桌面。没有多用户访问控制。工作流参数和收藏属于浏览器站点数据，跨端口或换浏览器前请先导出 JSON。AppImage 本身不写入自身目录。

## 生成买家交付包与销售素材包

在上述构建完成后，更新 office/docs 中的 desktop.png、reconcile.png 和 result.png，并核对 sales 文件夹中的说明、样例和产品单页。再在 office 目录执行以下操作。

```bash
bash packaging/media/pack-source.sh packaging/media/distfiles "$stage/release"
"$stage/venv/bin/python" packaging/release.py --cache "$stage/cache" --output "$stage/release"
```

生成的 customer.zip 带有程序、快速开始、样品和对应的组件源码，解压后可在其根目录运行 `sha256sum -c SHA256SUMS`。sales.zip 供卖家使用。生成脚本会校验运行时源码摘要和 ZIP 完整性。重新发行前应在目标平台独立验证成品，核实版本号、文档、素材和所有第三方组件匹配，更新原始包的校验值。
