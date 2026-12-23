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
32×32 units. At 128x a pixel is 1 unit and a tile is 4×4 units.

**Design for 128x.** High resolution is the point of the pack (owner's
decision: "there is no point in going high res if we always do blocks").
Draw true shapes: diagonals stay diagonal, curves stay curved, with crisp
edges (solid fills, no blur across a shape's outline). Don't step shapes onto
the 8-unit grid to suit 16x or BC7; 16x is the low-end fallback and may lose
fine detail. Check it still reads at 16x, but don't draw for it. The 8-unit
grid is still used where the owner chose it for the look (rows of objects,
rule 8) and for straight structural edges (frames, panels), where it costs
nothing.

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

Shading is cheap; flat colour is not required. The owner's decision, from
the ore redraw: flat fills were meant to keep files and memory small, but
BC7 stores a ramp within one hue almost as cheaply as a flat colour (faceted
iron ore scored higher than the flat version), and the palette cap only
affects download size. Shade materials that would look flat otherwise
(minerals, metal, gems) within their own ramp; keep flat fills where the
material really is flat (concrete, terracotta).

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
    The build does this: list the texture under `[alpha] cutout` in
  `pack.toml` and its rendered alpha is snapped to 0 or 255, so draw the
  edges as true shapes (diagonal, curved) and they stay crisp at every size.
  Leave out cutouts with lines thinner than 8 units (glass): snapped, such
  lines break into fragments at 16x.
- Behind transparent pixels of **leaves**, paint a dark leaf colour (one shape
  under everything, at opacity 1, clipped away by the cutout). With Fast
  graphics the game draws leaves opaque and shows those hidden pixels.
- **Translucent textures** (stained glass, ice, slime, honey): keep alpha
  uniform across each region and change colour, not alpha, for detail.
  Don't combine an alpha gradient with a colour gradient in the same area.

### 5. Detail size

- Details down to about **4 units** (4 px at 128x) are fine; they soften at
  16x and that is accepted. The shape that makes a texture recognisable
  (a door's window, a log's rings) should be at least 8 units so it still
  reads at 16x.
- Text and fine hatching stay out: they turn into noise at every size below
  128x and cost BC7 tiles. "If in doubt, do less."
- Flat, simple blocks (terracotta, glass pane tops, plain stone) look the
  same at 16–32 px as at 128 px; keep them that simple on purpose.

### 6. Consistency across a family

- Variants (16 dye colours, wood types, ore on stone and deepslate) share
  one drawing and differ only in colours. Draw the shared drawing once as a
  family template (README, "Families"): `src/templates/<family>/<part>.svg`,
  using only the family's slot colours from `src/families/<family>.toml`
  (the wood templates use oak's light, dark, bark and stripped). Any colour
  that isn't a slot stays the same in every variant.
- A template must look right in every variant, not only the one it is drawn
  in: check the family sheet at 128x and 16x for the darkest and lightest
  variants (dark oak and pale oak for wood) before committing.

### 7. Animation

- Use as few frames as the motion needs; every frame follows the same rules.
  Frames go in a vertical strip (a 128×512 canvas is 4 frames) with a
  `<name>.png.mcmeta` file next to the SVG.

### 8. Rows of objects (books, bottles, planks, bricks)

These are the owner's art-direction decisions, from reviewing the bookshelf.
They apply to any texture made of a row of similar objects.

- **Snap every object to the grid.** Edges on multiples of 8 units, so each
  object is whole pixels at 16x. Arbitrary widths (6, 11, 13, 19 units) blur
  into mixed colours at 16x.
- **Fill the row edge to edge.** No background showing in gaps between
  neighbours; background shows only above shorter objects. Separate
  neighbours by colour and by each object's own shading, not by gaps.
- **Neighbours of the same colour must be the same size.** A short and a tall
  object of one colour side by side read as one stepped shape. Change colour
  between neighbours instead.
- **Prefer fewer, wider objects** (16, 24 or 32 units) over thin ones when
  that keeps the rules above. 8-unit objects are one pixel at 16x and read as
  lines. Losing thin objects is an acceptable price.
- **Highlights and labels are a lighter band of the object's own colour**
  (white at about 35% opacity), not grey and not a darker band. A darker band
  scores slightly better under BC7 but was rejected on looks.
- Aim for at most two objects per 32-unit column.

### Worked example: the bookshelf

`bookshelf.svg` follows rule 8: books 16, 24 or 32 units wide filling each
shelf, tops at y 8, 16 or 24 within a shelf, neighbours always a different
colour, light labels at varied heights.

Measured along the way (BC7 PSNR at 16x / 32x / 128x, and 128x PNG size):

| Version | 16x | 32x | 128x | PNG |
|---|---|---|---|---|
| Original, off-grid spines | 25.2 dB | – | – | 1.5 KB |
| On grid, one hue per column, dark gaps, thin books | 29.9 dB | 45.1 dB | 61.7 dB | 1.0 KB |
| Current: rule 8 (no gaps, no thin books) | 27.6 dB | 49.8 dB | 63.0 dB | 1.0 KB |

Rule 8 costs a little at 16x (two book colours per tile, against the dark
back and frame) and gains from 32x up. The owner chose the look over the
16x number. At 16x every 4×4 tile also holds the wooden frame, so no
bookshelf drawing reaches 35 dB there; that is acceptable when the cause is
structure, not detail.

### Decision: doors and trapdoors have a design per wood

A single door design recoloured per wood was tried and rejected: in vanilla
the door and trapdoor are each wood's signature, so the style must differ,
not only the colour. Each wood has its own drawings in
`src/templates/wood/doors/<wood>/`, drawn in the wood family's slot colours
(oak's), so the family colour table still applies. Iron fittings are fixed
greys (#5a5a5a, #8c8c8c). Doors and trapdoors are cutouts (`[alpha]` in
`pack.toml`), so windows can be any shape: acacia's diamonds are true
diagonals, not 8-unit steps (earlier stepped and checkerboard versions were
rejected). Draw dark bars around a hole 2 units wider than the hole's mask,
so the antialiased edge left after the alpha snap is solid bar colour, not a
light fringe.

| Wood | Door | Trapdoor |
|---|---|---|
| Oak | Two windows over a tall raised panel, handle | Frame with 2×2 windows |
| Spruce | Four equal boards, iron straps with rivets every 64 units, no window | Boards with two iron straps |
| Birch | Two pale panels perforated with square holes every 32 units | Frame with a 3×3 grid of holes |
| Jungle | Diagonal lattice window (true 45° bars every 24 units) over a panel with the same lattice carved in, continuous across the join | Double frame around a lattice window |
| Acacia | Horizontal slats every 32 units; a diamond window ringed in dark, the same ring as an inlay below | Slats with a ringed diamond window |
| Dark oak | Heavy 16-unit frame, one small square window, a thick rail across the lower half | Heavy frame with one small window |
| Mangrove | Vertical boards; a window split by an X of bars over an X-braced lower panel | Heavy frame and X brace, four triangular openings |
| Cherry | Curves: an arched window with a sill over a five-petal blossom carved into the panel | Five round petal holes in a disc |
| Pale oak | Sparse: two tall narrow round-ended slot windows, continued below as thin grooves | Three slot windows |
| Crimson | Organic: round pores of different sizes ringed in dark, branching veins carved into the panel | Five pores |
| Warped | Twisted: chevron bars across the window, the same chevrons carved below | Chevron-barred window in a double frame |

Patterns that cross from the door's top half to its bottom half keep one
spacing across the join (straps, holes), so the door reads as one piece.

### Dye colours (wool, concrete, candles, shulker boxes)

`src/families/dye.toml` holds one colour per material per dye, close to
vanilla's average colour for that block. Each template is drawn in white's
colour and shaded only with white and black overlays (opacity 0.05–0.16), so
every variant is a single hue ramp and the same drawing works from white to
black. Patterns repeat or are wrapped across the edges so blocks tile:

- Wool: knitted stockinette, rows of V stitches 16 units wide. At 16x it
  reads as fine horizontal ribs.
- Concrete: flat, with four large blurred patches kept faint enough not to
  show a repeat when tiled.
- Concrete powder: about 90 round grains 3–7 units across, lighter and
  darker than the base.
- Candles: the model uses only the left 16 units of the texture (wick at
  y 40–48, top 48–64, the four sides 64–112, bottom 112–128); the rest is
  transparent and candles are cutouts. Each side has a highlight stripe, a
  shadow edge and a wax drip. Lit candles have a flame-coloured wick, a
  melted pool on top and a glow down the side in **white**, not yellow: a
  warm glow over blue or purple wax mixes a third hue and failed BC7. Keep
  the flame to one warm colour on the dark wick (a white tip as well dropped
  32x below 35 dB).
- Shulker box (block texture): break particles only; the placed box uses
  `textures/entity/shulker/`. A darker rim, the lid seam and a lighter lid.

### Decision: copper patina grows stage by stage

`src/families/copper.toml`: one drawing per part (block, cut, chiseled,
grate), shaded with white/black overlays. Patina is three nested layers of
irregular blobs, wrapped so blocks tile: p1 spots inside p2 patches inside p3
areas. Each layer is its own slot (near-identical copper shades in the
template), so the colour table decides how far the patina has spread:
exposed turns p1 green (spots), weathered p1–p3 (most of the block, some
brownish metal left), oxidized is green throughout with p1/p2 a shade apart.
The owner chose this over a plain recolour (every layer the stage's average
colour), which was cleaner and scored better under BC7 but showed no
corrosion spreading. Colours are vanilla's averages.
Weathered's metal is nudged toward grey-green (#868a70) to keep the grate's
tiles nearer one ramp; it still scores 34.5 dB at 32x.

Copper doors, trapdoors, bars and chains use the same patina layers. The door
is a riveted plate with a round porthole (vanilla's X-braced window is too
close to the mangrove door). Bars: the models use the texture's halves as
pane sides and x 56–72 as the post and its caps, so the post rod is there and
half rods sit at both edges; S-scrolls fill each half. Chain: the model uses
only x 0–24 and 24–48, full height, as two crossed planes; links repeat every
64 units so the chain tiles vertically.

Bulbs: a framed plate with a round lens split by a copper cross. Lit lenses
glow in fixed warm colours (the light is the same at every stage); powered
bulbs show a red dot in a dark hub. The dark hub matters: a red dot set
straight on the green cross put three hues in one tile and dropped 32x below
35 dB. Lanterns: three animation frames (128×384 canvas, `.png.mcmeta` in
`src/assets`); the model uses the cap sides (x 8–40, y 0–16), body sides
(x 0–48, y 16–72), top/bottom (x 0–48, y 72–120) and a handle column
(x 88–112, y 8–96) of each frame. The flame is copper's green and flickers
between frames. Lightning rod: head x 0–32, y 0–32; shaft x 0–16, y 32–128.
`lightning_rod_on` stays plain white, as in vanilla.

Torches (`src/families/torch.toml`, drawing `src/templates/torch/torch.svg`, first drawn
as the copper torch): the torch model uses only
x 56–72, flame head y 48–64 and shaft y 64–128, and the item icon is the whole
texture, so nothing else is drawn. Shaft in oak plank colours with a copper
band; the flame head is a solid square of flame colour with a round lighter glow and a
pale core set a little off centre (down and to the lit left; owner's choice). Owner rules: the head is a cube whose faces all sample that
square, so it must have no transparency (a rounded flame shape left see-through corners
that broke the cube into four petals in 3D), and its pattern must read from every side,
top included, so nothing pointed or directional (an upward flame tongue looked wrong
from above). The same holds for any small cuboid in a model: fill every face
region it samples edge to edge, with a pattern that suits every face. The torch and soul torch are the same drawing with their own band and flame: a coal band
(#5a5652) and orange flame, a soul soil band (#6a5442) and cyan flame. A dark band under
the bright flame cost BC7 quality, so the coal band is lighter than real coal; with the solid head all three pass (36.5-37.9 dB at 32x). The redstone torch can
follow the same layout.

Campfires (`src/families/campfire.toml`, drawings `src/templates/campfire/`; unlit log
`campfire_log.svg`; generator kept outside the repo): the log atlas holds, in units, the
log sides y 0–32 (logs lie along x), the log end x 0–32 y 32–64, the log undersides
x 32–128 y 32–64, the ash bed y 64–112 (top of the base) and its edge y 120–128. The bark
is the oak furrowed plates on their side, long and low; the end is oak's rings. Lit logs
(4 frames, vanilla's interpolated mcmeta) char the furrows and glow in seams along the
lower edges and embers in the ash, brightening and fading; the fire (8 frames, cutout)
is five tongues of three colours swaying and rising. The soul campfire swaps the glow
slots for cyan. The logs' glow peaks one step below the fire's near-white core: white
on bark cost BC7 quality. The soul lit log stays at 34.4 dB at 32x (cyan on brown and
grey; no glow or scorch colour tried reached 35).

Stonecutter and grindstone (hand files; generator kept outside the repo): smooth stone
(#a9a9a9 with the smooth stone bevel) in both. The stonecutter's top has the saw slot
(x 8–120) and dark iron corner brackets; its side (the model shows y 56–128) is an oak
frame, top rail and corner legs, round a stone panel; the saw (3 frames, cutout) is an
iron disc with 12 large teeth turning a third of a tooth per frame, centred on y 128.
The grindstone's wheel face (x 0–96 y 0–96) is a round stone on a darker square filled
to the edges, with a groove ring and lit upper-left rim; its rim (x 0–64 y 0–96) is
scored across with darker edges; the pivots are dark oak (end x 0–48, sides x 48–80);
the legs are vanilla's dark oak log, which is ours.

Tinted glass (`tinted_glass.svg`): the owner's black stained glass drawing with a dark
smoky amethyst wash (#261e2e) at about 0.8 opacity, near opaque since tinted glass blocks
light, and an amethyst frame (#6e5a80); the usual dark frame vanished against the wash.

Lodestone (hand files): the chiseled stone bricks ramp as a bevelled panel bound by a
riveted netherite (#4a4446) band round the middle (y 48–80); the top is a netherite frame
round a stone centre. Owner choice over a plate and a frame: a first draft's tilted
netherite diamond with a compass needle looked crooked, broke into steps at 16x, and the
needle was a symbol stuck on the block. Bell: the bell seen in the world is the entity `entity/bell/bell_body` (vanilla's
32x32 layout at 8 units a texel, 256 canvas: body crown x 48–96 y 0–48, body sides y 48–104,
lip top x 64–128 y 104–168, mouth x 128–192 y 104–168, lip sides y 168–184), in the gold
block's colours with a lit left band per face. The block textures `bell_top/side/bottom`
only give particles (`bell_bottom`) and match it; `bell_side` is a bell outline (cutout).

### Decision: workstations are drawn by the owner

Owner decision (2026-12-23): workstation-like blocks are left for the owner to draw, not
drawn by AI. That covers the job-site and crafting blocks still to do: enchanting table,
respawn anchor, the wooden job-site blocks (barrel, cartography, fletching and smithing
tables, loom, lectern, composter), the furnaces (furnace, smoker, blast furnace) and the
anvils. Their issue lines say **human input needed**. An AI respawn anchor was drafted
and taken back (commit 245742e, reverted); it can serve as a reference. Already done
before the decision: crafting table, brewing stand and cauldron (the owner's own),
stonecutter and grindstone.

### Decision: ores are faceted minerals in a socket

`src/families/ore.toml`: one transparent mineral drawing per ore
(`src/templates/ore/<mineral>.svg`), rendered by the build over its host
texture (`under`: stone now, deepslate once it is drawn), so every host gets
the same deposits. Rules for every ore:

- **Shade the mineral, never flat.** One colour ramp per mineral (dark, mid,
  light, highlight), lit from the top-left; facets are shaded by which way
  they face.
- **A crisp socket, not a blurred shadow:** a darker outline of stone around
  each deposit (#2e2e2e at 55%, 3 units).
- **Deposits at least 16 units across**, so each is 2×2 pixels or more at
  16x.
- **Forms by mineral family:**
  - Metals (iron, gold, copper), coal, lapis, redstone: faceted nuggets,
    facets from a peak offset toward the light. Coal is matte (low contrast).
    Copper has patina spots, lapis lighter flecks, redstone bright glints;
    marks go on the nugget, not as whole facets (green copper facets read as
    a beach ball).
  - Gems: cut stones in a socket. Emerald is a step cut (elongated octagon,
    two steps to the table), diamond a brilliant (octagon with an octagonal
    table).
- **Distinct colours:** iron pale tan (#c79e82), copper red-orange
  (#c4683f), gold yellow (#e4ae22). Iron used to be the same orange as copper.

Chosen over veins (looked like seams at 128x but broke into dashes at 16x)
and grain clusters (rich at 128x, speckle at 16x, gold 32.9 dB). Rounded
grains were also tried for redstone and read as berries. BC7 at 32x: all
ores 35.5 dB or better.

### Deepslate: one blue-grey ramp, the stone shapes darker

Deepslate is the stone family drawn darker and cooler, in one ramp: gap #2a2a30,
dark #3f3f46, mid #4f4f57, light #5f5f68, highlight #7a7a84.

- `deepslate` is wavy horizontal strata with short dark seams, like vanilla's layers.
  It is also the host that `ore.toml` draws the deepslate ores over, so a change
  to it changes all eight deepslate ores.
- `deepslate_top` is the end grain: soft flakes and a few dark pits.
- `cobbled_deepslate` is angular stones (a wrapped Voronoi), each lit from the top left.
  Our cobblestone uses rounded stones; deepslate breaks sharper.
- Bricks and tiles keep their gaps 8 units wide on the 8-unit grid (rule 8). With
  4-unit gaps the tiles turned to mush at 16x; at 8 units each gap is one clean pixel.
  Cracks sit inside a brick or tile, never across a gap, and vanish at 16x (that is fine).
- Reinforced deepslate has pale bone corner braces (#d4d8b4) with teal rivets, around a
  panel: a lens on the top, slots on the side, four bolts on the bottom.

### Red sand: the sand drawings, recoloured

Red sand and red sandstone are the original sand drawings moved to red with the
family `recolour` option (src/families/sand.toml): every colour moves the way vanilla's
average sand (#dbcfa3) moves to its average red sand (#be6621). Lightness scales,
chroma and hue shift, and near-greys turn less, so white highlights become a pale
dusty orange rather than pink. Because our sand and sandstone are paler than
vanilla's, ours come out a lighter terracotta than vanilla's red sand; this keeps
the pair in step with our sand. Use `recolour` when a drawing has too many
shades for slots; use slots when a variant needs particular colours.

### Coral: a shape per species, a ramp per colour

Each species has its own block, plant and fan drawing (src/templates/coral/<species>/),
following vanilla's shapes: tube is tubes, brain is ridges and fine branches, bubble is
bubbles, fire is flames and forked branches, horn is cups and antlers. All are drawn in
a four-step ramp (c1 dark .. c4 highlight); dead coral is the same drawing in one grey.

- Plants and fans are cutout. They have no dark rim all round: the dark tone is a
  shadow offset down-right, then the body, then a light core up-left. A full rim plus
  three tones and transparency in one 4x4 tile failed BC7 at 32x.
- No c4 highlight on plants and fans for the same reason; blocks use it.
- Keep each ramp on one line (darker and lighter versions of one hue). Horn's dark
  step was too orange and cost 1 dB until it moved onto the line.
- Fans fill the lower half of the tile, as vanilla's do.
- Fine branches (brain, fire) merge into a silhouette at 16x; that is accepted.

### Shelves: a face atlas at twice block size

Vanilla's shelf texture is 32x32 at 16x: an atlas of model faces, not a tile. The
template (src/templates/wood/shelf.svg) is therefore 256 units square, 16 units per
model UV unit, and renders at twice the block size. Its regions are listed in the
template's comment in src/families/wood.toml and the generator; keep features out of
the strips the model samples for the sides, top and bottom (y 56-96 of the right half).
Rails are planks seen edge-on (lit top, dark lip); the back wall is the dark slot colour
in shade, with posts where a row ends and two dividers on a shelf that is not powered.
Only slot colours and black/white overlays are used, so all twelve woods recolour.

### Shulker boxes: the entity sheet

A placed shulker box (and its item) is drawn from `textures/entity/shulker/`, not the
block texture. The template (src/templates/dye/shulker_entity.svg) is vanilla's 64x64
UV layout on a 512 canvas, 8 units per texel, so it renders at four times block size.
It uses only the `shulker` slot colour and black/white overlays, matching the block
texture: a rimmed lid with a lighter panel, a dark seam, a darker foot.

- The lid's sides overlap the base's by 4 texels. That strip of the lid is transparent
  (cutout), as in vanilla, so the base shows there instead of fighting it.
- The head (bottom left) belongs to the shulker mob. Mobs are out of scope, but the sheet
  is shared, so it has a plain pale head with two eyes, the same in every colour.
- Entity names put the colour last (`shulker_red`), hence the `suffix` field in dye.toml.

### Stone family: the stone style, a grain per rock

Andesite, diorite, granite and calcite follow the original stone.svg: a flat base with
soft, low-contrast blotches. Each adds its own grain, kept low-contrast so the blocks
sit together: andesite has flattened streaks and a few flecks, diorite dark and light
crystals, granite dark and pale crystals on pink, calcite faint curved veins.
Polished forms (andesite, diorite, granite) are a bevelled slab (dark edge, light top-left
edge, as polished deepslate) with the grain at half strength. Smooth stone is the bevel
alone; its slab side is two bevelled halves. Chiseled stone bricks use stone_bricks'
colours: a carved ring in a square panel between two thin bricks.

### Tuff: diagonal grain and Greek keys

Tuff uses one grey-green ramp (gap #454a43, dark #5d6259, mid #74776e, light #878a80,
highlight #a0a397), a little lighter than vanilla's, as our stone is. Tuff's grain is
lenses on the up-right diagonal (true 45-degree ellipses) with a few dark pits; polished
tuff is the bevelled slab with the grain faint. Tuff bricks keep 8-unit gaps. Chiseled
tuff and chiseled tuff bricks have Greek-key bands top and bottom (crisp right angles);
chiseled tuff has carved scrolls between them, its top a square spiral. The keys become
a dotted band at 16x; that is accepted.

### Storage blocks: one look per kind of material

- Metal blocks (iron, gold, netherite) are the copper block's riveted plate with its glare,
  recoloured with `recolour` (src/families/metal.toml), so all four metals match.
- Gem blocks (diamond, emerald, lapis, redstone) are a 2x2 of table-cut gem tiles in the
  ore ramps: four bevel facets shaded by facing (top lit, sides mid, bottom dark), a lit
  table and a glint. Lapis has gold flecks and redstone sparks, as on their ores.
- Raw blocks (iron, gold, copper) are a pile of rounded lumps in the ore's metal
  colour, one script for all three (raw copper adds its patina spots).

### Tinted textures and colour maps

Some textures are coloured in game by a colour map or a fixed tint: the game multiplies
the texture by the colour. Draw these in neutral greys (around #909090 on average, light
enough that the tint reads) and let the map give the colour; any colour drawn into them
is multiplied too.

- `colormap/grass`: grass block top and side overlay, short and tall grass, ferns, bush,
  sugar cane.
- `colormap/foliage`: oak, jungle, acacia, dark oak and mangrove leaves, vines.
- `colormap/dry_foliage`: leaf litter. Made from our foliage map with `recolour`
  (src/families/colormap.toml), moved as vanilla's foliage map moves to its dry one.
- Fixed tints: birch and spruce leaves, lily pad, redstone dust (by power), melon and
  pumpkin stems (by age), water.

When a theme includes a tinted texture, check its colour map is in the pack and suits the
drawing, and draw the map with it if it is missing. Not tinted, though green or grassy:
moss, mycelium, podzol, cherry, azalea and pale oak leaves; draw those in colour.

### Ground: overlays on dirt

Coarse dirt, rooted dirt, farmland (dry and moist) and the podzol, mycelium and dirt path
sides are transparent overlays rendered over the original dirt.svg (src/families/ground.toml,
`under`), so they always match dirt. Side bands follow the grass side's wave; the path's
band sits lower, as the path block is 15/16 tall. The tops, gravel, mud, packed mud, mud
bricks and moss block are their own drawings in the same soft-blotch style; mud bricks keep
8-unit gaps.

### Quartz: polished cream, classical carving

Quartz uses a cream ramp (gap #b3a898, deep #c7bdae, shade #dcd4c7, base #ece6dc,
light #f8f5ef). Block sides and tops are bevelled slabs with a soft 45-degree sheen; the
top adds an inner panel, the bottom drops the sheen. Bricks keep 8-unit gaps. The pillar is
eight flutes, continuous so pillars stack; its top is a fluted round. Chiseled quartz uses
classical motifs rather than tuff's Greek keys: egg-and-dart bands and a carved quatrefoil,
with an eight-petal rosette on top.

### Nether terrain: keyed to the original nether bricks

Decision (owner, 2026-12-21): the original nether_bricks.svg stays as drawn, and the nether
blocks take their colour from it. Netherrack uses the bricks' plum red (dark #4c1f23, mid
#622a2f, light #763639, highlight #8a4447) in the soft-blotch style, a little lighter than
the bricks so the two read apart.

- Overlays (ground.toml): crimson and warped nylium sides over netherrack, on the grass
  side's wave with fungal drips; crying obsidian is purple tears over the original obsidian.
  Decision (owner): the tears leak from the gaps between the rocks. The generator renders
  obsidian.svg to find the gaps, starts each tear on a sideways stretch of gap with rock
  below, fills that stretch of gap with purple glow, and runs the tear down the face.
- Ores (ore.toml): nether gold reuses the gold nuggets, nether quartz is white shards; both
  over netherrack.
- Basalt is grey-blue: vertical streaks on the side, column ends on top; polished basalt is
  ribbed with concentric rounded squares on top. Ancient debris is layered rings.
- Magma has three frames (128x384, `interpolate`): dark crust plates over glowing cracks
  whose glow pulses. Glowstone is bright faceted crystals on amber.
- Soul sand has faint faces in its lumps; soul soil is darker with ripples.

### Nether bricks variants and blackstone

The original nether_bricks.svg is not changed. Cracked nether bricks are cracks drawn over it
(ground.toml), each inside a brick; red nether bricks are it recoloured as vanilla's nether
bricks move to its red ones (src/families/nether.toml); chiseled nether bricks are drawn in
its colours, a panel with a carved face between two thin bricks.

Blackstone is one dark purple-grey ramp (gap #17141b, dark #252029, mid #332d38, light
#433b48, highlight #574d5d): soft blotches and pits, a swirl on top, a bevelled polished
slab, bricks on 8-unit gaps (cracked: cracks inside the bricks), and a chiseled panel with a
carved piglin snout. Gilded blackstone is gold nuggets and trails of flakes over blackstone
(ground.toml).

### Ocean blocks: prismarine, sponge, ice

- Prismarine is rounded stones in teal tones; its four frames (128x512) shift which stone
  takes which tone, between teal, sea green and blue-grey, on vanilla's slow interpolated
  frame order (prismarine.png.mcmeta, frametime 300). Bricks keep 8-unit gaps; dark
  prismarine is a 2x2 of panels with inset squares.
- Sea lantern: a white core in pale teal rings, teal corner shards; five frames (frametime 5)
  move a glint round the rim.
- Sponge is pitted yellow; wet sponge is olive with larger pores and wet glints.
- Ice is translucent like vanilla's (alpha .75 overall) with crisp 45-degree streaks;
  frosted ice 0-3 add one to four cracks. Packed ice and blue ice are opaque, blue ice
  deeper with bolder streaks.

### Amethyst and dripstone

- Amethyst block: faceted cells, each split into triangles round a peak set up-left of
  centre and shaded by which way the facet faces; dark seams between cells. Budding
  amethyst adds a few seed crystals.
- Buds and cluster (cross model, cutout): pointed hexagonal crystals from the bottom edge,
  lit face left, shaded face right. Small crystals (under 24 units) drop the outline and
  ridge highlight: four tones plus transparency in a tile failed BC7 at 32x.
- Dripstone block: wavy strata. Pointed dripstone (cross model, cutout) is one tapering
  column cut into pieces; the up pieces are the down ones flipped. Vanilla stacks a long one
  as base, middle (repeated), frustum, tip, and a short one as base, frustum, tip, so base,
  middle and frustum all meet at the same width (60 units) and middle keeps that width.

### Lush caves plants

- Greens keyed to moss_block (#4c6a25, #6b8c33, #7a9c3c, highlight #9cba52); all cutout.
- Cave vines: two wavy stems with alternating pointed leaves (lit half, shaded half). The
  plant piece tiles vertically; the end piece stops short with a closing leaf. Glow berries
  are two orange tones (#d87818 under #f0a020) beside the stem: a darker under-tone or a
  highlight dot failed BC7 at 32x against the greens.
- Big dripleaf: the model maps only the top 4 texels of side and tip (the leaf's rim) and
  x 3-14 of the stem. Small dripleaf: the leaf uses only the top-left 8x8 quadrant of
  small_dripleaf_top and the top-left 8x1 of the side; the stem top carries three stalks
  ending where the model puts its three leaves.
- Spore blossom: one petal per plane, base at the bottom centre pointing outward.
- Hanging roots: tapering brown roots; glow lichen: lobed grey-green patches with pale
  glowing dots.

### Sculk

- Palette: sculk #071820, #0c2630, #123a48, #1a5664; glow #169cae, #3fd4e0, #a8f4f4;
  bone #8c9480, #b4bca4, #d8dcc4. Calibrated sensor accents reuse the amethyst colours.
- Sculk: dark blobs on a deep teal ground with round glow spots (a halo ring and a core).
  Animated strips keep vanilla's frame counts and timings; each frame is a nested
  `<svg>` so a tiling frame cannot bleed into the next. Spots pulse by stepping between
  glow tones, not by fading.
- Partial textures: the sensor and shrieker sides use only the lower half (the slab); the
  shrieker side's upper part (y 8-64, x 8-120) is the jaw seen from the side; shrieker top
  is a bone frame (x and y 8-120), cutout; tendrils use x 32-96, y 64-128; the calibrated
  amethyst uses y 32-128.
- Catalyst: bone arches along the bottom of the side, a bone ring with four glow spots on
  top; the bloom strips brighten the spots and a centre/edge glow over 8 frames. Shrieker
  inner top: two spiral arms turning; can-summon is brighter and faster.

### Ocean plants

- Kelp (olive greens with pale bladders) and seagrass (brighter greens) sway, with vanilla's
  frame counts and kelp's alpha_cutoff_bias kept in the mcmeta. The kelp sway is periodic
  in y over one tile, so a stack of kelp_plant still joins; tall seagrass bottom blades run
  straight off the top edge to meet the top half.
- Sea pickle is an atlas for its model: sides in rows 5-11 as four 4-texel faces, top at
  4-8/1-5, cap at 8-12/1-5, glow tips at 1-3/0-5 and 13-15/0-5.
- Lily pad is tinted (fixed #208030): drawn in greys.
- Dried kelp block: dark wavy folds bound with twine across the middle.
- Frogspawn is translucent: the jelly is one group at opacity .6 over merged circles, so
  overlaps add no extra alpha levels (separate translucent circles failed BC7 at 32x).

### Nether plants

- Keyed to the nylium colours: crimson #6e1818, #a83030, #d65048; warped #1f5a50,
  #33917f, #5fd0b5; shroomlight orange #c8601c, #f09030, #ffc060, #ffe8a8. Stems use the
  crimson and warped wood colours. All plants are cutout.
- Fungi: a domed cap with spots on a short stem. Crimson spots are orange; warped spots are
  pale orange (#ffe0a0): full orange on teal failed BC7 at 32x (30 dB), teal spots would
  score 40 dB but lose vanilla's look.
- Roots: crimson roots curl at the tips, warped roots end in round teal caps. The _pot
  versions are the same drawing at 3/4 size, with strokes thickened to stay whole at 16x.
- Weeping vines hang red from the top; twisting vines are the same shape in teal, flipped
  to grow up. Plant pieces tile vertically.
- Nether wart block: fleshy lumps. warped_wart_block is its recolour in nether.toml.
  Shroomlight: a lattice of glowing bulbs. Nether wart stages: bulbs on stalks, growing.

### Flowers and ground plants

- Follow the owner's flower SVGs: a green stem (#8ac862, outline #558b3a, 2 units) with
  almond leaves and the flower head on top; outlined shapes with flat fills.
- New flowers and ground plants are cutout (listed in pack.toml): soft edges on a
  transparent ground gave 30-60 alpha levels and scores of 25-31 dB at 32x; cutout lifted
  most past 35. The owner's older flowers are not listed and score 25-37 dB.
- Keep a flower head to one hue plus an outline close to it (cornflower #4d6ef0 outlined
  #3450c8; torchflower orange outlined #d85c14): a dark outline in a far tone, or an extra
  inner tone, cost 2-4 dB. Torchflower stays at 34.4 dB at 32x (orange, purple and green).
- Flowerbeds (pink petals, wildflowers) and leaf litter: the model takes one 8x8 quadrant
  per count, so no flower or leaf crosses a quadrant line. The _stem textures use only
  x 0-8, y 32-56 and are grass-tinted (greys). Leaf litter is dry_foliage-tinted (greys).
- Tinted greys: bush and sugar cane (grass), vine (foliage).
- Firefly bush: a dark shrub; firefly_bush_emissive (10 frames) holds only the blinking
  fireflies, transparent elsewhere.
- Cobweb: 8-unit threads (8 radials, 2 rings), cutout, so the web holds together at 16x.

### Crops

- Follow the owner's carrots: three plants in a row at x 32, 64, 96, owner green #00c617
  outlined #007c00, taller each stage. Wheat yellows from stage 5 and carries ears from
  stage 4; potatoes and beetroots show the crop at the base in the last stage. All cutout.
- Stems at least 9 units wide: 6-unit stems broke apart at 16x under cutout.
- Beetroot stalks turn red only from stage 2; the beet is outlined in the stalk red (a
  darker outline cost 3 dB). beetroots_stage3 stays at 34.4 dB at 32x.
- Cocoa is an atlas per stage: top square at 0,0 (4, 6, 8 texels), side at the model's
  rect (11-15/4-9, 9-15/4-11, 8-16/4-13), stalk at 12-16/0-4.
- Pitcher crop: the seed pod uses rows 10-16 of pitcher_crop_side and 3-13 of top and
  bottom; the stage textures are crosses.
- Melon and pumpkin stems are tinted by age: greys. The attached stem bends to x 0 (the
  fruit side) within the left 9 texels the model uses.

### Farm and food blocks

- Melon: stripes on the side, a rosette round the stem on top. Hay: straw with two dark
  bands. Huge mushroom blocks use the mushroom plant colours (red #e02828 with cream spots,
  brown #a87a58); inside is pale with pores; stem is cream with grain.
- Honey block: side and top are the translucent shell (group opacity .75, not listed as
  cutout); bottom is the inner core, opaque. Honeycomb: hex cells.
- Bee nest: yellow-tan layers with holes on the front; beehive: oak planks
  (#af874c/#836638) with a frame on the front. The _honey fronts drip honey from the holes
  or frame.
- Bone block: grain on the side, a bone cross-section on top.

### Snow and the breaking overlay

- Snow: white (as the owner's grass_block_snow) with soft pale-blue drifts. Powder snow is
  bluer, with drift ridges and a few four-point sparkles.
- destroy_stage_0-9: the game multiplies the block by twice the overlay colour, so mid grey
  (#808080) leaves it unchanged. Cracks are dark (#3d3d3d, darkens to about half) with a
  light edge (#9b9b9b, lifts slightly) offset down-right. One crack tree from the centre;
  each stage reveals the next tenth of its segments, nearest first. Cutout, 8-unit lines.

### Pale garden

- Pale moss block and carpet are the moss block recoloured (src/families/moss.toml,
  #6b8c33 to #8a9686). Moss strands (carpet sides grow up from the bottom; hanging moss
  hangs from the top, the tip piece ends short) use the same greys, cutout.
- Eyeblossoms: dark grey stem and leaves (#4a4242, outline #2a2424). Closed: a grey bud.
  Open: white petals outlined in a light grey (#c8c2be) round an orange eye; the emissive
  texture holds only the eye. A green leaf or a darker petal outline cost 1-2 dB at 32x.
- Pale oak log (bark) is the wood family's furrowed-plate bark in pale oak's greys (see
  Bark).
- Creaking heart sides: owner decision, the heart sits in a trunk between plain pale oak
  logs, so it is the log with a resin seam on it, and the seam must not reach the top or
  bottom edge. The seam is an overlay (src/templates/creaking/) rendered over
  the generated pale oak log by src/families/creaking.toml; it closes to a point 16 units from each
  edge. Plain is dark brown, dormant dull orange, awake orange with a pale yellow line.
  The tops are a log end in the same colours with the seam's core.

### Bark

- Owner decision: the original graded-strip logs were not the owner's best work; bark is
  being redrawn wood by wood with a signature pattern per tree (birch's flecks are the
  model to follow). Shown oak in three designs and four treatments, the owner chose
  furrowed plates, lower contrast, no blend: irregular lens-shaped plates in columns of
  16-32 units, staggered, dark furrows joining into a net, each plate with a lit left edge
  and a shadowed right edge, in four flat tones close together (oak #5e4a2e, #7e6440,
  #977748, #ab8b5a). A blur softened 128x but looked out of focus; dark furrows made the
  gaps dominate.
- Each wood has a signature bark style (wood.toml `bark_style`, drawn in
  src/templates/wood/bark/<style>.svg), all in the same treatment: four flat, close tones,
  lit left / shadowed right, tiling both ways. furrowed (oak, dark oak, pale oak), scaly
  (spruce: overlapping scales, large enough to stay whole at 16x), ringed (jungle: smooth
  with horizontal ring scars), fissured (acacia: narrow long pointed grey plates between deep dark splits that
  run up the trunk; owner decision after looking at real umbrella thorn bark: no peeled
  patches and no orange heartwood, the orange belongs to the log top and planks),
  stringy (mangrove: slanting fibres whose slant over a tile is exactly two fibres, so it
  wraps), banded (cherry: dark with horizontal bands and lenticels), stem (crimson and
  warped: fibrous stalk with glowing veins in bark_accent / bark_accent_lit). Birch keeps
  the owner's hand drawing.
- Owner decision: planks and stripped logs are one parameterised drawing each
  (src/templates/wood/planks.svg, stripped_log.svg) for every wood; unlike bark they get no
  per-wood design. Change the template or a wood's colours, never add a hand file per wood.
- furrowed.svg is the oak drawing in oak's colours, with slots bark_furrow,
  bark_shadow, bark_ridge, bark_lit in wood.toml. The ridge is drawn #987848, one step off
  the bark slot (#977748, the log-top rim), so the two slots stay separate. A wood with a
  hand-drawn log keeps it; woods not yet designed are skipped and stay vanilla.
- Dark oak and pale oak use the same furrowed plates in their own tones (dark oak #2e2414,
  #3e3020, #4a3a22, #5c4a2e; pale oak #463c3a, #564a48, #645856, #786c6a); each ridge sits
  close to its wood's log-top rim (the bark slot) so top and side agree.
- The creaking heart is rendered over the generated pale oak log: a family's `under` may
  name another family's output as "generated:<path>", and such templates run in a second
  pass. The seam's recess and the heart tops use the pale oak furrow and shadow colours.

### Bamboo

- Every bamboo texture is built from one culm drawing: a flat face with a lit left (or
  top) edge and a shadowed right (or bottom) edge, nodes as a dark band with a short light
  line under it. Living bamboo is green (#4c7420, #6c9630, #8cb444, hollow #34501a); cut
  and stripped bamboo is the wood family's bamboo yellow (#a08f41, #d1bb57, highlight
  #e6d47e, hollow #7c6c30), so the shelf (wood template) matches.
- Block: four 32-unit culms edge to edge, nodes staggered; the top is a 4x4 grid of culm
  ends to match. Owner decision: at 16x that grid becomes a checkerboard, and the owner
  accepts it: an irregular bundle, a separate 16x drawing with bigger tubes (top no longer
  matching the side) and 3- or 2-tube layouts were all tried, and none was worth what it
  lost at high res. Planks: eight 16-unit horizontal slats; mosaic: 64-unit quarters of
  slats alternating across and down. Fence, gate and stalk follow vanilla's UV atlases
  (custom_fence_*, template_custom_fence_gate*, bamboo*_age*): culms only where the
  models sample. Door and trapdoor are in src/templates/wood/doors/bamboo/ (slot colours
  light/dark), with open lattices.
- Leaves hang from twigs that come down from the top edge, leaf pairs drooping out to
  both sides, two-tone split along the midrib; leaves at least 18 units wide so they hold
  at 16x. The shoot (stage0) is a brown sheathed cone with two green leaves.

### Drawings per resolution

- A texture may have a second, simpler drawing for low resolutions: next to <name>.svg put
  <name>@<N>x.svg, used for packs of N x and smaller (the smallest fitting one wins; the
  main drawing is used above). Use it only when a pattern that is right at high res
  breaks down at 16x and fewer, bigger shapes fix it without changing the design or
  breaking its match with neighbouring faces. Show the owner first; for the bamboo block
  tops they judged the 16x checkerboard the lesser loss, so nothing uses it yet.

### Iron lanterns, door, trapdoor and bars

- src/families/iron.toml draws the lantern, soul lantern and iron door with the copper
  family's templates, so the metal set matches: the lanterns are the copper lantern with
  vanilla's dark blue-grey frame (#454c5f) and an orange (lantern) or cyan (soul) flame;
  the iron door, trapdoor and chain are the copper ones in iron grey (#c4c4c4). Owner decision:
  iron bars must look clearly different from the copper bars' S-curves; of a riveted
  straight-bar railing, a square grid and a diagonal lattice (which became a checkerboard
  at 16x) the owner chose straight bars every 32 units, a 16-unit post in the middle and
  one riveted strap across (src/templates/iron/bars.svg). Lanterns are cutouts, like the
  copper ones, or the handle's soft edges show at 16x.

### Item icons

- Owner decision: items are not drawn by hand. Where a vanilla icon would clash with a
  block we drew, the icon is laid out from that block's own drawing (src/icons.toml):
  doors (top over bottom at half width), lanterns (handle, cap and body faces of the
  model, front-on), candles (side face and wick). Any other item stays vanilla.
- An icon follows its block automatically; an icon whose block is still vanilla is left
  to vanilla and listed by the build. A hand SVG at the icon's path would win, but adding
  one goes against the decision above, so ask first.
- At 16x these are downscaled block art: door details and the candle wick mostly vanish,
  and the busy copper lanterns score below the BC7 target (28-33 dB). Accepted: icons are
  small and only seen in inventories and hands.

## How to work on a texture (for AI tools)

1. Read this guide and look at the current texture at 128x and 16x
   (`--preview`).
2. When a change is a matter of taste, make two or three variants and show
   them side by side at 128x and enlarged 16x, with their `--bc7` scores, and
   let the owner choose. Record the decision and the reason in this guide.
3. Write plain SVG (no editor metadata) for 128x, with true shapes. Generating it
   from a short script is fine; commit only the SVG.
4. Before committing, run `--preview --bc7` for the texture and check the
   checklist below.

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
at 32x, 40 or more at 128x; 16x may fall short on fine detail) and `build/bc7-preview-16x.png` shows where it
changed. The current worst offenders, at 16x, are multi-hue plants (rose bush,
peony, blue orchid, azure bluet): all many hues in a small area, rule 1. Cutout plants also show
alpha errors of 30–60 because their edges are soft until they are listed under
`[alpha] cutout`, rule 4.

## Checklist

- [ ] 128×128 canvas, vanilla file name, vector only (no images, text, links)
- [ ] About 3 hue families; at most 2 in any 32×32-unit area
- [ ] Gradients within one hue or between two colours; blur between shades of one hue
- [ ] No speckle, noise or dithering
- [ ] Cutout textures listed under `[alpha] cutout`; leaves have a dark colour behind
- [ ] Translucent textures: flat alpha per region
- [ ] Drawn for 128x: true diagonals and curves, crisp edges; the main shape still reads at 16x
- [ ] Variants take colours from the family palette
- [ ] Rows of objects: on the grid, no gaps, same-colour neighbours same size, light labels
- [ ] Previewed at 16x and 128x; `--bc7` at or above 35 dB at 32x and up (16x below that is acceptable when it is fine detail)
