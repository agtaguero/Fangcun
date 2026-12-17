# Linux x86_64 构建与发布

## 日常验证

[Desktop CI](../.github/workflows/ci.yml) 在推送到 `main`、发起或更新以 `main` 为目标的拉取请求时运行，也可手动启动。它校验语言模型、执行办公和隐私模块的单元与接口测试，再用系统 FFmpeg 和 Tesseract 跑全部内置示例。通过后使用 `git archive HEAD` 生成 `Fangcun-<版本>-source.zip` 和 `SHA256SUMS`，可从该次运行的 Artifacts 下载，保留 14 天。拉取请求通常使用 GitHub 生成的合并提交。标签推送不会创建 Release。

在干净的 Linux x86_64 Git 检出目录中可用以下命令复现。需要 Python 3.12、FFmpeg、Tesseract、DejaVu 和 Noto CJK 字体。请使用临时目录存放依赖和输出，未提交的改动不会进入源码包。

```bash
stage=$(mktemp -d)
python3.12 -m venv "$stage/venv"
source "$stage/venv/bin/activate"
python -m pip install --only-binary=:all: --require-hashes -r office/packaging/linux-x86_64.lock
python -m pip install httpx==0.28.1
python -m pip check
bash .github/scripts/test.sh
bash .github/scripts/source.sh "$stage/source"
(cd "$stage/source" && sha256sum --strict -c SHA256SUMS)
```

## 完整重建

打开 [Linux AppImage](https://github.com/agtaguero/Fangcun/actions/workflows/release.yml)，选择 **Run workflow**。默认只保存 14 天的构建附件。标签留空时使用所选分支的提交，填写已有标签则检出该标签，要求其与 [office/version.py](../office/version.py) 对应。目标提交须包含本仓库的构建脚本。早期历史版本请直接从 [Releases](https://github.com/agtaguero/Fangcun/releases) 下载。

本地重建可在上述虚拟环境中继续执行。需要联网和可执行的临时目录。Ubuntu 24.04 使用以下依赖。

```bash
sudo apt-get update
sudo apt-get install -y build-essential binutils cmake pkg-config meson ninja-build nasm \
  python3 perl curl xz-utils gzip tar unzip fonts-dejavu-core fonts-noto-cjk
build=$(mktemp -d)
bash .github/scripts/appimage.sh "$build"
(cd "$build/release" && sha256sum --strict -c SHA256SUMS)
```

流程从固定摘要的上游源码编译静态音视频和 OCR 程序，用它们执行测试，并构建、启动 AppImage。必须通过 `--self-test`、工作站重启与脱敏接口验收，以及客户包解压校验。浏览器交互验收可按[桌面打包说明](../office/packaging/README.md)另行执行。工具链和文件时间会影响最终摘要。若上游滚动下载地址返回不同内容，先核对原版缓存或审查新版本，再更新对应锁定清单和许可。

| 附件 | 内容 |
| --- | --- |
| `*-customer.zip` | 可执行镜像、使用说明、示例、授权文件、媒体和运行时源码、包内校验清单 |
| `*-x86_64.AppImage` | 独立可执行镜像，直接下载后需要用 `chmod +x` 恢复执行权限 |
| `*-sales.zip` | 项目随附的公开产品资料与示例 |
| `*-source.zip` | 当前提交的桌面与隐私模块、文档和构建脚本 |
| `fangcun-media-source-*.tar.gz`、`fangcun-runtime-sources.tar`、`fangcun-ocr-upstream-*.tar.gz` | 组件源码及构建资料。OCR 构建工具链按其清单单独下载 |
| `THIRD-PARTY-NOTICES.txt`、`SHA256SUMS` | 第三方声明和上述发布文件的 SHA-256 清单 |

## 创建新正式版

1. 先更新版本号、更新日志、示例与交付资料，确认目标提交通过 CI。准备指向该提交的全新 `vX.Y.Z` 标签并推送。建议先用该标签试构建并验收。
2. 从 `main` 手动启动 [发布工作流](../.github/workflows/release.yml)，填写已推送的标签，勾选 `publish`。此次会重新构建。只有发布作业拥有仓库内容写权限。
3. 工作流核对远端标签指向、版本、文件名和摘要，发现同标签的正式版、预发布版或草稿时停止。它先创建新草稿，上传全部附件，再次确认标签后公开。若上传中断，检查新草稿和日志，保留历史版本。正式版有误时使用新补丁版本修复。
4. 发布后从对应 Release 下载全部附件，在同一目录执行 `sha256sum --strict -c SHA256SUMS`。重建的文件请使用本次构建的清单核验。
