# SimpleRP

SVG-sourced resource pack for vanilla Minecraft Java 1.21.11. Sources in
src/assets/minecraft/ are named exactly like the vanilla texture they replace;
build.py renders, quantises and zips them (README.md, "Building").

When creating or editing a texture, follow docs/texture-guide.md: it covers
the art style, palette and BC7-friendly drawing rules, and the SVG file rules.
Check every new texture with
`python3 build.py --sizes 16,128 --only 'block/<name>' --preview` and look at
the previews before committing.

The pack is vanilla only: no mod namespaces under src/assets.
