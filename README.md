<p align="center">
  <img src="office/static/logo.svg" width="76" height="76" alt="方寸办公图标">
</p>

<h1 align="center">方寸办公 · Fangcun</h1>

<p align="center">把订单和结算表放进收件目录，在自己的 Linux 电脑上生成可逐行复核的 Excel 报告。</p>

<p align="center">
  <a href="https://github.com/agtaguero/Fangcun/releases/latest"><img src="https://img.shields.io/github/v/release/agtaguero/Fangcun?label=Release&amp;color=5b47e7" alt="最新正式版"></a>
  <a href="https://github.com/agtaguero/Fangcun/actions/workflows/ci.yml"><img src="https://github.com/agtaguero/Fangcun/actions/workflows/ci.yml/badge.svg" alt="持续集成"></a>
  <img src="https://img.shields.io/badge/Linux-x86__64-34415e?logo=linux&amp;logoColor=white" alt="Linux x86_64">
</p>

<p align="center">
  <strong><a href="https://github.com/agtaguero/Fangcun/releases/download/v2.0.0/Fangcun-2.0.0-customer.zip">下载完整客户包</a></strong>
  · <a href="https://github.com/agtaguero/Fangcun/releases">全部版本</a>
  · <a href="office/README.md">使用手册</a>
  · <a href="CHANGELOG.md">更新日志</a>
  · <a href="docs/ROADMAP.md">路线图</a>
</p>

![方寸 2.0 工作概览，演示规则已完成一组订单与结算配对，可直接下载结果](office/docs/station.png)

方寸提供 **47 个工具和 6 条内置工作流**。可以临时处理一份文件，也可以把重复的步骤保存为规则，让工作站按批号收件、配对和处理。界面由本机浏览器打开，处理时无需联网、注册账号或配置模型密钥。

## 下载与启动

