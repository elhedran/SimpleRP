#!/usr/bin/env bash
# Install the pinned build tools from tools/versions.env into a bin directory
# (default ~/.local/bin; pass another as the first argument), plus the
# pinned Python packages from requirements.txt.
#
# Linux x86_64: resvg and oxipng are release binaries, checked against their
# SHA-256. Elsewhere (macOS, ARM) they are built with cargo. pngquant is
# always built with cargo (it is not released as a binary), so Rust
# (https://rustup.rs) is needed. --locked builds with each tool's own pinned
# dependency versions.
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

python3 -m pip install --quiet -r "$root/requirements.txt"

for tool in resvg oxipng pngquant; do echo "$("$bin/$tool" --version | head -1)"; done
case ":$PATH:" in *":$bin:"*) ;; *) echo "add $bin to your PATH" ;; esac
