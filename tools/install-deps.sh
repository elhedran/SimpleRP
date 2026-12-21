#!/usr/bin/env bash
# Install the pinned build tools from tools/versions.env into a bin directory
# (default ~/.local/bin; pass another as the first argument), plus the
# pinned Python packages from requirements.txt.
#
# Linux x86_64: resvg and oxipng are release binaries, checked against their
# SHA-256. Elsewhere (macOS, ARM) they are built with cargo. pngquant is
# always built with cargo (it is not released as a binary), so Rust
# (https://rustup.rs) is needed. --locked builds with each tool's own pinned
# dependency versions. bc7enc (for build.py --bc7) is built from source with
# CMake and a C++ compiler with OpenMP (on macOS, Apple's clang has no OpenMP:
# use GCC from Homebrew, e.g. CXX=g++-15; not tested).
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
source "$root/tools/versions.env"
bin="${1:-$HOME/.local/bin}"
mkdir -p "$bin"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

fetch() {  # url sha256 -> $tmp/download
  curl -sSfL "$1" -o "$tmp/download"
  actual="$(sha256sum "$tmp/download" | cut -d' ' -f1)"
  if [ "$actual" != "$2" ]; then
    echo "checksum mismatch for $1: expected $2, got $actual" >&2
    exit 1
  fi
}

cargo_install() {  # crate version
  command -v cargo >/dev/null || { echo "cargo not found: install Rust from https://rustup.rs" >&2; exit 1; }
  cargo install "$1" --version "$2" --locked --root "$tmp/cargo" --quiet
  cp "$tmp/cargo/bin/$1" "$bin/"
}

if [ "$(uname -s)-$(uname -m)" = "Linux-x86_64" ]; then
  fetch "https://github.com/linebender/resvg/releases/download/v${RESVG_VERSION}/resvg-linux-x86_64.tar.gz" \
    "$RESVG_LINUX_X86_64_SHA256"
  tar xzf "$tmp/download" -C "$bin" resvg
  dir="oxipng-${OXIPNG_VERSION}-x86_64-unknown-linux-musl"
  fetch "https://github.com/oxipng/oxipng/releases/download/v${OXIPNG_VERSION}/${dir}.tar.gz" \
    "$OXIPNG_LINUX_X86_64_SHA256"
  tar xzf "$tmp/download" -C "$bin" --strip-components=1 "$dir/oxipng"
else
  cargo_install resvg "$RESVG_VERSION"
  cargo_install oxipng "$OXIPNG_VERSION"
fi
cargo_install pngquant "$PNGQUANT_VERSION"

# bc7enc_rdo's ert.h uses uint8_t/uint32_t without <cstdint>; current GCC needs it included.
# Its CMakeLists asks for CMake 2.8, which CMake 4 refuses without a policy minimum.
git clone --quiet https://github.com/richgel999/bc7enc_rdo.git "$tmp/bc7enc_rdo"
git -C "$tmp/bc7enc_rdo" checkout --quiet "$BC7ENC_RDO_COMMIT"
cmake -S "$tmp/bc7enc_rdo" -B "$tmp/bc7enc_rdo/build" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_CXX_FLAGS="-include cstdint" >/dev/null
cmake --build "$tmp/bc7enc_rdo/build" -j "$(getconf _NPROCESSORS_ONLN)" >/dev/null
cp "$tmp/bc7enc_rdo/build/bc7enc" "$bin/"

python3 -m pip install --quiet -r "$root/requirements.txt"

for tool in resvg oxipng pngquant; do echo "$("$bin/$tool" --version | head -1)"; done
echo "bc7enc (bc7enc_rdo ${BC7ENC_RDO_COMMIT:0:8})"
case ":$PATH:" in *":$bin:"*) ;; *) echo "add $bin to your PATH" ;; esac
