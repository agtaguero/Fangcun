# 方寸办公工具箱 1.1.0

在运行服务的 Linux 电脑上批量处理文件。提供中文浏览器界面和命令行，内置 46 个工具、5 条工作流与模拟数据。无需注册或模型 API。网页不依赖外部 CDN。

![工具箱桌面截图](docs/desktop.png)

[手机布局](docs/mobile.png) · [两表对账设置](docs/reconcile.png) · [下载模拟结果](docs/两表对账.xlsx)

## AppImage 版

已下载成品时无需安装 Python 等软件包。将压缩包完整解压，允许执行 AppImage 文件并双击。程序会调用系统默认浏览器打开本机界面。默认使用 3000 端口，遇到冲突会自动换端口。重复启动将打开现有实例。退出时点击「关于与退出」→「退出方寸」。

```bash
chmod +x Fangcun-1.1.0-x86_64.AppImage
./Fangcun-1.1.0-x86_64.AppImage
```

支持 Linux x86_64 桌面和常用浏览器。缺少 FUSE 时会自动切换到临时解压模式，无需安装挂载工具。支持 `--self-test`、`--install-desktop`、`--no-browser` 和 `cli --list`，见 [运行与构建说明](packaging/README.md)。成品内置简中、英文 OCR 数据、中文水印字体及音视频组件。源码压缩包不重复内嵌成品和外部库。

新版本支持预览表头与数据、点选列名、分开选择左右工作表、按手续费和容差核对、追溯到原始行，并可在下载前查看结果。输入和输出中的表格预览上限为 20 MiB，超出后可直接处理下载。详见 [表格增强说明](docs/sheet.md) 和 [含异常定位的示例](sales/方寸办公-两表对账样例.xlsx)。

![对账输出预览](docs/result.png)

## 源码版安装与启动

已在 Debian 13、Python 3.12、FFmpeg 7.1 和 Tesseract 5 的 x86_64 环境验证。推荐 Python 3.12 和当前版本的 Chromium 或 Firefox。启动脚本支持 Python 3.10 及以上。以下操作在 `office` 目录内执行。

```bash
# Debian 或 Ubuntu。如果已安装所需软件，可跳过这一行。
sudo apt-get install python3 python3-venv ffmpeg tesseract-ocr fonts-noto-cjk
bash run.sh
```

