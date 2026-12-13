# Valse Pochoir

A stencil font for laser cutting, derived from [Dancing Script](https://github.com/googlefonts/DancingScript)
(weight 700). Every counter is tied to the plate by a bridge placed where strokes cross. The
trimmed edge follows the opposite contour, offset by the bridge width.

![Specimen](dist/specimen.png)

The ready-to-use font and its usage notes are in [`dist/`](dist/README.md).

## Installation

On macOS, double-click `dist/ValsePochoir-Regular.ttf` and click **Install** in Font Book, or:

```bash
cp dist/ValsePochoir-Regular.ttf ~/Library/Fonts/
```

On Windows, right-click the file and choose **Install**. On Linux, copy it to `~/.local/share/fonts/`
and run `fc-cache -f`.

Restart your laser software afterwards: the font appears as **Valse Pochoir**. When updating,
remove the previous version first so the system does not keep a cached copy.

## How it works

- The minimum attachment width is 10 % of the letter height: x-height for lowercase, cap
  height for capitals, digits, `&` and `@`.
- A bridge continues the edge of one stroke through the stroke it crosses. Across the crossing,
  the kept edge is a single smooth Bézier curve, tangent to the stroke edge on both sides and
  blended into the original contour.
- An existing passage that is too narrow (a, d, p, D…) is widened by trimming one of its edges
  parallel to the opposite edge.
- Counters too thin to survive (the tail of the q, etc.) are filled.

## Files

| File | Purpose |
| --- | --- |
| `stencil.py` | Loads the variable font, converts glyphs to polygons |
| `bridges.py` | Bridge engine: attachment analysis, candidates, cutting |
| `fit.py` | Converts polygons back to Bézier curves |
| `export.py` | Builds `dist/ValsePochoir-Regular.ttf` and `dist/rapport.json` |
| `verify.py` | Re-reads the TTF: valid, non-touching contours and sufficient attachments |
| `specimen.py` | Builds `dist/specimen.png` and `dist/planche-test-30mm.svg` |
| `preview.py` | Working previews in `out/` |
| `debug_bridges.py` | Visualises bridge candidates |
| `source/` | Dancing Script (variable font) and its licence |

## Rebuilding the font

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python export.py && .venv/bin/python verify.py && .venv/bin/python specimen.py
```

A full export takes about 1 min 15 s for the 638 glyphs. `export.py --only "aBq" --out out/test`
processes a few glyphs without overwriting `dist/`; `preview.py --letters "D690"` writes a preview
to `out/`.

## Licence

The font (source and derived version) is licensed under the SIL Open Font License 1.1: see
[`source/OFL.txt`](source/OFL.txt). "Dancing Script" is a Reserved Font Name, hence the name
"Valse Pochoir" for this modified version. Original font copyright: The Dancing Script Project
Authors.
