"""Rebuilds dist/specimen.png (FreeType rendering of the TTF) and dist/planche-test-30mm.svg."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from fontTools.ttLib import TTFont
from shapely.affinity import translate
from shapely.ops import unary_union
import stencil as st, preview as pv

TTF = "dist/ValsePochoir-Regular.ttf"


def main():
    fp = FontProperties(fname=TTF)
    lines = ["Bonne fête Adèle", "abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "0123456789 & @ éèàçêôœæ ?!"]
    fig = plt.figure(figsize=(12, 6.2)); fig.patch.set_facecolor("#c8a27a")
    for i, t in enumerate(lines):
        fig.text(0.03, 0.86 - i * 0.24, t, fontproperties=fp, fontsize=46 if i == 0 else 36, color="white")
    fig.text(0.03, 0.02, "Valse Pochoir 1.000 — FreeType rendering of the TTF file (derived from Dancing Script, OFL)", fontsize=9, color="#5a3a1a")
    fig.savefig("dist/specimen.png", dpi=150, facecolor=fig.get_facecolor())
    # planche de test laser : alphabet en contours, capitales 30 mm
    f = TTFont(TTF); gs = f.getGlyphSet(); cm = f.getBestCmap(); hm = f["hmtx"]
    parts, y = [], 0
    for line in ["Bonne fête Adèle", "abcdefghijklm", "nopqrstuvwxyz", "ABCDEFGHIJKLM", "NOPQRSTUVWXYZ", "0123456789&@"]:
        x = 0
        for ch in line:
            n = cm.get(ord(ch))
            if n is None:
                continue
            g = st.glyph_geometry(gs, n, step=2.0)
            if not g.is_empty:
                parts.append(translate(g, x, y))
            x += hm[n][0]
        y -= 1100
    pv.to_svg(unary_union(parts), "dist/planche-test-30mm.svg", cap_mm=30, cap_units=720)


if __name__ == "__main__":
    main()
