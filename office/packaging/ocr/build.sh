#!/usr/bin/env bash
# Build a self-contained x86-64 Linux Tesseract command for the Fangcun AppImage.
set -euo pipefail
umask 022
export LC_ALL=C
unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH LIBRARY_PATH GCC_EXEC_PREFIX \
    PKG_CONFIG_PATH CFLAGS CXXFLAGS LDFLAGS MAKEFLAGS CMAKE_GENERATOR
base=$(cd "$(dirname "$0")" && pwd)
out=$(realpath -m "${1:-/tmp/fc-ocr}")
cache=$(realpath -m "${OCR_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/fangcun-ocr}")
work=$(mktemp -d "${TMPDIR:-/tmp}/fangcun-ocr.XXXXXXXX")
echo "Build directory $work"
[[ $(uname -sm) == 'Linux x86_64' ]]
for exe in gcc g++ make cmake pkg-config curl sha256sum readelf strip python3; do
    command -v "$exe" >/dev/null || { echo "Missing $exe" >&2; exit 1; }
done

# Cache names and hashes are versioned together in sources.txt. Refuse an
# unreviewed toolchain change even if the rolling download link still works.
mkdir -p "$cache"
cd "$work"
while read -r hash archive url; do
    if [[ ! -f "$cache/$archive" ]]; then
        curl -fSL --retry 3 --connect-timeout 20 --proto '=https' --proto-redir '=https' \
            --output "$archive" "$url"
        echo "$hash  $archive" | sha256sum --check -
        cp "$archive" "$cache/$archive"
    fi
    echo "$hash  $cache/$archive" | sha256sum --check -
done < "$base/sources.txt"

for project in musl z png lept tesseract; do
    mkdir "$project"
    tar xzf "$cache/$project.tar.gz" --strip-components=1 -C "$project"
done
mkdir bmusl
(
    cd bmusl
    ../musl/configure --prefix="$work/sysroot" --disable-shared --disable-wrapper CC=gcc
    make -j2
    make install
)

# Extract just GCC's musl-targeted headers and runtime. Neither the bundled
# cross compiler nor its older C runtime is executed or installed.
target=x86_64-linux-musl
cross="$target-cross"
runtime="$cross/lib/gcc/$target/11.2.1"
tar xzf "$cache/musl-cross.tgz" "$cross/$target/include/c++/11.2.1" \
    "$cross/$target/lib/libstdc++.a" "$runtime"/{libgcc.a,libgcc_eh.a,crtbeginT.o,crtend.o}
install -m644 "$cross/$target/lib/libstdc++.a" \
    "$runtime"/{libgcc.a,libgcc_eh.a,crtbeginT.o,crtend.o} sysroot/lib/
install -m755 "$base/compiler.sh" cc
ln -s cc c++
export CC="$work/cc" CXX="$work/c++" PKG_CONFIG_LIBDIR="$work/prefix/lib/pkgconfig"
flags="-O2 -DNDEBUG -ffunction-sections -fdata-sections -ffile-prefix-map=$work=."
common=(
    "-DCMAKE_PREFIX_PATH=$work/prefix" "-DCMAKE_INSTALL_PREFIX=$work/prefix"
    "-DCMAKE_FIND_ROOT_PATH=$work/prefix;$work/sysroot"
    -DCMAKE_FIND_ROOT_PATH_MODE_PROGRAM=NEVER
    -DCMAKE_FIND_ROOT_PATH_MODE_LIBRARY=ONLY
    -DCMAKE_FIND_ROOT_PATH_MODE_INCLUDE=ONLY
    -DCMAKE_FIND_ROOT_PATH_MODE_PACKAGE=ONLY
    -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF
    "-DCMAKE_C_FLAGS_RELEASE=$flags" "-DCMAKE_CXX_FLAGS_RELEASE=$flags"
    "-DCMAKE_EXE_LINKER_FLAGS=-static -Wl,--gc-sections"
)
build_library() {
    local project="$1"
    shift
    cmake -S "$project" -B "b$project" "${common[@]}" "$@"
    cmake --build "b$project" -j2 --target install
}
(
    cd z
    CFLAGS="-O2 -ffunction-sections -fdata-sections" ./configure --prefix="$work/prefix" --static
    make -j2
    make install
)
build_library png -DPNG_SHARED=OFF -DPNG_STATIC=ON -DPNG_TOOLS=OFF -DPNG_TESTS=OFF
build_library lept -DBUILD_PROG=OFF -DENABLE_GIF=OFF -DENABLE_WEBP=OFF -DENABLE_OPENJPEG=OFF \
    -DENABLE_JPEG=OFF -DENABLE_TIFF=OFF -DSTRICT_CONF=ON
cmake -S tesseract -B btess "${common[@]}" "-DLeptonica_DIR=$work/prefix/lib/cmake/leptonica" \
    -DBUILD_TRAINING_TOOLS=OFF -DDISABLED_LEGACY_ENGINE=ON -DGRAPHICS_DISABLED=ON \
    -DOPENMP_BUILD=OFF -DDISABLE_ARCHIVE=ON -DDISABLE_TIFF=ON -DDISABLE_CURL=ON \
    -DENABLE_NATIVE=OFF -DENABLE_PRECOMPILED_HEADERS=ON -DENABLE_CCACHE=OFF -DINSTALL_CONFIGS=OFF
cmake --build btess -j2 --target tesseract
bash "$base/package.sh" "$work" "$cache" "$out"
