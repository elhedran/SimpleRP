#!/usr/bin/env python3
"""Build SimpleRP: SVG -> PNG -> colour reduction -> resource pack zips.

    python3 build.py                     build every size in pack.toml
    python3 build.py --sizes 16,128      build only these sizes
    python3 build.py --only 'block/oak*' build only matching textures (for iterating)
    python3 build.py --preview           also write contact sheets to build/preview-<size>.png
    python3 build.py --clean             delete build/ and dist/ first
    python3 build.py --bc7               also check how textures survive BC7 GPU compression

Steps for each texture and size:
  1. render the SVG with resvg (or Inkscape 1.x) at size/source_size scale,
  2. reduce it to a capped palette with pngquant (no dithering by default),
  3. recompress losslessly with oxipng, if installed.
Results are cached in build/cache by a hash of the SVG and the settings, so a
rebuild only redoes what changed.

Item icons (src/icons.toml) are laid out from parts of block drawings.

Families (src/families/*.toml) add textures generated from one template SVG
coloured per variant, e.g. every wood's planks from one planks drawing. A
hand-drawn SVG at the same path in src/assets always wins.

Source layout: src/assets/minecraft/<path>.svg becomes
assets/minecraft/<path>.png in the pack. A texture may add <path>@<N>x.svg, a simpler
drawing used instead for packs of N x and smaller (e.g. fewer, bigger shapes for 16x). The pack is vanilla only: any other
namespace under src/assets is an error. Any other file under src/assets
(.png.mcmeta animation files, model .json, hand-made .png) is copied as is.
"""
import argparse
import fnmatch
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "assets"
FAMILIES = ROOT / "src" / "families"
BUILD = ROOT / "build"
CACHE = BUILD / "cache"
DIST = ROOT / "dist"
CACHE_VERSION = 1  # bump to invalidate every cached render


@dataclass
class Texture:
    svg: Path
    namespace: str
    rel: str  # path below assets/<namespace>/, with .png extension
    width: float
    height: float
    under: Path | None = None  # a texture SVG rendered first, with this one drawn on top (ores on stone)
    small: dict[int, Path] = field(default_factory=dict)  # <name>@<N>x.svg: drawing for packs up to N

    def source(self, size: int) -> Path:
        """The drawing for a pack size: the smallest <name>@<N>x.svg with N >= size, else the main one."""
        fits = [n for n in self.small if size <= n]
        return self.small[min(fits)] if fits else self.svg

    @property
    def out(self) -> str:
        return f"assets/{self.namespace}/{self.rel}"


@dataclass
class Result:
    texture: Texture
    size: int
    png: Path
    colors: int | None  # palette size after quantisation, None if not quantised
    note: str = ""


@dataclass
class Report:
    warnings: list[str] = field(default_factory=list)


def load_config() -> dict:
    with open(ROOT / "pack.toml", "rb") as f:
        cfg = tomllib.load(f)
    q = cfg.setdefault("quantize", {})
    q["colors"] = {int(k): v for k, v in q.get("colors", {}).items()}
    q["overrides"] = {pat: {int(k): v for k, v in caps.items()} for pat, caps in q.get("overrides", {}).items()}
    return cfg


def parse_length(value: str | None) -> float | None:
    if not value:
        return None
    m = re.fullmatch(r"\s*([0-9.]+)\s*(px)?\s*", value)
    return float(m.group(1)) if m else None


def svg_size(path: Path) -> tuple[float, float]:
    root = ET.parse(path).getroot()
    w, h = parse_length(root.get("width")), parse_length(root.get("height"))
    if w is None or h is None:
        vb = root.get("viewBox")
        if not vb:
            raise ValueError(f"{path}: no pixel width/height or viewBox")
        _, _, w, h = (float(v) for v in vb.replace(",", " ").split())
    return w, h


