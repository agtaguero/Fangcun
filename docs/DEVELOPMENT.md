# 方寸桌面版开发指南

本文命令从仓库根目录执行，使用 Bash。日常开发可直接运行 Python 服务，修改网页资源后刷新即可。构建 AppImage 和客户包请参阅[构建指南](BUILD.md)。

## 1. 准备本机环境

建议使用 Linux x86_64、Python 3.12 和当前版本的 Chromium。启动脚本支持 Python 3.10 及以上。以 Debian 或 Ubuntu 为例，以下命令安装系统组件，并为两个应用创建共用的 Python 环境。

```bash
sudo apt-get update
sudo apt-get install python3 python3-venv ffmpeg tesseract-ocr fonts-dejavu-core fonts-noto-cjk
python3 -m venv office/.venv
source office/.venv/bin/activate
python -m pip install -r office/requirements-test.txt
python -m pip check
```

保留 `office/`、`privacy/` 的同级布局。桌面测试依赖包含运行所需的库和 HTTP 接口测试用的 httpx。音视频功能调用 FFmpeg 和 ffprobe，OCR 调用 Tesseract。仓库附带[简中与英文识别数据](../office/tessdata/README.md)。

### 启动开发服务

使用本机专用目录隔离测试规则与日常工作站数据。需要复现重启后的队列时，保持同一个绝对路径。

```bash
export FANGCUN_HOME="$HOME/.local/share/fangcun-dev"
export PORT=3100
bash office/run.sh
```

