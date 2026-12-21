# SimpleRP

SVG-sourced resource pack for vanilla Minecraft Java 1.21.11. Sources in
src/assets/minecraft/ are named exactly like the vanilla texture they replace;
build.py renders, quantises and zips them (README.md, "Building").

When creating or editing a texture, follow docs/texture-guide.md: it covers
the art style, palette and BC7-friendly drawing rules, the owner's
art-direction decisions (rule 8 and the worked examples), the SVG file rules,
and how to present choices of taste (variants side by side at 128x and 16x).
When the owner makes a new art decision, add it to the guide with the reason.
Check every new texture with
`python3 build.py --sizes 16,128 --only 'block/<name>' --preview` and look at
the previews before committing.

Textures that differ only in colour come from families (src/families/*.toml,
templates in src/templates/<family>/; README "Families"): add a variant or
edit a template rather than copying an SVG per colour.

The pack is vanilla only: no mod namespaces under src/assets.
