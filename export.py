"""Construit la police pochoir (TTF) à partir de Dancing Script (OFL).

Usage : python export.py [--weight 700] [--ratio 0.10] [--only "aBq"] [--out dist]
"""
import argparse
import json
import shutil
import time
from pathlib import Path

from fontTools.agl import toUnicode
from fontTools.pens.ttGlyphPen import TTGlyphPen
from shapely.geometry.polygon import orient

import bridges as br
import fit
import stencil as st

HERE = Path(__file__).parent
FAMILY = "Valse Pochoir"
PSNAME = "ValsePochoir-Regular"
VERSION = "0.100"


def char_of(name, rev):
    if name in rev:
        return chr(rev[name])
    u = toUnicode(name.split(".")[0].split("_")[0])
    return u[0] if u else ""


def width_for(font, ch, ratio):
    os2 = font["OS/2"]
    cap = bool(ch) and (ch.isupper() or ch.isdigit() or ch in "&@")
    return ratio * (os2.sCapHeight if cap else os2.sxHeight)


def geometry_to_glyph(geom):
    pen = TTGlyphPen(None)
    for p in br._polys(geom):
        p = orient(p, -1.0)  # TrueType : extérieur dans le sens horaire, contre-poinçons anti-horaire
        for ring in [p.exterior, *p.interiors]:
            fit.draw_ring(pen, list(ring.coords)[:-1])
    return pen.glyph()


def rename(font):
    name = font["name"]
    orig_copyright = str(name.getName(0, 3, 1, 0x409))
    keep = {
        0: orig_copyright + " Stencil derivative (bridges added for laser/stencil cutting), 2026.",
        1: FAMILY,
        2: "Regular",
        3: f"{VERSION};NONE;{PSNAME}",
        4: f"{FAMILY} Regular",
        5: f"Version {VERSION}",
        6: PSNAME,
        9: "Pablo Impallari (original Dancing Script design)",
        10: "Stencil version of Dancing Script: every enclosed counter is held by a bridge at least "
            "10% of the letter height wide, placed where strokes cross. Not the original font.",
        13: str(name.getName(13, 3, 1, 0x409)),
        14: "https://openfontlicense.org",
    }
    name.names = []
    for nid, text in keep.items():
        name.setName(text, nid, 3, 1, 0x409)
        name.setName(text, nid, 1, 0, 0)
    os2 = font["OS/2"]
    os2.usWeightClass = 400
    os2.fsSelection = (os2.fsSelection & ~0b1100001) | 0b1000000  # REGULAR
    os2.achVendID = "NONE"
    font["head"].macStyle = 0
    font["head"].fontRevision = float(VERSION)
    for tag in ("STAT", "prep", "fpgm", "cvt ", "DSIG", "hdmx", "LTSH", "VDMX"):
        if tag in font:
            del font[tag]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weight", type=int, default=700)
    ap.add_argument("--ratio", type=float, default=0.10)
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default="dist")
    a = ap.parse_args()
    out = HERE / a.out
    out.mkdir(exist_ok=True)

    font, gs, cmap = st.load(a.weight)
    rev = {}
    for u, g in sorted(cmap.items(), reverse=True):
        rev[g] = u
    glyf, hmtx = font["glyf"], font["hmtx"]
    order = font.getGlyphOrder()
    if a.only:
        order = [cmap[ord(c)] for c in a.only]

    # on calcule toutes les nouvelles formes d'abord (les composites lisent les originaux)
    new, report, t0 = {}, {"glyphes": 0, "ponts": 0, "remplis": [], "echecs": [], "fragiles": []}, time.time()
    for name in order:
        g = glyf[name]
        if name == ".notdef" or (g.numberOfContours == 0 and not g.isComposite()):
            continue
        ch = char_of(name, rev)
        w = width_for(font, ch, a.ratio)
        try:
            geom = st.glyph_geometry(gs, name, step=2.0)
            if geom.is_empty:
                continue
            _, filled = br.fill_thin_counters(geom, w)
            # petite marge : l'ajustement en courbes peut déplacer le contour de ~0,3 unité
            s, _, info = br.stencilize(geom, w * 1.04)
            an = br.analyse(s, w)
            if an["regions"]:
                report["fragiles"].append(name)
            if filled:
                report["remplis"].append(name)
            report["ponts"] += len(info)
            new[name] = s
        except Exception as e:  # on garde la lettre d'origine plutôt que d'échouer
            report["echecs"].append(f"{name}: {e}")
            new[name] = st.glyph_geometry(gs, name, step=2.0)
        report["glyphes"] += 1

    for name, geom in new.items():
        glyph = geometry_to_glyph(geom)
        glyf[name] = glyph
        glyph.recalcBounds(glyf)
        hmtx[name] = (hmtx[name][0], getattr(glyph, "xMin", 0))

    rename(font)
    ttf = out / f"{PSNAME}.ttf"
    font.save(ttf)
    shutil.copy(HERE / "source" / "OFL.txt", out / "OFL.txt")
    report["duree_s"] = round(time.time() - t0, 1)
    (out / "rapport.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in report.items()}, ensure_ascii=False))
    print("écrit", ttf)


if __name__ == "__main__":
    main()