| Linux x86_64 · v2.0.0 | 包含内容 |
| --- | --- |
| **[完整客户包 ZIP](https://github.com/agtaguero/Fangcun/releases/download/v2.0.0/Fangcun-2.0.0-customer.zip)** · 推荐 | AppImage、快速入门、Excel 样例、校验清单、第三方声明和相关组件源码 |
| [单个 AppImage](https://github.com/agtaguero/Fangcun/releases/download/v2.0.0/Fangcun-2.0.0-x86_64.AppImage) | 已内置 Python、FFmpeg、Tesseract、简中与英文识别数据，适合直接运行 |

下载后可运行 `sha256sum 文件名`，与[发布页校验清单](https://github.com/agtaguero/Fangcun/releases/download/v2.0.0/SHA256SUMS)中对应的值比对。完整包用户可在下载目录打开终端，执行以下命令校验解压后的文件并启动工作站。

```bash
unzip Fangcun-2.0.0-customer.zip
cd Fangcun-2.0.0
sha256sum -c SHA256SUMS &&
  chmod +x Fangcun-2.0.0-x86_64.AppImage &&
  ./Fangcun-2.0.0-x86_64.AppImage --station
```

只下载 AppImage 时，从赋予执行权限这一步开始。省略 `--station` 打开工具箱，换成 `--privacy` 进入脱敏页，换成 `--self-test` 运行离线自检。未弹出浏览器时，可用 `--no-browser` 查看本机地址。

**离线使用**需要 Linux x86_64 和本机浏览器。可在联网设备上下载后复制到目标电脑。GitHub 的 Source code 压缩包只含项目源码，首次安装依赖和从头构建通常需要联网。

**交付与再分发**请保留 `THIRD-PARTY-NOTICES.txt` 和 `sources/` 中的音视频、运行时组件源码，遵守[各组件的许可条款](office/packaging/README.md)。OCR 上游源码另见[同版发布页](https://github.com/agtaguero/Fangcun/releases/tag/v2.0.0)。

## 试跑一笔对账

1. 在「工作概览」选择「订单与结算对账」，点击「试跑示例」。工作站会新建一条手动规则并放入两份模拟 CSV。
2. 等几秒，在「任务队列」下载 Excel。打开「对账概览」，8 个订单号中应有 **4 组待复核**，左表 826.20 元，右表 745.20 元，总差额 81.00 元。
3. 在「异常定位」找到 `A003`。左表有 186.50 元和 −20.00 元两笔，右表只有一笔 166.50 元。合计相同，笔数不同。实际核账时请逐组确认退款、手续费与跨期到账情况，单看总差额无法判定损失。

[查看模拟报告](office/docs/两表对账.xlsx) · [对账参数与原始行号](office/docs/sheet.md) · [结果预览](office/docs/result.png)

## 处理自己的文件

| 任务 | 操作 |
| --- | --- |
| [每周对账](office/docs/station-ui.md) | 新建成对规则，用 `订单-*.csv` 和 `结算-*.csv` 匹配同一批号。先手动验证列名与结果，再开启自动监测或定时扫描。 |
| [整理票据](office/docs/receipt.md) | 混选照片和 PDF，逐页提取日期、票号、商户和金额。台账保留全部记录，标出文件重复或疑似同号，方便核对原件。 |
| [分享前脱敏](privacy/README.md) | 批量替换文字、跨表使用一致假名，手工遮挡图片和 PDF。导出后逐页复核，自动检查可能漏掉图像里的文字。 |
| [批量处理文档和媒体](office/README.md) | 按 `/` 搜索工具。可将扫描增强与图片转 PDF 串联，也可批量压图、重命名、整理文本或转码音视频。 |

| [工具箱](office/docs/desktop.png) | [两表对账](office/docs/reconcile.png) | [隐私脱敏](office/docs/privacy.png) |
| :---: | :---: | :---: |
| ![工具分类与工作流](office/docs/desktop.png) | ![对照左右表头设置匹配列](office/docs/reconcile.png) | ![本机脱敏界面](office/docs/privacy.png) |

## 数据保留与退出

- 服务仅监听 `127.0.0.1`，供本机单用户处理可信文件。普通工具会在响应结束后清理临时文件。工作站在 `~/方寸工作站` 保留原件、结果、任务记录和日志，**这些数据未加密**。备份前请停止服务并保存完整目录。
- 收藏和个人工作流保存在当前浏览器站点。换浏览器、端口或电脑前，先导出工作流 JSON。分享前检查参数中是否含敏感文本。
- 关闭网页后工作站仍可能继续运行。返回工具箱，选择「关于与退出」→「退出方寸」即可停止 AppImage 服务。定时规则仅在程序运行时执行。详见[配对、更正与恢复](office/docs/station-core.md)。

## 从源码运行

在仓库根目录执行 `bash office/run.sh`，然后打开 [127.0.0.1:3000](http://127.0.0.1:3000)。请保留并列的 `office/` 和 `privacy/`。源码版需要 Python 3.10 或更高版本，首次启动可能自动安装 Python 包。音视频和 OCR 另需系统组件。

[开发与测试](docs/DEVELOPMENT.md) · [构建与发布](docs/BUILD.md) · [GitHub Actions](https://github.com/agtaguero/Fangcun/actions/workflows/ci.yml) · [反馈问题](https://github.com/agtaguero/Fangcun/issues)

### 相关项目

[方寸网页版](https://github.com/agtaguero/Fangcun-Web) · [独立脱敏工具](https://github.com/agtaguero/Fangcun-Privacy) · [离线发布工具](https://github.com/agtaguero/Fangcun-Release) · [商机雷达](https://github.com/agtaguero/OpportunityRadar) · [叠笺](https://github.com/agtaguero/Foldnote)

[联合启动方寸、商机雷达和叠笺](suite/README.md) · 可选的 Linux 本地启动器与离线准备脚本。

## 项目维护

[开发指南](docs/DEVELOPMENT.md) · [路线图](docs/ROADMAP.md) · [贡献流程](CONTRIBUTING.md) · [安全反馈](SECURITY.md) · [发布流程](docs/RELEASING.md) · [更新日志](CHANGELOG.md)