浏览器打开 [http://127.0.0.1:3000](http://127.0.0.1:3000)。Ctrl+C 停止。端口冲突可用 `PORT=3100 bash run.sh`。根目录联合启动器的端口变量另见套件说明。

- 若环境未提供核心依赖，脚本首次会在本目录新建 `.venv` 并从 Python 包索引安装。要明确指定 Python 环境，可用 `python3.12 -m venv .venv` 后运行 `.venv/bin/python -m pip install -r requirements.txt`。
- FFmpeg 及 ffprobe 仅用于音视频。需要常用编解码器，例如 libx264 与 libmp3lame。优先使用 FFmpeg 7 或以上。旧版 cache/pipe 兼容路径在 7.1 上模拟验证过。
- Tesseract 仅用于 OCR。附带 Apache 2.0 简体中文和英文语言数据，启动脚本在系统无简体数据时启用。繁体中文可安装 `tesseract-ocr-chi-tra` 和 `tesseract-ocr-chi-sim`，或把 `TESSDATA_PREFIX` 指向含目标语言与英文模型的目录。中文水印需中文字体。
- 可选桌面入口需要 xdg-utils。在图形桌面上用 `bash desktop.sh` 启动并打开浏览器。执行 `bash install-desktop.sh` 可在当前用户应用菜单创建入口，脚本会打印菜单文件位置。移动项目后重新安装，卸载时删除该菜单文件即可。

## 先用一份模拟账单

1. 点击「两表对账」与「载入示例文件」，左表和右表按当前文件顺序排列。点击箭头可以调整。
2. 两边都用首列匹配，请核实自动匹配的订单号和金额列。同名的右表金额列允许留空。真实账单中，如果两边金额列都留空，工具只核对笔数。
3. 点击「开始处理」并下载结果。示例共 8 个订单号，4 个需人工核对。A002 差 10 元，A003 的两笔记录合计和右表一致但笔数不同，A006 仅左表有 120 元，A008 仅右表有 49 元。按左减右，826.20 − 745.20 = 81.00 元。该差额不等于损失。
4. 点击「返回设置」和「保存工作流」。以后只需换文件。客户文件请先脱敏，统一币种、账期、手续费和退款口径，再核对差异。

## 工具目录

| 类型 | 数量 | 功能 |
| --- | ---: | --- |
| Excel 与表格 | 10 | 两表对账、合并、拆分、去重、筛选、CSV 与 XLSX 转换、分组汇总、匹配补列、列重排、文本清理 |
| PDF 与文档 | 10 | PDF 合并、拆分、重排、旋转、压缩、转图片、文字提取、转 Word，以及 DOCX 批量替换和图片提取 |
| 图片与 OCR | 10 | 文字识别、缩放、压缩、转换、水印、裁剪、旋转翻转、长图拼接、图片转 PDF、扫描增强 |
| 文件与文本 | 8 | 重命名、SHA-256 清单、内容去重、分类归档、ZIP 打包、合并文本、文本替换、行清理 |
| 音频与视频 | 8 | 转码压缩、提取音频、剪辑、GIF、字幕提取、截图、静音、变速 |

每个工具都有示例。首页选择分类可看完整工具集，按 `/` 搜索，按回车打开首个结果。星标、最近使用的工具 ID 和自己保存的工作流参数保存在浏览器当前站点的本地存储中。不要把口令和机密文本放进工作流。更换浏览器、域名或端口前请导出 JSON。

## 工作流与命令行

内置扫描件装订、商品图片批处理、订单汇总去重、扫描版 PDF 识别、会议纪要合并整理。每条最多 6 步，每步把全部输出文件交给下一步，只有最后一步的成品会被下载，多文件自动打包。自行组合时需核对相邻步骤的类型与数量。例如 PDF 转图片最多渲染 100 页，下一步 OCR 只接受 15 张，请先缩小页码范围。

```bash
bash run.sh cli --list
bash run.sh cli --info sheet_reconcile
bash run.sh cli --tool sheet_reconcile --options '{"left_amount":"金额"}' -o results/对账 static/examples/a.csv static/examples/b.csv
bash run.sh cli --flow docs/bind.json -o results/装订 static/examples/bill.png static/examples/bill2.png
```

命令行也接受从「工作流」页面导出的 JSON。输出目录默认是当前工作目录下的 results。重跑时指定新目录，已有同名结果会被拒绝覆盖。

## 处理边界

- 服务仅绑定本机 127.0.0.1。传入文件会在运行此服务的电脑上临时落盘，响应发送完毕后清理，异常断电可能留下系统临时文件。未提供账号或多租户隔离，不要把该服务开放到公网或提交不受信任的文件。子进程资源限制无法提供完整安全沙箱。
- 单次最多 100 个文件、输入合计 200 MiB、每步结果合计 500 MiB、整条流程 5 分钟。网页最多两个并发任务。处理中可能同时保留多步中间文件，建议预留 4 GB 临时空间。不同工具有更低的具体上限。
- XLSX 读取指定工作表或首张表，首个非空行为唯一列名。公式使用已保存的计算结果，未计算时请先在表格软件里重算保存。导出以数据为主，不还原原格式、宏与图表。重要的长编号和前导零请使用文本列。
- PDF 转 Word 只提取文字层，扫描件先转图片再做 OCR。图片处理接受静态 JPEG、PNG、WebP、BMP、TIFF，单图不超过 2500 万像素。OCR 受字体、排版和图像质量影响，务必复核金额、日期和编号。
- 提取字幕仅支持可切换的内嵌文字轨道。视频上的固定字幕、图片字幕和语音听写不在此功能范围。
- 只处理用户选中的文件，所有重命名、归档和去重都输出副本。文件名清理、文本替换、格式转换及重新编码可能改变元数据。正式交付前请抽查结果。

## 测试与扩展

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
bash run.sh test
bash run.sh smoke
```

单元与接口测试位于 tests。`smoke` 实际执行全部 46 个示例和 5 条工作流，需要 FFmpeg、Tesseract、中文字体。可选浏览器回归需要在另一终端启动服务，安装 Playwright Python 包及 Chromium 后执行 `ALL_SAMPLES=1 .venv/bin/python tests/browser_smoke.py`。可用 CHROMIUM 指定浏览器可执行路径。

`app.py` 负责本机 Web 入口，`cli.py` 处理命令行，`engine.py` 管理参数校验、文件边界、独立工作进程和输出。扩展现有分类时在 `plugins/` 对应模块的 TOOLS 加入描述和字段，在 run 中实现处理并返回新生成文件的路径列表。在 `static/samples.json` 配置示例并添加回归测试。
