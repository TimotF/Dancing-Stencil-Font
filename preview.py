"""Aperçus : lettres (origine / ponts / plaque) et mot complet, + SVG de découpe du mot."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MPath
from shapely.geometry import MultiPolygon, Polygon

import bridges as br
import stencil as st

HERE = Path(__file__).parent
PLATE, EDGE, BRIDGE, TIP, BAD = "#c8a27a", "#7a5a3a", "#e4572e", "#f2b134", "#d62828"


def patch(geom, **kw):
    verts, codes = [], []
    for p in br._polys(geom):
        for ring in [p.exterior, *p.interiors]:
            c = list(ring.coords)
            verts += c
            codes += [MPath.MOVETO] + [MPath.LINETO] * (len(c) - 2) + [MPath.CLOSEPOLY]
    return PathPatch(MPath(verts, codes), **kw) if verts else None


def add(ax, geom, **kw):
    pp = patch(geom, **kw)
    if pp:
        ax.add_patch(pp)


def frame_ax(ax, frame):
    ax.set_aspect("equal"); ax.axis("off")
    ax.set_xlim(frame.bounds[0], frame.bounds[2]); ax.set_ylim(frame.bounds[1], frame.bounds[3])


def to_svg(geom, path, cap_mm=30, cap_units=720):
    s = cap_mm / cap_units
    minx, miny, maxx, maxy = geom.bounds
    d = []
    for p in br._polys(geom):
        for ring in [p.exterior, *p.interiors]:
            pts = [((x - minx) * s, (maxy - y) * s) for x, y in ring.coords]
            d.append("M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in pts) + " Z")
    w, h = (maxx - minx) * s, (maxy - miny) * s
    Path(path).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.2f}mm" height="{h:.2f}mm" viewBox="0 0 {w:.3f} {h:.3f}">'
        f'<path d="{" ".join(d)}" fill="none" stroke="#ff0000" stroke-width="0.1"/></svg>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weight", type=int, default=700)
    ap.add_argument("--ratio", type=float, default=0.10)
    ap.add_argument("--letters", default="aBbdefgloOpqRA")
    ap.add_argument("--word", default="Bonne fête Adèle")
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    out = HERE / a.out
    out.mkdir(exist_ok=True)
    font, gs, cmap = st.load(a.weight)

    n = len(a.letters)
    fig, axes = plt.subplots(3, n, figsize=(1.45 * n, 5.6))
    for i, ch in enumerate(a.letters):
        w = st.bridge_width(font, ch, a.ratio)
        g = st.glyph_geometry(gs, cmap[ord(ch)])
        s, _, info = br.stencilize(g, w)
        an = br.analyse(s, w)
        for ax in axes[:, i]:
            frame_ax(ax, an["frame"])
        add(axes[0, i], g, fc="#222", ec="none")
        add(axes[1, i], s, fc="#222", ec="none")
        add(axes[1, i], g.difference(s), fc=BRIDGE, ec="none")
        add(axes[2, i], an["plate"], fc=PLATE, ec=EDGE, lw=0.4)
        for _, rg in an["regions"]:
            add(axes[2, i], rg, fc=BAD, ec="none")
        ok = not an["regions"]
        axes[2, i].set_title(f"{len(info)} pont{'s' * (len(info) > 1)}" + ("" if ok else " · FRAGILE"),
                             fontsize=7, y=-0.16, color="#2a7" if ok else BAD)
    for row, lab in enumerate(["Dancing Script", "ponts (orange)", "plaque découpée"]):
        axes[row, 0].text(-0.12, 0.5, lab, transform=axes[row, 0].transAxes, rotation=90,
                          va="center", ha="right", fontsize=8)
    fig.suptitle(f"Pochoir — graisse {a.weight}, attache mini {a.ratio:.0%} de la hauteur de lettre", fontsize=10)
    fig.tight_layout()
    fig.savefig(out / "lettres.png", dpi=170)

    word, _, nb = st.text_geometry(font, gs, cmap, a.word, per_glyph=True, ratio=a.ratio)
    raw, _, _ = st.text_geometry(font, gs, cmap, a.word, per_glyph=False)
    an = br.analyse(word, 0.10 * font["OS/2"].sxHeight / 0.10 * a.ratio)
    fig, axes = plt.subplots(2, 1, figsize=(11, 4.8))
    add(axes[0], an["plate"], fc=PLATE, ec=EDGE, lw=0.4)
    add(axes[1], an["plate"], fc=PLATE, ec=EDGE, lw=0.4)
    add(axes[1], raw.difference(word), fc=BRIDGE, ec="none")
    for _, rg in an["regions"]:
        add(axes[0], rg, fc=BAD, ec="none")
    for ax in axes:
        frame_ax(ax, an["frame"])
    k = len(an["regions"])
    axes[0].set_title(f"{nb} ponts · zones mal attachées : {k}", fontsize=9, color="#2a7" if k == 0 else BAD)
    axes[1].set_title("ponts en orange", fontsize=9)
    fig.tight_layout()
    fig.savefig(out / "mot.png", dpi=170)
    to_svg(word, out / "mot-decoupe.svg")
    print("ok", out, "ponts:", nb, "zones mal attachées:", k)


if __name__ == "__main__":
    main()