def discover(only: str | None) -> tuple[list[Texture], list[Path], set[str]]:
    """Hand-drawn sources. Also returns every hand-drawn texture path, ignoring --only,
    so families never generate a texture that has a hand-drawn source."""
    textures, extras, hand, small = [], [], set(), {}
    for path in sorted(SRC.rglob("*")):
        if not path.is_file() or path.name.startswith("."):
            continue
        namespace, *rest = path.relative_to(SRC).parts
        if namespace != "minecraft":
            sys.exit(f"error: {path.relative_to(ROOT)}: only vanilla (assets/minecraft) is built, not mod namespaces")
        rel = "/".join(rest)
        if path.suffix == ".svg" and (m := SMALL.fullmatch(rel)):
            small.setdefault(m[1] + ".png", {})[int(m[2])] = path
            continue
        if path.suffix == ".svg":
            rel = rel[:-4] + ".png"
            hand.add(rel)
            if only and not fnmatch.fnmatch(rel, f"*{only}*"):
                continue
            textures.append(Texture(path, namespace, rel, *svg_size(path)))
        elif not only:
            extras.append(path)
    for rel in small.keys() - hand:
        sys.exit(f"error: {rel[:-4]}@...x.svg has no main drawing {rel[:-4]}.svg")
    for t in textures:
        t.small = small.get(t.rel, {})
    return textures, extras, hand


SMALL = re.compile(r"(.+)@(\d+)x\.svg")


HEX = re.compile(r"#[0-9a-fA-F]{6}\b")


def generate_families(hand: set[str], only: str | None) -> tuple[list[Texture], list[str], list[str]]:
    """Render each family template once per variant into build/generated, swapping the
    template's slot colours for the variant's. A template path may use {name} and the
    variant's fields too, giving each variant its own drawing in the shared colours.
    Returns the textures, the paths left to a hand-drawn source, and the outputs with
    no drawing yet."""
    textures, overridden, undrawn = [], [], []
    fams = [(spec, tomllib.loads(spec.read_text())) for spec in sorted(FAMILIES.glob("*.toml"))]
    # A template whose `under` is another family's output ("generated:<path>") runs in a
    # second pass, once that output has been written.
    later = lambda tmpl: tmpl.get("under", "").startswith("generated:")
    jobs = [(spec, fam, tn, t) for spec, fam in fams for tn, t in fam["template"].items() if not later(t)]
    jobs += [(spec, fam, tn, t) for spec, fam in fams for tn, t in fam["template"].items() if later(t)]
    for spec, fam, tname, tmpl in jobs:
        slots = {k: v.lower() for k, v in fam["slots"].items()}
        swap = tmpl.get("swap", {})
        skip = set(tmpl.get("skip", []))
        for vname, var in fam["variant"].items():
            if vname in skip:
                continue
            fields = {k: v for k, v in var.items() if isinstance(v, str)}
            rel = tmpl["output"].format(name=vname, **fields)
            if rel in hand:
                overridden.append(rel)
                continue
            svg_path = ROOT / tmpl["svg"].format(name=vname, **fields)
            under = None
            if "under" in tmpl:
                u = tmpl["under"].format(name=vname, **fields)
                under = BUILD / "generated" / "minecraft" / u[len("generated:"):] if u.startswith("generated:") else ROOT / u
            if not svg_path.exists() or (under and not under.exists()):
                undrawn.append(rel)
                continue
            svg_text = svg_path.read_text()
            # template colour -> variant colour, in one pass so replacements never chain
            colour = {}
            for slot, tcol in slots.items():
                source = swap.get(slot, slot)
                if source not in var:
                    if tcol not in svg_text.lower():
                        continue  # the template doesn't use this slot
                    sys.exit(f"error: {spec.relative_to(ROOT)}: variant {vname} has no colour '{source}'")
                colour[tcol] = var[source]
            shift = var.get("recolour")
            def swap_colour(m):
                c = m.group(0).lower()
                if c in colour:
                    return colour[c]
                return recolour(c, shift["from"], shift["to"]) if shift else m.group(0)
            text = HEX.sub(swap_colour, svg_text)
            out = BUILD / "generated" / "minecraft" / (rel[:-4] + ".svg")
            out.parent.mkdir(parents=True, exist_ok=True)
            if not out.exists() or out.read_text() != text:
                out.write_text(text)
            if only and not fnmatch.fnmatch(rel, f"*{only}*"):
                continue
            textures.append(Texture(out, "minecraft", rel, *svg_size(out), under=under))
    return textures, overridden, undrawn


