# 方寸随附的 AppImage 运行时源码

AppImage 采用 [uruntime 0.8.5](https://github.com/VHSgunzo/uruntime/tree/v0.8.5) 的 x86_64 squashfs-lite 构建。uruntime 自身使用 MIT 许可，辅助程序和库各自保留原有许可，详见随包 THIRD-PARTY-NOTICES.txt 和各源码归档。

- uruntime-source.tar.gz 含启动器源代码和上游构建配置。
- unsq-src.tar.gz 与 sqfuse-src.tar.gz 含静态编译脚本及上游配置。对应上游源码为 squashfs-tools-4.7.5.tar.gz 和 squashfuse-0.6.5.tar.gz。unsquashfs、libfuse 等适用各自的 GPL、LGPL 等许可。
- sources/ 包含脚本指定提交的库。文件名最后 40 个十六进制字符为上游提交号。可在 sources/ 内执行 `sha256sum -c ../runtime-libraries.sha256` 校验。解包两份静态编译脚本后可使用 `python3 fetch_runtime_sources.py .` 补齐缺少的库。
- inputs.tsv 记录版本、SHA-256 和上游地址，另含构建方寸使用的 Python 与打包工具信息。归档中保留上游构建过程，部分步骤需要下载工具链、Rust 依赖或准备相应的构建环境。

运行软件无需展开任何源码。再次分发对应程序时请同时保留许可和源码。
