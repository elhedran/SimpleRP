#!/usr/bin/env python3
"""Fetch the list of vanilla texture paths for a Minecraft version.

The list is used by build.py to report coverage (which vanilla textures this
pack replaces) and to warn about outputs whose names match nothing in vanilla,
which is usually a typo or a texture renamed in a newer version.

Only file names are fetched, never the textures themselves: the list comes
from a partial clone of the community mirror
https://github.com/InventivetalentDev/minecraft-assets, one branch per version.

    python3 tools/fetch_vanilla_list.py 1.21.11
"""
import argparse
import pathlib
import subprocess
import tempfile

MIRROR = "https://github.com/InventivetalentDev/minecraft-assets.git"
ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("version", help="Minecraft version, e.g. 1.21.11 (a branch of the mirror)")
    args = ap.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "clone", "--quiet", "--filter=blob:none", "--no-checkout", "--depth", "1",
                        "--branch", args.version, MIRROR, tmp], check=True)
        names = subprocess.run(["git", "-C", tmp, "ls-tree", "-r", "--name-only", "HEAD", "assets/minecraft/textures"],
                               check=True, capture_output=True, text=True).stdout.split()

    paths = sorted(n.removeprefix("assets/minecraft/") for n in names if n.endswith(".png"))
    out = ROOT / "data" / "vanilla" / f"{args.version}.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(paths) + "\n")
    print(f"wrote {len(paths)} texture paths to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
