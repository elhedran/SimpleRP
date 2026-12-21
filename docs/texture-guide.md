# Texture guide

How to draw SimpleRP textures so they stay small as files and survive GPU
compression. It is written as rules a person or an AI can follow; the
checklist at the end is the short version.

## Background: what happens to a texture

1. The SVG is rendered at 16, 32, 64 and 128 px per block, reduced to a small
   palette (32–96 colours, see `pack.toml`) and saved as PNG. This decides the
   **download size**.
2. In the game every texture is unpacked to full colour, 4 bytes per pixel.
   Only the **resolution** decides video memory.
3. Players with a GPU-compression mod such as Tessera (see README) get the
   game's textures re-encoded as **BC7**: the image is cut into 4×4-pixel
   tiles, and each tile is stored as one or two (sometimes three) straight
   colour ramps, each pixel picking a point on its ramp. A tile whose colours
   all lie on one or two ramps compresses almost perfectly. A tile with many
   unrelated colours is forced onto ramps that don't fit, and blurs or
   shifts colour.

Rules 1–4 below are what BC7 needs. They also make PNGs smaller and keep the
palette reduction clean, because the same things (few colours, smooth ramps)
help all three steps.

## Units

A block is a 128×128 canvas. At 16x one pixel is 8 units, and one BC7 tile is
32×32 units. At 128x a pixel is 1 unit and a tile is 4×4 units. Design for
16x first: it is the size where detail is lost and tiles are largest.

## Rules

### 1. Few hues per area

- Keep a texture to about **3 hue families** (for example: dark wood, light
  wood, iron), each a short ramp of lightness.
- Within any 32×32-unit area, aim for at most **two** hue families. Where
  three regions of different hues meet, move the junction so two of them
  share a ramp (e.g. outline in a darker shade of the fill, not black plus a
  third colour).
- Multi-hue details (a flower's petals, centre and leaves) are fine, but keep
  each part at least 32 units across and each in one hue.

### 2. Gradients: one hue at a time

- A gradient within one hue (light to dark brown), or between two colours,
  is a single ramp: it is the cheapest thing BC7 can store. Keep the
  soft, feathered gradients of natural materials (dirt, sand, grass).
- Avoid gradients that pass through a third colour over a short distance
  (red → yellow → green in 30 units).
- Radial gradients are fine for BC7 but band first under the palette cap;
  prefer linear or feathered shapes, or give the texture its own cap in
  `pack.toml` and check the preview.
- Blur (feGaussianBlur, std-dev about 3) between two areas of the same hue
  family is ideal: it is a ramp.

### 3. No noise, no speckle, no dithering

- Don't add random specks of different colours for "texture". If a surface
  needs grain, vary only lightness within one hue, in shapes at least 8 units
  across.
- Don't dither: it puts unrelated colours side by side in every tile.

### 4. Transparency: all or nothing

- **Cutout textures** (leaves, flowers, plants, crops, saplings, rails,
  clear glass and pane edges): every pixel fully opaque or fully transparent.
  The game draws a cutout pixel completely or not at all, so soft alpha edges
  only add colours and push BC7 into its weaker alpha modes. Turn off edge
  antialiasing of alpha where the editor allows, or use shapes whose edges
  fall on the 8-unit pixel grid.
- Behind transparent pixels of **leaves**, paint a dark leaf colour (one shape
  under everything, at opacity 1, clipped away by the cutout). With Fast
  graphics the game draws leaves opaque and shows those hidden pixels.
- **Translucent textures** (stained glass, ice, slime, honey): keep alpha
  uniform across each region and change colour, not alpha, for detail.
  Don't combine an alpha gradient with a colour gradient in the same area.

### 5. Detail size

- Smallest feature: **8 units** (one pixel at 16x). Lines thinner than that
  vanish or turn into blur at 16x.
- Text, tiny symbols and fine hatching are lost at 16x; draw them as a few
  bold shapes or leave them out. "If in doubt, do less."
- Flat, simple blocks (terracotta, glass pane tops, plain stone) look the
  same at 16–32 px as at 128 px; keep them that simple on purpose.

### 6. Consistency across a family

- Variants (16 dye colours, wood types, ore on stone and deepslate) share
  one drawing and differ only in colours, taken from the family palette in
  `src/templates/palette.svg`. This keeps the family consistent and makes new
  variants a recolour.

### 7. Animation

- Use as few frames as the motion needs; every frame follows the same rules.
  Frames go in a vertical strip (a 128×512 canvas is 4 frames) with a
  `<name>.png.mcmeta` file next to the SVG.

### Worked example: the bookshelf

`bookshelf.svg` was redrawn on the grid. Every spine edge is a multiple of
8 units (books are 8 or 16 wide, tops at y 8, 16, 24…), each 32-unit column
holds one book hue, and labels are a lighter band of their own book rather
than a separate grey. At 16x its BC7 score went from 25.2 to 29.9 dB and at
128x the PNG from 1.5 KB to 1.0 KB. It stays below 35 dB at 16x because
every 4×4 tile there also holds the wooden frame and the dark back: some
textures can't reach the target at 16x, and that is acceptable when the
cause is structure, not detail.

## SVG file rules (any editor)

- Canvas exactly `width="128" height="128"` with `viewBox="0 0 128 128"`
  (taller only for animation strips). Nothing outside the canvas.
- Only vector content: paths and shapes, solid fills, linear/radial gradients,
  feGaussianBlur. No embedded or linked raster images, no `<text>`, no
  external references (fonts, files on your own computer).
- File name and folder exactly as the vanilla 1.21.11 texture it replaces:
  `src/assets/minecraft/textures/block/<name>.svg`. The build warns about
  names vanilla doesn't have; `build/missing-block-textures.txt` lists the
  ones still to draw.
- Start from `src/templates/block.svg` when the editor can open it.

## Checking your work

```
python3 build.py --sizes 16,128 --only 'block/<name>' --preview
```

Look at `build/preview-16x.png` and `build/preview-128x.png`: the 16x one
shows lost detail, the 128x one shows banding from the palette cap.

Then check GPU compression:

```
python3 build.py --sizes 16,128 --only 'block/<name>' --bc7
```

`build/bc7-16x.txt` gives the texture's PSNR after BC7 (aim for 35 dB or more
at 16x, 40 or more at 128x) and `build/bc7-preview-16x.png` shows where it
changed. The current worst offenders, at 16x, are multi-hue plants (rose bush,
peony, blue orchid, azure bluet) and the gem ores: all many hues in a small area, rule 1. Cutout plants also show
alpha errors of 30–60 because their edges are soft, rule 4.

## Checklist

- [ ] 128×128 canvas, vanilla file name, vector only (no images, text, links)
- [ ] About 3 hue families; at most 2 in any 32×32-unit area
- [ ] Gradients within one hue or between two colours; blur between shades of one hue
- [ ] No speckle, noise or dithering
- [ ] Cutout textures: alpha only fully on or off; leaves have a dark colour behind
- [ ] Translucent textures: flat alpha per region
- [ ] Nothing smaller than 8 units
- [ ] Variants take colours from the family palette
- [ ] Previewed at 16x and 128x, and `--bc7` at or above 35 dB at 16x
