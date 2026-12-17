#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Offline, static build for x86_64 Linux. See README.md for prerequisites.
set -euo pipefail
umask 022
here=$(cd "$(dirname "$0")" && pwd)
dist=$(realpath "${2:-$here/distfiles}")
destination=$(realpath -m "${1:-$here/out}")
(cd "$dist" && sha256sum --strict -c "$here/SHA256SUMS")
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || {
    echo 'This build requires an x86_64 Linux host.' >&2
    exit 1
}
for tool in gcc make pkg-config meson ninja nasm python3 perl xz readelf; do
    command -v "$tool" >/dev/null || { echo "Missing build tool: $tool" >&2; exit 1; }
done
unset CC CXX CFLAGS CXXFLAGS CPPFLAGS LDFLAGS CPATH LIBRARY_PATH C_INCLUDE_PATH
export LC_ALL=C PKG_CONFIG_PATH=""
work=$(mktemp -d /tmp/fangcun-media-build.XXXXXXXX)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
for package in musl x264 zlib lame dav1d ffmpeg; do
    archive=$(awk -v prefix="${package}_" 'index($2,prefix)==1 { print $2 }' "$here/SHA256SUMS")
    mkdir "$package"
    tar -xf "$dist/$archive" --strip-components=1 -C "$package"
done
P=$work/prefix
(
    cd musl
    ./configure --prefix="$P" --disable-shared --enable-wrapper=gcc
    make -j3
    make install
)
export PATH="$P/bin:$PATH" PKG_CONFIG_LIBDIR="$P/lib/pkgconfig"
export CC=musl-gcc CFLAGS="-O2 -pipe -ffunction-sections -fdata-sections" LDFLAGS="-static"
(
    cd x264
    ./configure --prefix="$P" --enable-static --disable-cli --disable-opencl --bit-depth=8 --chroma-format=420
    make -j3
    make install-lib-static
)
(
    cd zlib
    ./configure --prefix="$P" --static
    make -j3 libz.a
    make install
)
(
    cd lame
    ./configure --prefix="$P" --disable-shared --enable-static --disable-frontend \
        --disable-decoder --disable-gtktest --disable-analyzer-hooks
    make -j3
    make install
)
(
    cd dav1d
    meson setup build --prefix="$P" --libdir=lib --buildtype=release \
        --default-library=static --wrap-mode=nodownload -Denable_tools=false \
        -Denable_tests=false -Denable_docs=false
    ninja -C build -j3
    ninja -C build -j3 install
)
(
    cd ffmpeg
    # Use the bundled musl headers and static archives only. The larger stack also
    # applies to worker threads created by musl's pthread implementation.
    ./configure \
        --prefix=/usr --cc=musl-gcc --arch=x86_64 --cpu=generic \
        --pkg-config-flags=--static \
        --extra-cflags='-ffunction-sections -fdata-sections -fstack-protector-strong' \
        --extra-ldflags='-static -Wl,--gc-sections,-z,stack-size=8388608' \
        --disable-doc --disable-debug --disable-shared --enable-static \
        --disable-everything --disable-autodetect --disable-network \
        --disable-avdevice --disable-postproc --disable-ffplay \
        --enable-ffmpeg --enable-ffprobe --enable-pthreads --enable-small \
        --enable-gpl --enable-libx264 --enable-libmp3lame --enable-libdav1d --enable-zlib \
        --enable-protocol=file,fd,pipe,cache \
        --enable-demuxer=mov,matroska,avi,flv,mp3,wav,ogg,flac,aac,srt,webvtt,gif \
        --enable-muxer=mp4,ipod,mov,matroska,webm,avi,flv,image2pipe,gif,mp3,wav,flac,srt,webvtt \
        --enable-decoder=h264,hevc,av1,libdav1d,vp8,vp9,mpeg4,h263,mpeg1video,mpeg2video,msmpeg4v2,msmpeg4v3,mjpeg,flv,prores,dnxhd,rawvideo,png,theora,ffv1,wmv1,wmv2,wmv3,vc1,gif \
        --enable-decoder=aac,aac_fixed,alac,mp3,mp3float,mp2,mp2float,flac,opus,vorbis,ac3,eac3,dca,adpcm_ima_wav,adpcm_ms,pcm_alaw,pcm_mulaw,pcm_u8,pcm_s16le,pcm_s24le,pcm_s32le,pcm_f32le,pcm_f64le,pcm_s16be,pcm_s24be,pcm_s32be \
        --enable-decoder=movtext,subrip,srt,ass,ssa,webvtt,text \
        --enable-encoder=libx264,libmp3lame,aac,flac,pcm_s16le,mjpeg,png,gif,movtext,srt,subrip,webvtt \
        --enable-parser=aac,ac3,av1,dca,dnxhd,flac,gif,h263,h264,hevc,mjpeg,mpeg4video,mpegaudio,mpegvideo,opus,png,vc1,vorbis,vp8,vp9 \
        --enable-bsf=aac_adtstoasc,extract_extradata,h264_mp4toannexb,hevc_mp4toannexb \
        --enable-filter=aresample,scale,format,fps,split,palettegen,paletteuse,setpts,atempo,anull,null
    make -j3 ffmpeg ffprobe
)
"$here/install.sh" "$work" "$destination"