ICONS = ROOT / "src" / "icons.toml"
SVG_OPEN = re.compile(r"<svg\b[^>]*>", re.S)


def svg_body(path: Path, prefix: str) -> str:
    """The content of an SVG file's root element, its ids prefixed so several can share
    one document."""
    text = re.sub(r"<\?xml[^>]*\?>", "", path.read_text())
    m = SVG_OPEN.search(text)
    body = text[m.end():text.rindex("</svg>")]
    body = re.sub(r'\bid="([^"]+)"', lambda m: f'id="{prefix}{m[1]}"', body)
    return re.sub(r'(url\(#|href="#)([^)"]+)', lambda m: f"{m[1]}{prefix}{m[2]}", body)


def generate_icons(hand: set[str], only: str | None) -> tuple[list[Texture], list[str]]:
    """Item icons laid out from parts of block drawings (src/icons.toml). Returns the
    textures and the icons left to vanilla because a block has no drawing."""
    textures, undrawn = [], []
    if not ICONS.exists():
        return textures, undrawn
    for spec in tomllib.loads(ICONS.read_text())["icon"].values():
        for name in spec["names"]:
            rel = spec["output"].format(name=name)
            if rel in hand:
                continue
            parts = []
            for k, part in enumerate(spec["parts"]):
                src_rel = part["src"].format(name=name)[:-4] + ".svg"
                src = SRC / "minecraft" / src_rel
                if not src.exists():
                    src = BUILD / "generated" / "minecraft" / src_rel
                if not src.exists():
                    break
                w, _ = svg_size(src)
                t = w / 16  # source units per texel
                u1, v1, u2, v2 = part["uv"]
                x, y, pw, ph = (c * 8 for c in part["at"])
                parts.append(f'<svg x="{x:g}" y="{y:g}" width="{pw:g}" height="{ph:g}" '
                             f'viewBox="{u1 * t:g} {v1 * t:g} {(u2 - u1) * t:g} {(v2 - v1) * t:g}" '
                             f'preserveAspectRatio="none" overflow="hidden">{svg_body(src, f"p{k}_")}</svg>')
            else:
                out = BUILD / "generated" / "minecraft" / (rel[:-4] + ".svg")
                out.parent.mkdir(parents=True, exist_ok=True)
                text = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                        'width="128" height="128" viewBox="0 0 128 128">' + "".join(parts) + "</svg>\n")
                if not out.exists() or out.read_text() != text:
                    out.write_text(text)
                if not only or fnmatch.fnmatch(rel, f"*{only}*"):
                    textures.append(Texture(out, "minecraft", rel, 128, 128))
                continue
            undrawn.append(rel)
    return textures, undrawn


def _oklab(hexcol: str) -> tuple[float, float, float]:
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(int(hexcol[i:i + 2], 16)) for i in (1, 3, 5))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def _hex(L: float, a: float, b: float) -> str:
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    rgb = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
           -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
           -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
    def enc(c):
        c = min(1.0, max(0.0, c))
        c = 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
        return round(c * 255)
    return "#" + "".join(f"{enc(c):02x}" for c in rgb)


def recolour(col: str, src: str, dst: str) -> str:
    """Move a colour the way `src` moves to `dst`, in OKLab's polar form: lightness
    scales by the ratio, chroma shifts by the difference, and hue turns by the
    difference (less for near-greys, whose hue means little). `src` lands exactly on
    `dst`, and the template's lights, darks and tints keep their place around it."""
    def polar(c):
        L, a, b = _oklab(c)
        return L, math.hypot(a, b), math.atan2(b, a)
    L, C, h = polar(col)
    L0, C0, h0 = polar(src)
    L1, C1, h1 = polar(dst)
    turn = (h - h0 + math.pi) % (2 * math.pi) - math.pi
    h2 = h1 + turn * min(1.0, C / C0)
    C2 = max(0.0, C + C1 - C0)
    return _hex(L * L1 / L0, C2 * math.cos(h2), C2 * math.sin(h2))


