"""Prototype : ponts de pochoir qui suivent la courbe du trait (dérivé de Dancing Script, OFL).

Usage : python stencil.py [--weight 700] [--bridge 42] [--out out]
"""
import argparse
import math
from pathlib import Path

import numpy as np
import pathops
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from shapely.geometry import LinearRing, MultiPolygon, Point, Polygon, LineString
from shapely.ops import unary_union
from shapely.validation import make_valid

HERE = Path(__file__).parent
FONT = HERE / "source" / "DancingScript-VF.ttf"


# ---------------------------------------------------------------- contours
class FlattenPen(BasePen):
    """Aplatis les courbes en polylignes (pas ~ step unités)."""

    def __init__(self, glyphSet=None, step=6.0):
        super().__init__(glyphSet)
        self.step = step
        self.contours, self.cur = [], []

    def _moveTo(self, p):
        self.cur = [p]

    def _lineTo(self, p):
        self.cur.append(p)

    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        n = max(4, int(math.dist(p0, p1) + math.dist(p1, p2) + math.dist(p2, p3)) // int(self.step))
        for i in range(1, n + 1):
            t = i / n
            u = 1 - t
            self.cur.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                             u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))

    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        n = max(3, int(math.dist(p0, p1) + math.dist(p1, p2)) // int(self.step))
        for i in range(1, n + 1):
            t = i / n
            u = 1 - t
            self.cur.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                             u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))

    def _closePath(self):
        if len(self.cur) >= 3:
            self.contours.append(self.cur)
        self.cur = []

    _endPath = _closePath


def glyph_geometry(glyphset, name, step=6.0):
    """Contours de la lettre, chevauchements supprimés (pathops), en polygones shapely."""
    path = pathops.Path()
    glyphset[name].draw(path.getPen(glyphSet=glyphset))
    path.simplify(fix_winding=True)
    pen = FlattenPen(step=step)
    path.draw(pen)
    rings = [Polygon(c).buffer(0) for c in pen.contours]
    rings = [r for r in rings if r.area > 1]
    # parité d'imbrication : profondeur paire = encre, impaire = trou
    rings.sort(key=lambda r: -r.area)
    geom = Polygon()
    for i, r in enumerate(rings):
        depth = sum(1 for o in rings[:i] if o.contains(r.representative_point()))
        geom = geom.union(r) if depth % 2 == 0 else geom.difference(r)
    return geom


from bridges import stencilize  # noqa: E402,F401


# ---------------------------------------------------------------- police
def load(weight):
    vf = TTFont(FONT)
    inst = instantiateVariableFont(vf, {"wght": weight})
    return inst, inst.getGlyphSet(), inst.getBestCmap()


def bridge_width(font, ch, ratio=0.10):
    """Largeur mini d'attache : 10 % de la hauteur de la lettre (capitale ou hauteur d'x)."""
    os2 = font["OS/2"]
    return ratio * (os2.sCapHeight if (ch.isupper() or ch.isdigit() or ch == "&") else os2.sxHeight)


def text_geometry(font, glyphset, cmap, text, per_glyph, ratio=0.10):
    from shapely.affinity import translate
    hmtx = font["hmtx"]
    x, parts, nb = 0, [], 0
    for ch in text:
        name = cmap.get(ord(ch))
        if name is None:
            continue
        g = glyph_geometry(glyphset, name)
        if per_glyph and not g.is_empty:
            g, _, info = stencilize(g, bridge_width(font, ch, ratio))
            nb += len(info)
        parts.append(make_valid(translate(g, x, 0)).buffer(0))
        x += hmtx[name][0]
    return unary_union(parts), x, nb
