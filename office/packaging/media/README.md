# 方寸音视频程序的完整对应源码

适用于 x86_64 Linux 版方寸随附的独立命令行程序 ffmpeg 和 ffprobe。
成品基于 FFmpeg 7.1.6，按 GPL-2.0-or-later 分发。归档中的构建脚本也按
GPL-2.0-or-later 分发。每个上游源码包保留自身许可和版权声明。
许可证全文见各上游源码包、成品的 `licenses/` 目录及本归档中的 `COPYING`。

## 离线构建

在支持执行 `/tmp` 中程序的 x86_64 Linux 上构建。需要标准 GNU 用户空间及
Bash、GCC、GNU Make、binutils、pkg-config、Perl、Python 3、Meson、Ninja、
NASM、gzip、xz 和 GNU tar。可以预先安装 Debian 系统构建工具。

```sh
sudo apt-get install build-essential binutils pkg-config meson ninja-build nasm python3 perl xz-utils gzip tar
```

完整对应源码归档中已经包含 `distfiles/`。解压后进入该目录的上一级执行以下命令，
构建脚本按 SHA-256 校验源码，使用最多三个并行编译任务，不需要联网或管理员权限。

```sh
./build.sh ./out
./out/bin/ffmpeg -version
./out/bin/ffprobe -protocols
```

如果只有项目仓库中的 `packaging/media` 子目录，先在该目录下执行
`./fetch.sh`。此步骤使用 curl 从 Debian HTTPS 仓库获取清单所列原始源码。
也可用独立源码包的 `distfiles` 作为第二个参数，如
`./build.sh /tmp/fc-media /path/to/distfiles`。脚本只解压经过校验的清单内归档。

输出目录包含 `bin/ffmpeg`、`bin/ffprobe` 和 `licenses/`。编译采用通用
x86_64 目标，运行时检测 CPU 特性。两个程序使用静态 musl，不依赖主机的
glibc、FFmpeg 或动态编解码库。安装脚本拒收含 ELF 解释器或动态库依赖的输出。
本次构建环境为 Debian 13 x86_64、GCC 14.2、NASM 2.16.03、Meson 1.7.0 和
Ninja 1.12.1。使用其他编译器版本时，二进制摘要可能变化。

## 来源和构建范围

`SOURCES` 给出每份 Debian 原始源码归档的完整地址。初次下载时已按官网对应
.dsc 文件核对 SHA-256 值，固定在 `SHA256SUMS`。未应用发行版或私有补丁。

| 上游项目 | 版本 | 用途 | 许可 |
| --- | --- | --- | --- |
| FFmpeg | 7.1.6 | 编解码、封装、滤镜和命令行 | 本配置 GPL-2.0-or-later |
| x264 | 0.164.3108，31e19f9 | H.264 8 位 4:2:0 编码 | GPL-2.0-or-later |
| LAME | 3.100 | MP3 编码 | LGPL-2.0-or-later |
| dav1d | 1.5.5 | AV1 解码 | BSD-2-Clause |
| zlib | 1.3.2 | PNG 和压缩数据 | Zlib |
| musl | 1.2.6 | C 标准库、线程、数学函数和字符转换 | MIT 及源文件附加声明 |

`build.sh` 以白名单选择本地文件、文件描述符、管道和缓存协议，关闭网络、
输入设备、自动探测外部库和硬件加速，未启用 nonfree。源码包含完整上游功能，
构建产物只启用方寸需要的子集。ffmpeg 运行时仍可通过 file 协议写出本地文件。
方寸对输入另行限制协议、格式和解码器。独立执行 ffmpeg 时需自行控制输入。

## 重建、替换与再分发

可解开相应的上游归档修改实现，重新打包后更新 `SHA256SUMS` 中相应摘要，
再运行 `build.sh`。对于使用该组件的 AppImage，可用 `--appimage-extract`
解开文件，在解出的目录中替换随附的 ffmpeg 和 ffprobe 并运行 `AppRun`。
使用相同接口的兼容版本可直接替换。

用 `./pack-source.sh ./distfiles ./release` 生成
`release/fangcun-media-source-7.1.6.tar.gz`。归档包含六份完整源码、全部构建和
安装脚本及许可说明。发布二进制时应一同分发 `licenses/` 和本版本的对应源码包，
在同一下载位置提供同等便利的源码访问。开放源代码许可不代表已取得独立的专利
授权。商业发布方应按发售地区、编码格式与用途核对专利许可。

在方寸项目根目录可执行下列回归测试，测试使用项目内演示素材和 Pillow。

```sh
PATH=/tmp/fc-media/bin:$PATH python -m unittest -v tests.test_media
```