def tool_version(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()
    except FileNotFoundError:
        return ""


class Builder:
    def __init__(self, cfg: dict, verbose: bool):
        self.cfg = cfg
        self.verbose = verbose
        b = cfg["build"]
        self.source_size = b.get("source_size", 128)
        self.fixed = b.get("fixed_size", [])
        a = cfg.get("alpha", {})
        self.cutout, self.threshold = a.get("cutout", []), a.get("threshold", 128)
        self.renderer = b.get("renderer", "resvg")
        self.q = cfg["quantize"]
        self.opt = cfg.get("optimize", {})
        self.oxipng = shutil.which("oxipng") if self.opt.get("oxipng", True) else None

        need = {"resvg": "resvg", "inkscape": "inkscape"}[self.renderer]
        if not shutil.which(need):
            sys.exit(f"error: {need} not found on PATH (see README, 'Building')")
        if not shutil.which("pngquant") and any(self.q["colors"].values()):
            sys.exit("error: pngquant not found on PATH (see README, 'Building')")
        # Tool versions are part of the cache key, so upgrading a tool re-renders.
        self.tools = {
            "renderer": tool_version([need, "--version"]),
            "pngquant": tool_version(["pngquant", "--version"]),
            "oxipng": tool_version(["oxipng", "--version"]) if self.oxipng else "",
        }

    def check_pins(self) -> list[str]:
        """Warn when an installed tool differs from tools/versions.env: output may then differ from CI's."""
        pins = dict(line.split("=", 1) for line in (ROOT / "tools" / "versions.env").read_text().splitlines()
                    if line and not line.startswith("#"))
        installed = {"pngquant": self.tools["pngquant"], "oxipng": self.tools["oxipng"]}
        if self.renderer == "resvg":
            installed["resvg"] = self.tools["renderer"]
        warnings = []
        for tool, out in installed.items():
            want = pins.get(f"{tool.upper()}_VERSION")
            if out and want and want not in re.findall(r"[0-9][0-9.]*[0-9]", out):
                warnings.append(f"{tool} {out.split()[-1] if tool == 'oxipng' else out.split()[0]} is installed but "
                                f"{want} is pinned in tools/versions.env (run tools/install-deps.sh)")
        if not self.oxipng and self.opt.get("oxipng", True):
            warnings.append("oxipng not found: files are a little larger than a CI build (run tools/install-deps.sh)")
        return warnings

    def is_fixed(self, t: Texture) -> bool:
        return any(fnmatch.fnmatch(t.rel, pat) for pat in self.fixed)

    def is_cutout(self, t: Texture) -> bool:
        return any(fnmatch.fnmatch(t.rel, pat) for pat in self.cutout)

    def color_cap(self, t: Texture, size: int) -> int:
        if self.is_fixed(t):
            return 0
        for pat, caps in self.q["overrides"].items():
            if fnmatch.fnmatch(t.rel, pat) and size in caps:
                return caps[size]
        return self.q["colors"].get(size, 0)

    def build_one(self, t: Texture, size: int) -> Result:
        zoom = 1.0 if self.is_fixed(t) else size / self.source_size
        w, h = round(t.width * zoom), round(t.height * zoom)
        cap = self.color_cap(t, size)
        settings = {
            "v": CACHE_VERSION, "tools": self.tools, "renderer": self.renderer, "w": w, "h": h, "cap": cap,
            "cutout": self.threshold if self.is_cutout(t) else None,
            "quality": self.q.get("quality", "0-100"), "dither": self.q.get("dither", False),
            "speed": self.q.get("speed", 1), "oxipng": bool(self.oxipng), "level": self.opt.get("level", 4),
        }
        under = t.under.read_bytes() if t.under else b""
        key = hashlib.sha256(t.source(size).read_bytes() + under + json.dumps(settings, sort_keys=True).encode()).hexdigest()
        cached = CACHE / key[:2] / f"{key}.png"
        meta = cached.with_suffix(".json")
        if cached.exists() and meta.exists():
            m = json.loads(meta.read_text())
            return Result(t, size, cached, m["colors"], m["note"])

        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.png"
            self.render(t.source(size), raw, zoom, w, h)
            if t.under:
                base = Path(tmp) / "under.png"
                self.render(t.under, base, zoom, w, h)
                compose(base, raw)
            if settings["cutout"] is not None:
                hard_alpha(raw, settings["cutout"])
            out, colors, note = raw, None, ""
            if cap:
                out = Path(tmp) / "quant.png"
                colors, note = self.quantize(raw, out, cap)
                if colors is None:
                    out = raw
            if self.oxipng:
                subprocess.run([self.oxipng, "-q", "-o", str(settings["level"]), "--strip", "safe", str(out)], check=True)
            cached.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(out, cached)
        meta.write_text(json.dumps({"colors": colors, "note": note}))
        return Result(t, size, cached, colors, note)

    def render(self, svg: Path, out: Path, zoom: float, w: int, h: int):
        if self.renderer == "resvg":
            cmd = ["resvg", "--zoom", str(zoom), str(svg), str(out)]
        else:
            cmd = ["inkscape", "--export-type=png", f"--export-filename={out}", "--export-area-page",
                   f"--export-width={w}", f"--export-height={h}", str(svg)]
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode != 0:
            raise RuntimeError(f"{svg}: render failed\n{p.stderr}")
        if self.verbose and p.stderr.strip():
            print(f"{svg.relative_to(ROOT)}: {p.stderr.strip()}", file=sys.stderr)

    def quantize(self, src: Path, out: Path, cap: int) -> tuple[int | None, str]:
        cmd = ["pngquant", "--force", "--strip", "--speed", str(self.q.get("speed", 1)),
               "--quality", self.q.get("quality", "0-100"), "--output", str(out)]
        if not self.q.get("dither", False):
            cmd.append("--nofs")
        p = subprocess.run(cmd + [str(cap), str(src)], capture_output=True, text=True)
        if p.returncode == 99:  # quality minimum not reached within the cap
            return None, f"kept full colour: no {cap}-colour palette meets quality {self.q['quality']}"
        if p.returncode != 0:
            raise RuntimeError(f"{src}: pngquant failed\n{p.stderr}")
        return palette_size(out), ""


def compose(base: Path, top: Path):
    """Draw `top` over `base` and write the result to `top` (family templates with `under`)."""
    from PIL import Image
    a, b = Image.open(base).convert("RGBA"), Image.open(top).convert("RGBA")
    Image.alpha_composite(a, b).save(top)


def hard_alpha(png: Path, threshold: int):
    """Cutout textures: make every pixel fully opaque or fully transparent.

    The SVG keeps true diagonals and curves; only the rendered alpha is
    snapped, so edges stay crisp at every size. PNG alpha is straight (not
    premultiplied), so edge pixels that become opaque keep their full colour.
    """
    from PIL import Image
    im = Image.open(png).convert("RGBA")
    a = im.getchannel("A").point(lambda v: 255 if v >= threshold else 0)
    im.putalpha(a)
    im.save(png)


def palette_size(png: Path) -> int | None:
    """Number of PLTE entries of an indexed PNG, read from its chunks."""
    data = png.read_bytes()
    pos = 8
    while pos < len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        kind = data[pos + 4:pos + 8]
        if kind == b"PLTE":
            return length // 3
        if kind == b"IDAT":
            return None
        pos += 12 + length
    return None


def mcmeta(cfg: dict, size: int) -> str:
    p = cfg["pack"]
    pack = {"description": p["description"].format(version=p["version"], size=size)}
    lo, hi = p["min_format"], p["max_format"]
    if lo < 65:  # clients before 1.21.9 read these instead
        pack["pack_format"] = lo
        pack["supported_formats"] = [lo, hi]
    pack["min_format"], pack["max_format"] = lo, hi
    return json.dumps({"pack": pack}, indent=2, ensure_ascii=False) + "\n"


def write_zip(pack_dir: Path, zip_path: Path):
    """Zip with sorted entries and fixed timestamps, so identical input gives identical bytes."""
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(pack_dir.rglob("*")):
            if f.is_file():
                info = zipfile.ZipInfo(f.relative_to(pack_dir).as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                z.writestr(info, f.read_bytes())


def contact_sheet(results: list[Result], out: Path, size: int):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        print("  preview skipped: Pillow not installed (pip install pillow)")
        return
    items = sorted((r for r in results if r.texture.rel.startswith("textures/block/")), key=lambda r: r.texture.rel)
    if not items:
        return
    cell, label, cols = 96, 14, 12
    rows = -(-len(items) // cols)
    sheet = Image.new("RGB", (cols * (cell + 4), rows * (cell + label + 4)), (64, 64, 64))
    draw = ImageDraw.Draw(sheet)
    for i, r in enumerate(items):
        x, y = (i % cols) * (cell + 4) + 2, (i // cols) * (cell + label + 4) + 2
        img = Image.open(r.png).convert("RGBA")
        img = img.crop((0, 0, img.width, min(img.height, img.width)))  # first frame of animations
        img = img.resize((cell, cell), Image.NEAREST)
        sheet.paste(img, (x, y), img)
        name = Path(r.texture.rel).stem
        draw.text((x, y + cell + 1), name if len(name) <= 16 else name[:15] + "…", fill=(220, 220, 220))
    sheet.save(out)
    print(f"  preview: {out.relative_to(ROOT)}")


def coverage(cfg: dict, textures: list[Texture], report: Report):
    version = cfg["build"].get("vanilla")
    listing = ROOT / "data" / "vanilla" / f"{version}.txt"
    if not version or not listing.exists():
        print(f"no vanilla list at {listing.relative_to(ROOT)}: run tools/fetch_vanilla_list.py {version}")
        return
    vanilla = set(listing.read_text().split())
    ours = {t.rel for t in textures}
    for rel in sorted(ours - vanilla):
        report.warnings.append(f"assets/minecraft/{rel}: not a texture in vanilla {version} (renamed or misspelt?)")

    print(f"\ncoverage of vanilla {version}:")
    groups = sorted({v.split("/")[1] for v in vanilla})
    for g in groups:
        total = {v for v in vanilla if v.split("/")[1] == g}
        done = len(total & ours)
        if done:
            print(f"  {g:<12} {done:>4} / {len(total):<4} {100 * done / len(total):5.1f}%")
    missing = sorted(v for v in vanilla - ours if v.startswith("textures/block/"))
    out = BUILD / "missing-block-textures.txt"
    out.write_text("\n".join(missing) + "\n")
    print(f"  missing block textures listed in {out.relative_to(ROOT)}")


def human(n: int) -> str:
    return f"{n / 1024:.1f} KiB" if n < 1024 * 1024 else f"{n / 1024 / 1024:.2f} MiB"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sizes", help="comma-separated sizes to build (default: all in pack.toml)")
    ap.add_argument("--only", help="build only textures whose path contains this glob; no zip is written")
    ap.add_argument("--preview", action="store_true", help="write contact sheets of block textures")
    ap.add_argument("--bc7", action="store_true",
                    help="check each texture after BC7 compression (as GPU-compression mods store it); "
                         "writes build/bc7-<size>x.txt and build/bc7-preview-<size>x.png")
    ap.add_argument("--clean", action="store_true", help="delete build/ and dist/ before building")
    ap.add_argument("--jobs", type=int, default=os.cpu_count(), help="parallel renders")
    ap.add_argument("-v", "--verbose", action="store_true", help="show renderer warnings")
    args = ap.parse_args()

    if args.clean:
        shutil.rmtree(BUILD, ignore_errors=True)
        shutil.rmtree(DIST, ignore_errors=True)
    cfg = load_config()
    sizes = [int(s) for s in args.sizes.split(",")] if args.sizes else cfg["build"]["sizes"]
    builder = Builder(cfg, args.verbose)
    textures, extras, hand = discover(args.only)
    generated, overridden, undrawn = generate_families(hand, args.only)
    icons, icons_undrawn = generate_icons(hand, args.only)
    generated += icons
    textures = sorted(textures + generated, key=lambda t: t.rel)
    if not textures:
        sys.exit("no textures matched")
    BUILD.mkdir(exist_ok=True)
    report = Report(warnings=builder.check_pins())
    bc7 = None
    if args.bc7:
        sys.path.insert(0, str(ROOT / "tools"))
        from bc7check import Bc7Checker, write_preview, write_report
        bc7 = Bc7Checker(CACHE, CACHE_VERSION)
        warn_psnr = cfg.get("bc7", {}).get("warn_psnr", 35.0)
    name, version = cfg["pack"]["name"], cfg["pack"]["version"]
    print(f"{name} {version}: {len(textures)} textures ({len(generated)} from families, "
          f"{len(overridden)} family outputs hand-drawn instead), {len(extras)} other files, sizes {sizes}")

    for size in sizes:
        with ThreadPoolExecutor(args.jobs) as pool:
            results = list(pool.map(lambda t: builder.build_one(t, size), textures))

        pack_dir = BUILD / "packs" / f"{size}x"
        shutil.rmtree(pack_dir, ignore_errors=True)
        for r in results:
            dest = pack_dir / r.texture.out
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(r.png, dest)
            if r.note:
                report.warnings.append(f"{size}x {r.texture.out}: {r.note}")
        for e in extras:
            dest = pack_dir / "assets" / e.relative_to(SRC)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(e, dest)
        (pack_dir / "pack.mcmeta").write_text(mcmeta(cfg, size))
        shutil.copyfile(ROOT / cfg["pack"]["icon"], pack_dir / "pack.png")

        tex_bytes = sum(r.png.stat().st_size for r in results)
        palettes = [r.colors for r in results if r.colors]
        line = f"{size:>4}x  textures {human(tex_bytes):>10}"
        if palettes:
            line += f"  avg palette {sum(palettes) / len(palettes):5.1f} colours"
        if not args.only:
            zip_path = DIST / f"{name}-{version}-{size}x.zip"
            write_zip(pack_dir, zip_path)
            line += f"  -> {zip_path.relative_to(ROOT)} ({human(zip_path.stat().st_size)})"
        print(line)
        if args.preview:
            contact_sheet(results, BUILD / f"preview-{size}x.png", size)
        if bc7:
            # Colormaps and other fixed-size textures are not atlas sprites: mods leave them alone.
            checked = [r for r in results if not builder.is_fixed(r.texture)]
            with ThreadPoolExecutor(args.jobs) as pool:
                found = list(pool.map(lambda r: bc7.check(r.texture.rel, r.png), checked))
            write_report(found, size, warn_psnr, BUILD / f"bc7-{size}x.txt")
            write_preview(found, BUILD / f"bc7-preview-{size}x.png")
            low = [f for f in found if f.psnr < warn_psnr]
            finite = sorted(f.psnr for f in found if f.psnr != float("inf"))
            median = finite[len(finite) // 2] if finite else float("inf")
            print(f"        BC7: median {median:.1f} dB, {len(low)} below {warn_psnr} dB "
                  f"-> build/bc7-{size}x.txt, build/bc7-preview-{size}x.png")

    if not args.only:
        coverage(cfg, textures, report)
    if undrawn and not args.only:
        print(f"\n{len(undrawn)} family outputs have no per-variant drawing yet, e.g. "
              f"{', '.join(Path(u).stem for u in undrawn[:4])}")
    if icons_undrawn and not args.only:
        print(f"{len(icons_undrawn)} item icons wait for their block's drawing (vanilla meanwhile): "
              f"{', '.join(Path(u).stem for u in icons_undrawn)}")
    if report.warnings:
        print(f"\n{len(report.warnings)} warning(s):")
        for w in report.warnings:
            print(f"  {w}")


if __name__ == "__main__":
    main()
