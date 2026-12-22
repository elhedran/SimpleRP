# Simple Resource Pack

An SVG based texture pack for vanilla Minecraft. The goal is high resolution
and easy to extend.

Every texture is drawn as an SVG and rendered at 16, 32, 64 and 128 pixels per
block. Flat colours and a reduced palette keep the files small at every size.

Targets **Minecraft Java Edition 1.21.11** (resource pack format 75). Textures
the pack doesn't cover fall back to vanilla.

# License

All SVG's in this pack are provided under the [GPL]. The intent is that if
someone improves an SVG source image it makes it back here, but whatever anyone
does with the rendered images is up to them so long as there is a  link back to
here.

# Editing

If you wish to contribute, please grab a copy of the Open Source vector editing program, [Inkscape]. This is the tool used to edit the svg's.

Read [docs/texture-guide.md](docs/texture-guide.md) before drawing: it has the
style rules, the rules that keep textures clean under GPU compression (BC7),
and a checklist.

Start new textures from `src/templates/block.svg`: a 128×128 canvas with the
16-pixel grid (a guide, not a rule: draw for 128x). Colours shared across textures are in `src/templates/palette.svg`.

# Design Approach

This is evolving but so far we have:

- Soft color gradients (feather, std-dev 3, use xml-editor to change) for natural materials (sand, dirt, grass)
- Hard color edges for manufactured 'In Base' materials (panel, bricks, furnace)
- Minimal detail.  If in doubt, do less (less, gradient, less objects, etc)
- Curves where possible. Slight curve on wood panel edges for example.
- Minimal palette - feathered edges excepted. (2026: shading within one hue
  is fine and preferred for minerals and metal; see docs/texture-guide.md.)

# Layout

```
pack.toml                 pack name, version, formats, sizes, palette caps
build.py                  the build
src/assets/minecraft/     sources, laid out exactly like the pack
src/pack.png              pack icon
src/templates/            starting canvases, the shared palette, family templates
src/families/<name>.toml  families: one template drawing, coloured per variant
src/legacy/               textures with no 1.21 equivalent, kept for reference
data/vanilla/<ver>.txt    vanilla texture names, for coverage and name checks
tools/                    helper scripts and pinned tool versions
```

A source at `src/assets/minecraft/textures/block/oak_planks.svg` becomes
`assets/minecraft/textures/block/oak_planks.png` in the pack, so a file must be
named exactly like the vanilla texture it replaces. The build warns about any
name that isn't in the vanilla list. Other files under `src/assets` are copied
unchanged: put an animation's `<name>.png.mcmeta` next to its SVG.

A texture can have a simpler drawing for low resolutions: `<name>@16x.svg` next
to `<name>.svg` is used for the 16x pack (`@32x` for 32x and below, and so on;
the smallest fitting one wins). Use it when a pattern that suits high res turns
to mush or a checkerboard at 16x.

A block SVG is 128×128 user units; a larger canvas is scaled in proportion
(e.g. a 128×512 SVG becomes a 4-frame animation strip). Colormaps
(`textures/colormap/`) are read by the game at a fixed 256×256, so they are
rendered at their own size and never quantised.

# Families