打开[工具箱](http://127.0.0.1:3100/)、[工作站](http://127.0.0.1:3100/station)或[脱敏页](http://127.0.0.1:3100/privacy/)。按 Ctrl+C 停止服务。脚本默认端口为 3000，端口冲突时可调整 `PORT`。同一工作站目录一次只能由一个服务调度。不要将本机服务转发到公网。

### 离线安装 Python 依赖

在与目标机架构、Python 版本及系统库兼容的联网 Linux 电脑上预先下载依赖。将下载目录随源码复制到离线机，在已激活的虚拟环境中执行第二条命令。

```bash
python -m pip download --only-binary=:all: -r office/requirements-test.txt -d "$HOME/fangcun-wheels"
python -m pip install --no-index --find-links "$HOME/fangcun-wheels" -r office/requirements-test.txt
```

以上仅处理 Python 包。系统程序、字体和可选浏览器需单独准备。若只需离线使用，可下载[完整客户包](https://github.com/agtaguero/Fangcun/releases/download/v2.0.0/Fangcun-2.0.0-customer.zip)。

## 2. 沿一次对账请求阅读代码

| 阶段 | 入口 | 重点 |
| --- | --- | --- |
| 选择工具 | [static/app.js](../office/static/app.js) · [app.py](../office/app.py) | 界面读取 `GET /api/tools`，从描述生成字段，提交文件和步骤到 `POST /api/run` |
| 校验与处理 | [engine.py](../office/engine.py) · [plugins/sheet.py](../office/plugins/sheet.py) | `execute` 校验首步并启动子进程，`transform` 逐步执行插件。单一结果直接返回，多份结果合并为 ZIP |
| 通过终端复用 | [cli.py](../office/cli.py) | 读取单工具参数或导出的工作流 JSON，复用同一引擎，拒绝覆盖已有结果 |
| 通过工作站复用 | [workspace_api.py](../office/workspace_api.py) · [station.py](../office/station.py) | 服务启动时接入本机队列，规则匹配与文件检查分别见 [station_rules.py](../office/station_rules.py) 和 [station_files.py](../office/station_files.py) |
| 单独处理敏感信息 | [privacy/app.py](../privacy/app.py) · [worker.py](../privacy/worker.py) | 桌面版将子应用挂载到 `/privacy`，脱敏请求使用自身的校验、资源上限与处理子进程 |

可在第二个终端直接运行样例，无需启动 Web 服务。命令行文件路径相对于当前目录解析。

```bash
bash office/run.sh cli --info sheet_reconcile
out="$(mktemp -d)"
bash office/run.sh cli --tool sheet_reconcile \
  --options '{"left_amount":"金额","trace":true}' \
  -o "$out" office/static/examples/a.csv office/static/examples/b.csv
bash office/run.sh cli --flow office/docs/bind.json \
  -o "$out" office/static/examples/bill.png office/static/examples/bill2.png
```

第一条处理命令应生成含「异常定位」的 Excel，概览中有 4 组差异，总差额为 81.00 元。第二条依次执行扫描增强与图片转 PDF。完整参数和边界见[对账说明](../office/docs/sheet.md)。

## 3. 扩展工具

1. 选择 [plugins](../office/plugins) 下的模块，在 `TOOLS` 中添加唯一 ID、分组、输入格式、文件数量和字段定义。ID 的第一个下划线之前是处理模块名。若新增模块，还需在 `engine.PLUGINS` 注册。界面分组可以与模块名不同，例如 `receipt_ledger` 在图片分类展示。
2. 在模块的 `run` 中处理输入，只在传入的输出目录创建结果文件，返回互不重复的路径列表。用 `ValueError` 提供可操作的错误提示。不要将原始敏感文本写入异常信息。
3. 在 [samples.json](../office/static/samples.json) 关联可公开的虚构样例与必要参数。新增预设时更新 [flows.json](../office/static/flows.json)。工作流限 1 至 6 步，每一步接收上一步的全部输出，需核对相邻步骤允许的格式、文件数量和大小。
4. 在 [office/tests](../office/tests) 验证具体输出、无效参数、边界值和原文件不变。涉及隐私处理时，同时检查[脱敏测试](../privacy/tests)及两种启动方式。打包版使用生成的工具清单，扩展后需重新构建才能在成品中看到变更。

## 4. 运行测试

在仓库根目录激活环境。第一组命令适合定位问题，末行可一次运行与 CI 相同的完整测试脚本。

```bash
source office/.venv/bin/activate
export TESSDATA_PREFIX="$PWD/office/tessdata"
(cd office && python -B -m unittest tests.test_sheet tests.test_station -v)
(cd privacy && python -B -m unittest tests.test_privacy -v)
bash .github/scripts/test.sh
```

[测试脚本](../.github/scripts/test.sh)校验语言数据及系统命令，分别运行桌面版、脱敏版测试，再执行全部示例。v2.0.0 的示例自检预期为 `55/55`，包括 47 个工具、6 条预设、订单配对和隐私处理。大部分示例只检查成功与非空输出，业务结果仍需单元测试验证。

### 可选浏览器回归

保持上文的 3100 端口开发服务运行。在第二个终端激活同一环境，安装 Playwright，并确认系统已安装 Chromium。

```bash
source office/.venv/bin/activate
python -m pip install playwright
export CHROMIUM="$(command -v chromium)"
export PORT=3100
(cd office && python tests/browser_workspace.py)
(cd office && ALL_SAMPLES=1 python tests/browser_smoke.py)
(cd office && python tests/browser_station.py)
python privacy/tests/browser.py "http://127.0.0.1:$PORT/privacy/"
```

前两项测试使用实际服务，工作站界面测试模拟接口。脱敏测试不传地址时会自启动独立服务。成品重启、真实队列和桌面集成另由[打包验收脚本](../office/packaging/README.md)覆盖。

## 5. 提交与版本维护

从 `main` 创建主题分支，按独立变更提交，附上复现方法、测试结果和必要的模拟截图。不要提交虚拟环境、下载缓存、私钥、真实文件、数据库或日志。变更影响使用方式时同步更新[使用手册](../office/README.md)、[更新日志](../CHANGELOG.md)和[路线图](ROADMAP.md)。

[Desktop CI](https://github.com/agtaguero/Fangcun/actions/workflows/ci.yml) 运行测试并归档已提交的源码。正式发布前核对 [VERSION](../office/version.py)、桌面入口、文档、下载链接及 `v主版本.次版本.修订号` 标签。构建产物、第三方组件与离线验收见[构建指南](BUILD.md)。
