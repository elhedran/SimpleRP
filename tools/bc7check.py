"""BC7 preview check, used by `build.py --bc7`.

Shows how textures look to players whose GPU-compression mod (Tessera and
similar, see README) re-encodes the game's atlases as BC7. Each built texture
is prepared the way such a mod prepares it (the colour of fully transparent
texels is bled in from visible neighbours), encoded and decoded again with
bc7enc from bc7enc_rdo, the encoder family Tessera bundles, and compared
with the original on the pixels a player can see.

bc7enc here is built without the optional ISPC encoder, so it uses BC7 modes
1/5/6/7 only. Tessera's encoder is at least as good, so the check errs on the
side of caution: a texture that passes here will look at least as good in game.
"""
import hashlib
import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


@dataclass
class Bc7Result:
    name: str     # path below assets/minecraft/
    png: Path     # the texture as built
    decoded: Path  # after BC7 encode and decode
    psnr: float   # dB over visible texels, weighted by alpha; inf if lossless
    max_err: int  # largest per-channel colour error on a visible texel
    alpha_err: int  # largest alpha error on any texel


def bleed(rgba: np.ndarray) -> np.ndarray:
    """Give fully transparent texels the average colour of their visible neighbours, repeatedly,
    so BC7 tiles at cutout edges hold one colour ramp instead of the hidden colours."""
    known = rgba[..., 3] > 0
    if known.all() or not known.any():
        return rgba
    rgb = rgba[..., :3].astype(np.float32)
    while not known.all():
        total = np.zeros_like(rgb)
        count = np.zeros(known.shape, np.float32)
        for shift in ((1, 0), (-1, 0), (0, 1), (0, -1)):  # textures tile, so wrapping is right
            k = np.roll(known, shift, (0, 1))
            total += np.roll(rgb, shift, (0, 1)) * k[..., None]
            count += k
        new = ~known & (count > 0)
        rgb[new] = total[new] / count[new, None]
        known |= new
    out = rgba.copy()
    out[..., :3] = np.round(rgb).astype(np.uint8)
    return out


class Bc7Checker:
    def __init__(self, cache: Path, cache_version: int):
        self.exe = shutil.which("bc7enc")
        if not self.exe:
            raise SystemExit("error: --bc7 needs bc7enc on PATH (run tools/install-deps.sh)")
        # The binary's own hash keys the cache: a different build re-checks everything.
        self.salt = hashlib.sha256(Path(self.exe).read_bytes()).hexdigest() + str(cache_version)
        self.cache = cache / "bc7"

    def check(self, name: str, png: Path) -> Bc7Result:
        key = hashlib.sha256(png.read_bytes() + self.salt.encode()).hexdigest()
        decoded = self.cache / key[:2] / f"{key}.png"
        meta = decoded.with_suffix(".json")
        if decoded.exists() and meta.exists():
            return Bc7Result(name, png, decoded, **json.loads(meta.read_text()))

        src = np.asarray(Image.open(png).convert("RGBA"))
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            Image.fromarray(bleed(src)).save(t / "in.png")
            p = subprocess.run([self.exe, "-q", "-u4", str(t / "in.png"), str(t / "out.dds"), str(t / "out.png")],
                               capture_output=True, text=True)
            if p.returncode != 0 or not (t / "out.png").exists():
                raise RuntimeError(f"{png}: bc7enc failed\n{p.stdout}{p.stderr}")
            rgb = np.asarray(Image.open(t / "out.png").convert("RGB"))
            alpha_png = t / "out_alpha.png"
            alpha = (np.asarray(Image.open(alpha_png).convert("L")) if alpha_png.exists()
                     else np.full(rgb.shape[:2], 255, np.uint8))
        dec = np.dstack([rgb, alpha])

        weight = src[..., 3].astype(np.float64) / 255
        diff = src[..., :3].astype(np.float64) - dec[..., :3]
        visible = weight > 0
        mse = (diff ** 2 * weight[..., None]).sum() / max(weight.sum() * 3, 1e-9)
        psnr = float("inf") if mse == 0 else 10 * np.log10(255 ** 2 / mse)
        stats = {
            "psnr": round(psnr, 2) if psnr != float("inf") else psnr,
            "max_err": int(np.abs(diff[visible]).max()) if visible.any() else 0,
            "alpha_err": int(np.abs(src[..., 3].astype(int) - dec[..., 3]).max()),
        }
        decoded.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(dec.astype(np.uint8)).save(decoded)
        meta.write_text(json.dumps(stats))
        return Bc7Result(name, png, decoded, **stats)


def write_report(results: list[Bc7Result], size: int, warn_psnr: float, out: Path):
    rows = sorted(results, key=lambda r: r.psnr)
    lines = [f"BC7 check, {size}x: PSNR over visible texels (higher is better; above about 40 dB the",
             f"difference is hard to see). Textures below {warn_psnr} dB are marked with *.", "",
             f"{'':2}{'PSNR dB':>8} {'max err':>8} {'alpha err':>10}  texture"]
    for r in rows:
        mark = "*" if r.psnr < warn_psnr else ""
        lines.append(f"{mark:2}{r.psnr:>8.1f} {r.max_err:>8} {r.alpha_err:>10}  {r.name}")
    out.write_text("\n".join(lines) + "\n")


def write_preview(results: list[Bc7Result], out: Path, count: int = 24):
    """Worst textures first: original | after BC7 | difference x4, on a grey background."""
    rows = sorted(results, key=lambda r: r.psnr)[:count]
    if not rows:
        return
    cell, label, pad = 96, 14, 4
    sheet = Image.new("RGB", (3 * (cell + pad) + 200, len(rows) * (cell + pad) + label), (64, 64, 64))
    draw = ImageDraw.Draw(sheet)
    for i, title in enumerate(("built", "after BC7", "difference x4")):
        draw.text((i * (cell + pad) + 2, 1), title, fill=(220, 220, 220))
    for row, r in enumerate(rows):
        y = label + row * (cell + pad)
        orig = Image.open(r.png).convert("RGBA")
        dec = Image.open(r.decoded).convert("RGBA")
        a = np.asarray(orig).astype(int)
        b = np.asarray(dec).astype(int)
        d = np.clip(np.abs(a[..., :3] - b[..., :3]) * 4 * (a[..., 3:] > 0), 0, 255).astype(np.uint8)
        diff = Image.fromarray(np.dstack([d, np.full(d.shape[:2], 255, np.uint8)]))
        for col, img in enumerate((orig, dec, diff)):
            img = img.crop((0, 0, img.width, min(img.height, img.width))).resize((cell, cell), Image.NEAREST)
            sheet.paste(img, (col * (cell + pad) + 2, y), img)
        draw.text((3 * (cell + pad) + 6, y + cell // 2 - 10), f"{Path(r.name).stem}\n{r.psnr:.1f} dB",
                  fill=(220, 220, 220))
    sheet.save(out)