Blocks that differ only in colour are drawn once. A family file in
`src/families/` names template SVGs (in `src/templates/<family>/`), the
colours each template is drawn in (`[slots]`), and a colour set per variant;
the build swaps the colours and renders one texture per variant and template.
`src/families/wood.toml` generates planks, log tops, stripped logs and
stripped log tops for all eleven tree and fungus woods from four drawings,
bark log sides in a style per wood (see the guide's Bark section),
a door and trapdoor design per wood, and shelves for every wood and bamboo
(the shelf template is a 256-unit face atlas, rendered at twice block size).
`src/families/dye.toml` generates wool, concrete, concrete powder, candles
(unlit and lit), shulker box particles and the shulker entity textures (the
placed box, on vanilla's 64x64 entity layout) in the 16 dye colours, plus the
undyed candle and shulker box (carpets use the wool texture). A template can
`skip` variants, and a variant only needs the colours its templates use.
`src/families/ore.toml` draws each ore's mineral once and renders it over a
host texture (`under`), so stone and deepslate ores share their deposits.
`src/families/ground.toml` draws the dirt variants and grassy sides over dirt
the same way.
`src/families/copper.toml` generates the copper block, cut, chiseled and
grate, door, trapdoor, bars, chain, bulb (four states), lantern (animated)
and lightning rod in all four oxidation stages (waxed blocks use the same
textures).
`src/families/sand.toml` renders the original sand and sandstone drawings
as they are and, for red sand, moves every colour in them by one shift
(`recolour = { from, to }` on a variant, done in OKLab), so drawings with
many shades need no slot list.
`src/families/nether.toml` makes red nether bricks from the original nether
bricks and the warped wart block from the nether wart block, `src/families/moss.toml` makes pale moss from the moss block, `src/families/torch.toml` makes the torch, soul torch and copper torch from one drawing, `src/families/campfire.toml` makes the lit campfire logs and fires, `src/families/respawn_anchor.toml` makes the respawn anchor sides over obsidian, `src/families/iron.toml` draws the lantern, soul lantern and iron door, trapdoor, bars and chain (mostly with the copper templates), `src/families/creaking.toml` draws the creaking heart's seam over the generated pale oak log (an `under` of the form `generated:<path>` names another family's output), `src/families/colormap.toml` makes the dry_foliage colour map from the foliage
map the same way, and `src/families/metal.toml` recolours the copper block drawing into the iron,
gold and netherite blocks the same way.
`src/families/coral.toml` draws each coral species' block, plant and fan
once (like the doors, a drawing per species) and renders it alive in the
species' colours and dead in one grey.

- To add a variant (a new wood), add a `[variant.<name>]` with its colours.
- To change a part for every variant, edit its template (drawn in the slot
  colours, so it opens looking like oak).
- To give one variant its own drawing, put a hand-drawn SVG at the output
  path in `src/assets`; it replaces the generated one (birch's log top does).
- To add a part, add a `[template.<part>]` with its SVG and output pattern.
- When each variant needs its own design but should keep the family colours
  (wood doors and trapdoors), put `{name}` in the template's `svg` path; each
  variant then uses its own drawing, still in the slot colours. Variants
  without a drawing yet are listed at the end of the build.

Generated SVGs are written to `build/generated/` and never committed.

# Item icons

Items are left to vanilla, except where a vanilla icon would clash with a block
this pack redraws: door, lantern and candle icons are laid out from the block
drawings by `src/icons.toml` (parts of block textures, by model UV, placed on a
16×16 icon), so they always match their blocks.

# Building

Needs Python 3.11+, [resvg] and [pngquant]. [oxipng] is optional and makes
the files a little smaller; Pillow is needed only for `--preview`, and
bc7enc from [bc7enc_rdo] plus numpy only for `--bc7`.

Tool versions are pinned in `tools/versions.env`, Python packages in
`requirements.txt`, and CI's Python in `.python-version`. To install exactly
those (Rust from [rustup] is needed for pngquant, and on non-Linux-x86_64
machines for all three):

```
tools/install-deps.sh            # into ~/.local/bin, or pass another directory
```

The build warns if an installed tool differs from its pin, since the output
may then differ from a CI build.

```
python3 build.py              # all sizes, zips in dist/
python3 build.py --preview    # also contact sheets in build/preview-<size>x.png
python3 build.py --sizes 16 --only 'block/oak_*' --preview   # quick iteration
python3 build.py --bc7        # also check textures after BC7 GPU compression
make                          # same as build.py --preview
```

`--bc7` shows what players see with a GPU-compression mod such as
[Tessera] (see "Video memory"): each texture is compressed to BC7 and back,
and `build/bc7-<size>x.txt` lists them worst first with their PSNR (above
about 40 dB the change is hard to see; below `warn_psnr` in `pack.toml` they
are marked). `build/bc7-preview-<size>x.png` shows the worst ones beside the
original with the difference enlarged. Textures that score low usually break
a rule in [docs/texture-guide.md](docs/texture-guide.md): many hues close
together, speckle, or soft alpha on cutout textures.

The pipeline is: render each SVG with resvg (set `renderer = "inkscape"` in
`pack.toml` to use Inkscape 1.x instead), reduce it to a palette of at most N
colours with pngquant, recompress with oxipng, then write one zip per size.
Renders are cached in `build/cache`, so a rebuild only redoes what changed.

Palette caps per size are in `pack.toml` under `[quantize]`. Lower caps mean
smaller files but can band smooth gradients; give a texture that needs more
colours its own cap under `[quantize.overrides]`. Dithering is off: it adds
noise to flat fills.

Each build prints how many vanilla textures the pack covers and writes the
missing block textures to `build/missing-block-textures.txt`.

Pushing to GitHub builds the packs in Actions (download them from the run's
artifacts). Pushing a tag `vX.Y.Z` also publishes them as a release; bump
`version` in `pack.toml` to match first.

# Video memory

Minecraft keeps every texture uncompressed on the graphics card (4 bytes per
pixel), whatever the PNG file looks like, so the palette reduction above makes
the download smaller but not the game's video memory. Resolution is what
counts there: 64x uses a quarter of the video memory of 128x.

For less video memory, players can add the client-side mod [Tessera] (Fabric
or NeoForge, Minecraft 1.21–1.21.11 and 26.1–26.3; it needs [Celeris]). It
re-encodes the game's texture atlases into the compressed formats graphics
cards read directly (BC7 or BC1, ASTC on ARM), up to 75% smaller. Flat fills
and smooth gradients, this pack's style, are what those formats keep best.
The pack works the same without it. Tessera is a young project (0.x releases
since late 2026); report problems with it to its own issue tracker.

# Updating to a new Minecraft version

1. `python3 tools/fetch_vanilla_list.py <version>` and set `vanilla` in
   `pack.toml`.
2. Set `min_format`/`max_format` in `pack.toml` to the new pack format.
3. Build: any texture vanilla renamed shows up as a warning. Rename the SVG
   with `git mv` to keep its history.

[Inkscape]: https://inkscape.org/
[resvg]: https://github.com/linebender/resvg
[pngquant]: https://pngquant.org/
[oxipng]: https://github.com/oxipng/oxipng
[rustup]: https://rustup.rs
[bc7enc_rdo]: https://github.com/richgel999/bc7enc_rdo
[Tessera]: https://github.com/bichal/Tessera
[Celeris]: https://github.com/bichal/Celeris
[GPL]: https://www.gnu.org/copyleft/gpl.html
