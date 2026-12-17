# 方寸本地 OCR 的构建与验证

此目录构建单个 Linux x86-64 静态可执行文件。应用把图片解码后以 PNG 写入标准输入，从标准输出接收 UTF-8 文字。执行识别时无需联网、Python OCR 扩展、宿主 Tesseract 或动态链接库。应用另行提供简体中文和英文模型。

## 在 Linux x86-64 上构建

构建机需要 Bash、GCC 和 G++、GNU make、CMake 3.22 或更高版本、pkg-config、binutils、Python 3、curl、GNU tar 与 gzip。参考环境为 Debian 13、GCC 14.2.0 和 CMake 3.31.6。构建脚本最多并行编译两个文件。编译输出留在脚本首行打印的临时目录，可供排查问题。

在应用项目根目录执行以下命令。第二行也可单独用于检查版本和已编入的图像库。

```sh
bash packaging/ocr/build.sh /tmp/fc-ocr
/tmp/fc-ocr/bin/tesseract --version
```

首次构建从 `sources.txt` 中的 HTTPS 地址下载文件，并在解包前核对 SHA-256。默认缓存为 `$XDG_CACHE_HOME/fangcun-ocr`，未设置该变量时放在 `$HOME/.cache/fangcun-ocr`。指定 `OCR_CACHE` 可使用其他目录。预置完整的八份缓存文件后，构建无需访问网络。若使用单独的上游源码归档，请在解压目录执行以下命令。

```sh
OCR_CACHE="$PWD/sources" bash packaging/ocr/build.sh /tmp/fc-ocr
```

归档中的 `sources` 含五份上游源码和两份 GCC 授权文本。余下的一份是编译用的 `musl-cross.tgz`，仅作为构建依赖。脚本按指定 SHA-256 下载校验该文件。工具链的上游地址可能随版本滚动，建议留存经校验的构建缓存。若上游更新了文件，需要审查新版及对应许可证后再更新哈希。

## 依赖与链接方式

| 组件 | 版本 | 用途 |
| --- | --- | --- |
| Tesseract | 5.5.4 | LSTM 识别与命令行 |
| Leptonica | 1.86.0 | 图像处理 |
| libpng | 1.6.59 | PNG 解码 |
| zlib | 1.3.2 | PNG 数据解压 |
| musl | 1.2.6 | 静态 C 运行库 |
| GCC 运行时 | 11.2.1 | libstdc++、libgcc、异常处理与启动对象 |

五个上游组件使用未修改的 Debian 原始源码包构建。编译使用本机 GCC，压缩包中的交叉编译器和旧版 C 运行库均不参与执行。脚本只提取面向 musl 的 C++ 头文件、静态归档与启动对象。编译器禁用宿主系统默认头文件搜索，通过专用目录链接新构建的 musl 和对应的 GCC 运行时。目标为通用 x86-64。部分识别运算会按处理器支持的指令集在运行时选择加速路径。

构建关闭原有字符分类引擎、训练工具、图形界面、OpenMP、网络和归档读取功能。Leptonica 的可选图像编解码器仅启用 PNG，应用通过 Pillow 处理其他格式。使用上游的 `TESSERACT_DISABLE_DEBUG_FONTS` 宏关闭依赖 TIFF 的调试标注字体。打包脚本通过 `readelf` 检查架构及动态依赖。

请将整个输出目录复制到 AppImage 的 `usr/ocr`，保留 `licenses` 目录和可执行位。把该目录下的 `bin` 加到 PATH 前端，令 `TESSDATA_PREFIX` 指向含 `eng.traineddata` 与 `chi_sim.traineddata` 的目录。构建过程使用 GCC，随程序静态链接的 GCC 运行时适用 GCC Runtime Library Exception 3.1。具体条款见 `NOTICE.txt` 和输出目录的授权文件。语言模型授权位于应用的 `tessdata`。

## 验证

在项目根目录运行。样本生成使用 Pillow、DejaVu Sans 和 Noto Sans CJK。校验程序把 PATH 限定为待测引擎目录，以免调用宿主系统安装的程序。它先确认语言列表，再核对英文、简体中文和中英数字混排的 PNG 识别结果。

```sh
python3 packaging/ocr/verify.py /tmp/fc-ocr "$PWD/tessdata"
PATH="/tmp/fc-ocr/bin:$PATH" TESSDATA_PREFIX="$PWD/tessdata" python3 -m unittest tests.test_img
```

如已在本机缓存 Docker 镜像 `debian:12-slim`、`ubuntu:22.04`、`ubuntu:24.04`，可额外执行发行版检查。临时容器禁用网络，使用非特权用户及只读文件系统，只挂载待测引擎和两个模型。

```sh
python3 packaging/ocr/verify.py /tmp/fc-ocr "$PWD/tessdata" --containers
```
