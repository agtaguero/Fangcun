# 更新日志

按桌面版正式版本倒序记录。可在 [GitHub Releases](https://github.com/agtaguero/Fangcun/releases) 下载各版程序和配套材料。

## [v2.0.0](https://github.com/agtaguero/Fangcun/releases/tag/v2.0.0)

[与 v1.1.0 比较](https://github.com/agtaguero/Fangcun/compare/v1.1.0...v2.0.0) · [完整客户包](https://github.com/agtaguero/Fangcun/releases/download/v2.0.0/Fangcun-2.0.0-customer.zip)

### 新增

- [自动化工作站](office/docs/station-ui.md)支持逐个、成对、整批收件，可选手动、自动监测、每日或每周触发。可在任务队列中下载结果、查看失败原因和重试。重启后可继续处理已入队的副本。
- [票据识别与去重台账](office/docs/receipt.md)按页提取图片与 PDF 的候选字段，区分文件重复和疑似同票号。新增「票据登记与查重」工作流。工具与内置工作流总数分别增至 47 和 6。
- [隐私脱敏](privacy/README.md)接入桌面版的 `/privacy/`，支持文本替换、多表一致假名、图片和 PDF 手工打码以及残留复核。
- AppImage 增加 `--station` 和 `--privacy`。自检新增订单配对和脱敏处理，连同工具和工作流共 55 项。

### 升级注意事项

1. 在旧版导出已保存的工作流 JSON，然后退出旧程序。切换浏览器或端口后，可在新版重新导入工作流。升级 AppImage 后若文件路径变化，请用新程序的 `--install-desktop` 更新菜单。
2. 从源码启动时，请保留仓库内并列的 `office/` 与 `privacy/`。桌面服务会挂载脱敏子应用，无需另起进程。
3. 试跑工作站会在默认目录 `~/方寸工作站` 持久保存演示文件与记录。使用真实资料前先阅读[存储与备份说明](office/docs/station-core.md)。归档会保留文件，退出程序才会停止自动处理。

## [v1.1.0](https://github.com/agtaguero/Fangcun/releases/tag/v1.1.0)

[查看此版源码](https://github.com/agtaguero/Fangcun/tree/v1.1.0/office)

- Linux x86_64 版提供 AppImage、桌面菜单入口和离线自检。启动器可复用运行中的实例，遇到端口冲突时自动换端口。
- 支持预览左右表头、分别选择工作表、按列匹配并预览结果。两表对账增加手续费率、容差和异常定位，便于回查原始行。
- 本版提供 46 个工具和 5 条内置工作流。浏览器保存的工作流可导出为 JSON，并在命令行中重复运行。
