#!/usr/bin/env bash
# Only for the build tree. Keep GCC's code generator, isolate headers and
# all target runtimes from the host GNU libc toolchain.
set -eu
root=$(cd "$(dirname "$0")" && pwd)
gccinc=$(gcc -print-file-name=include)
compiler=gcc
if [[ ${0##*/} == c++ ]]; then
    compiler=g++
    inc="$root/x86_64-linux-musl-cross/x86_64-linux-musl/include/c++/11.2.1"
    set -- -DTESSERACT_DISABLE_DEBUG_FONTS=1 -isystem "$inc" -isystem "$inc/x86_64-linux-musl" -isystem "$inc/backward" "$@"
fi
exec "$compiler" -nostdinc -static -no-pie -fno-pie -march=x86-64 -mtune=generic \
    -B"$root/sysroot/lib/" "$@" -isystem "$root/sysroot/include" -isystem "$gccinc"
