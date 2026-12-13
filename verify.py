"""Relit le TTF exporté et vérifie chaque glyphe : contours valides, pas de contours qui se
touchent, plaque entièrement attachée par des passages d'au moins ~10 % de la hauteur."""
import sys
from fontTools.ttLib import TTFont
from shapely.geometry import Polygon
import stencil as st, bridges as br, export as ex

path = sys.argv[1] if len(sys.argv) > 1 else "dist/ValsePochoir-Regular.ttf"
f = TTFont(path)
gs = f.getGlyphSet(); cm = f.getBestCmap(); rev = {g: u for u, g in sorted(cm.items(), reverse=True)}
invalid, touch, weak, n = [], [], [], 0
for name in f.getGlyphOrder():
    if name == ".notdef" or f["glyf"][name].numberOfContours <= 0:
        continue
    n += 1
    pen = st.FlattenPen(step=2.0); gs[name].draw(pen)
    polys = [Polygon(c) for c in pen.contours]
    if any(not p.is_valid for p in polys):
        invalid.append(name)
    if any(polys[i].boundary.intersects(polys[j].boundary) for i in range(len(polys)) for j in range(i + 1, len(polys))):
        touch.append(name)
    w = ex.width_for(f, ex.char_of(name, rev), 0.10)
    an = br.analyse(st.glyph_geometry(gs, name, step=2.0), w)
    if an["regions"]:
        weak.append((name, [k for k, _ in an["regions"]]))
print(f"{n} glyphes vérifiés")
print("contours invalides", invalid)
print("contours qui se touchent", touch)
print("zones mal attachées", weak)
