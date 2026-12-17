# 同时运行三个本地服务

只要桌面版可以直接按[方寸说明](../README.md)启动。以下命令从方寸仓库根目录执行，在需要同时试用商机雷达与叠笺时使用。两个目录分别保留自己的版本历史，已从主仓库的提交范围排除。

```bash
git clone --branch v1.0.0 --depth 1 https://github.com/agtaguero/OpportunityRadar.git radar
git clone --branch v1.1.0 --depth 1 https://github.com/agtaguero/Foldnote.git saas
bash suite/start.sh
```

本机端口分别为 3000、3001 和 3002。可通过 `OFFICE_PORT`、`RADAR_PORT` 和 `SAAS_PORT` 调整。按 Ctrl+C 关闭联合启动的进程。脱敏工具已随方寸运行。叠笺默认使用模拟订阅。

离线准备时，在同平台、同 Python 版本的联网 Linux 主机执行 `bash suite/prepare-offline.sh`。将 `office`、`privacy`、`radar`、`saas` 和 `suite` 连同生成的两个 wheels 目录复制到空白目录，在其中运行 `bash suite/offline.sh`。请使用干净的源码，排除虚拟环境、数据和配置。FFmpeg、Tesseract、字体及 Python 运行环境仍需单独准备。
