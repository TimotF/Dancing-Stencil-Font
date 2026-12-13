"""Ponts « naturels » pour pochoir en écriture liée.

Idée : un contre-poinçon (île de matière) naît là où un trait S passe sur un trait R.
Il a donc des pointes (angles aigus) aux croisements. Le pont prolonge le bord de S
au-delà de la pointe, à travers R, jusqu'à ressortir à l'extérieur : on a l'impression
que S passe devant R. La bande de matière gardée est posée du côté de R, d'une
largeur `width`, et se prolonge dans l'île et dans l'extérieur pour que l'attache ait
partout au moins `width` de large (y compris à la pointe de l'île).
"""
import math

import numpy as np
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.validation import make_valid

STEP = 2.0
MAX_SHAVE = 0.15  # rognage maximal du trait S par le lissage, en fraction de la largeur de pont


from fit import _generate as _fit_generate, _reparam as _fit_reparam, _bez as _fit_bez


def _polys(g):
    if g.is_empty:
        return []
    return [p for p in getattr(g, "geoms", [g]) if isinstance(p, Polygon) and not p.is_empty]


def _unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def _rot(v, a):
    c, s = math.cos(a), math.sin(a)
    return np.array([c * v[0] - s * v[1], s * v[0] + c * v[1]])


class Ring:
    """Contour échantillonné ; l'encre est toujours à gauche (polygone orienté)."""

    def __init__(self, coords, kind):
        ls = LineString(coords)
        n = max(24, int(ls.length / STEP))
        d = np.linspace(0, ls.length, n, endpoint=False)
        self.pts = np.array([ls.interpolate(x).coords[0] for x in d])
        self.n, self.kind = n, kind
        self.line = ls

    def p(self, i):
        return self.pts[i % self.n]

    def reflex_corners(self):
        """Angles rentrants pour l'encre, vifs ou légèrement arrondis (deux échelles)."""
        out = self._reflex(8.0, 35.0)
        for c in self._reflex(16.0, 25.0):
            if all(np.linalg.norm(c.pt - o.pt) > 12 for o in out):
                out.append(c)
        return out

    def _reflex(self, h, min_turn):
        k = max(1, int(h / STEP))
        a = self.pts - np.roll(self.pts, k, axis=0)
        b = np.roll(self.pts, -k, axis=0) - self.pts
        turn = np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1))
        out = []
        for i in np.where(turn < -math.radians(min_turn))[0]:
            win = turn[[(i + j) % self.n for j in range(-k, k + 1)]]
            if turn[i] <= win.min():
                out.append(Corner(self, int(i), k))
        return out


class Corner:
    def __init__(self, ring, i, k, smooth=False):
        self.ring, self.i, self.k, self.smooth = ring, i, k, smooth
        self.pt = ring.p(i)
        if smooth:
            # point courant d'un contour lisse : on prolonge sa tangente en ligne droite
            t = _unit(ring.p(i + 1) - ring.p(i - 1))
            self.a = self.b = t
            self.ka = self.kb = 0.0
            return
        # directions des deux bords, mesurées un peu à l'écart de l'arrondi éventuel
        self.a = _unit(ring.p(i - k) - ring.p(i - 3 * k))      # bord arrivant
        self.b = _unit(ring.p(i + 3 * k) - ring.p(i + k))      # bord partant
        self.ka = self._curv(-1)
        self.kb = self._curv(+1)

    def _curv(self, sgn):
        r, i, k = self.ring, self.i, self.k
        p0, p1, p2 = r.p(i + sgn * 6 * k), r.p(i + sgn * 4 * k), r.p(i + sgn * 2 * k)
        u, v = _unit(p1 - p0), _unit(p2 - p1)
        ang = math.atan2(u[0] * v[1] - u[1] * v[0], u @ v)
        kap = ang / (np.linalg.norm(p1 - p0) + 1e-9)
        return float(np.clip(kap, -1 / 120, 1 / 120))

    def edge_from(self, forward, length):
        """Points du bord en partant de la pointe (forward = bord partant, sinon bord arrivant à rebours)."""
        m = int(length / STEP)
        idx = range(self.i + 1, self.i + m + 1) if forward else range(self.i - 1, self.i - m - 1, -1)
        return [tuple(self.ring.p(j)) for j in idx]


def _hermite(p0, t0, p1, t1, n=40):
    m = np.linalg.norm(p1 - p0)
    t = np.linspace(0, 1, n)[:, None]
    h00, h10, h01, h11 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2
    return h00 * p0 + h10 * m * t0 + h01 * p1 + h11 * m * t1


def _bending(pts):
    d = np.diff(pts, axis=0)
    ang = np.arctan2(d[:-1, 0] * d[1:, 1] - d[:-1, 1] * d[1:, 0], (d[:-1] * d[1:]).sum(1))
    return float((ang**2).sum()), float(np.abs(ang).max(initial=0))


def _inside_ratio(ink_p, pts):
    mid = pts[2:-2]
    return sum(ink_p.contains(Point(p)) for p in mid) / max(1, len(mid))


def _candidates(ink, corners, all_corners, width, max_len, classify):
    """Tracés possibles depuis les angles rentrants qui bordent la zone à attacher.
    classify(point) -> pénalité de destination, ou None si la destination ne convient pas."""
    ink_p = prep(ink.buffer(0.5))
    out = []
    for c in corners:
        # deux bords prolongeables : le bord arrivant (R à droite) ou le bord partant à rebours (R à gauche)
        for cont_in in (True, False):
            t0 = c.a if cont_in else -c.b
            kap = c.ka if cont_in else c.kb  # courbure dans le sens du prolongement
            side = "right" if cont_in else "left"
            back = c.edge_from(forward=not cont_in, length=5 * width)[::-1]
            # 1) prolongement libre (arc de même courbure) jusqu'à ressortir de l'encre
            p, d, path, s = c.pt.copy(), t0.copy(), [c.pt.copy()], 0.0
            ok = False
            while s < max_len:
                p = p + d * STEP
                d = _rot(d, kap * STEP)
                s += STEP
                path.append(p.copy())
                if s >= 6 and not ink_p.contains(Point(p)):
                    ok = s > 6.5  # sinon : le prolongement ne rentre même pas dans l'encre
                    break
            if ok:
                pen = classify(p + d * 0.3 * width)
                if pen is not None:
                    pts = np.array(path)
                    fwd = [tuple(p + d * x) for x in np.arange(STEP, 2 * width, STEP)]
                    out.append(dict(kind="prolongement", pts=pts, side=side, back=back, fwd=fwd, dest=pen,
                                    length=s, bend=_bending(pts)[0], corner=c))
            # 2) raccord tangent vers un cran rentrant (là où le bord de S ressort)
            for q in all_corners:
                dist = np.linalg.norm(q.pt - c.pt)
                if dist < 4 or dist > max_len:
                    continue
                t1 = q.b if cont_in else -q.a
                fwd = q.edge_from(forward=cont_in, length=5 * width)
                pen = classify(np.array(fwd[min(len(fwd) - 1, int(0.5 * width / STEP))]))
                if pen is None:
                    continue
                pts = _hermite(c.pt, t0, q.pt, t1)
                bend, worst = _bending(pts)
                if worst > math.radians(25) or _inside_ratio(ink_p, pts) < 0.92:
                    continue
                out.append(dict(kind="raccord", pts=pts, side=side, back=back, fwd=fwd, dest=pen,
                                length=float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()),
                                bend=bend, corner=c))
    for cand in out:
        # Un raccord relie deux angles d'un même croisement de traits : c'est le cas naturel,
        # même long (il suit le bord d'un trait). Un prolongement libre traverse souvent un délié
        # au bout d'une boucle : seulement en dernier recours.
        cand["score"] = cand["length"] / (3 * width) + 6 * cand["bend"] + cand["dest"] \
            + (0 if cand["kind"] == "raccord" else 2.5)
    return sorted(out, key=lambda c: c["score"])


def _trim_ext(ext, side, width, ink_p, max_len):
    """Garde le prolongement (ordonné depuis l'extrémité du pont) tant que son décalage de
    `width` tombe encore dans l'encre du trait d'en face ; s'arrête dès qu'il en ressort.
    Le nouveau contour suit ainsi le bord opposé décalé, jusqu'à rejoindre le contour d'origine.
    Renvoie (points gardés, points de raccord progressif si le contre-poinçon reste plus
    étroit que `width` sur toute la longueur permise)."""
    if len(ext) < 2:
        return ext, []
    pts = np.array(ext)
    outside, s, entered, last_in = 0, 0.0, False, 0
    for k in range(1, len(pts)):
        s += float(np.linalg.norm(pts[k] - pts[k - 1]))
        t = _unit(pts[k] - pts[k - 1])
        nrm = side * np.array([-t[1], t[0]])   # côté de la bande, dans le sens de parcours
        if ink_p.contains(Point(pts[k] + nrm * (width - 1.0))):
            entered, outside, last_in = True, 0, k
        else:
            outside += 1
        # le trait d'en face peut ne commencer qu'un peu plus loin (jonction en biais) :
        # on ne s'arrête qu'après l'avoir rencontré puis quitté
        if entered and outside >= 3:
            return [tuple(p) for p in pts[:k + 1]], []
        if not entered and s > 2 * width:
            return [tuple(pts[0])], []
        if s > max_len and entered:
            tail = [tuple(p) for p in pts[k:k + int(3 * width / STEP) + 1]]
            return [tuple(p) for p in pts[:k + 1]], tail
    return [tuple(p) for p in pts[:last_in + 1]], []


def _fade_poly(tail, side, width):
    """Bande qui s'amincit de `width` à 0 le long de `tail` (raccord sans marche)."""
    if len(tail) < 3:
        return Polygon()
    p = np.array(tail)
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
    nrm = side * np.stack([-t[:, 1], t[:, 0]], axis=1)
    u = np.linspace(0, 1, len(p))
    f = 1 - u * u * (3 - 2 * u)   # raccord tangent aux deux bouts (smoothstep)
    off = p + nrm * (width * f)[:, None]
    return Polygon(np.vstack([p, off[::-1]])).buffer(0)


def band_cut(path, side, width, ink, anchor):
    """Encre à retirer : tout ce qui, du côté `side` (+1 gauche, -1 droite) de `path`, est à
    moins de `width` de ce tracé, en un seul morceau accroché à `anchor`. Le nouveau contour
    est donc le tracé décalé de `width` ; il s'arrête de lui-même là où il rejoint le
    contour d'origine du trait coupé."""
    ls = LineString(path).simplify(0.15)
    band = ls.buffer(side * width, single_sided=True, join_style=1)
    cut = make_valid(band.intersection(ink))
    keep = [p for p in _polys(cut) if p.distance(anchor) < 1.0 and p.area > 1]
    return unary_union(keep) if keep else Polygon()


def _arc_index(pts, length, from_end=False):
    """Indice du point situé à `length` (abscisse curviligne) du début, ou de la fin."""
    seq = pts[::-1] if from_end else pts
    s = 0.0
    for k in range(1, len(seq)):
        s += float(np.linalg.norm(seq[k] - seq[k - 1]))
        if s >= length:
            return len(pts) - 1 - k if from_end else k
    return None


def _smooth_join(back, core, fwd, width, sgn=0, stats=None):
    """Bord conservé d'un raccord : au lieu de suivre le bord de S jusqu'aux crans puis la
    courbe de liaison (ce qui ondule à la jonction des traits), on trace une seule courbe
    lisse (Bézier cubique, tangente au bord de part et d'autre) qui épouse le bord de S en
    amont et en aval du croisement. On prend la plus grande portée qui reste fidèle au bord."""
    back, fwd = np.array(back), np.array(fwd)
    if len(back) < 4 or len(fwd) < 4:
        return None
    for span in (2.0, 1.6, 1.2, 0.8, 0.5):
        L = span * width
        i0 = _arc_index(back, L, from_end=True)
        i1 = _arc_index(fwd, L)
        if i0 is None or i1 is None or i0 < 1 or i1 >= len(fwd) - 1:
            continue
        samples = np.vstack([back[i0:], fwd[:i1 + 1]])
        full = np.vstack([back[i0:], core[1:-1], fwd[:i1 + 1]])
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(full, axis=0), axis=1))]
        u_all = d / d[-1]
        nb = len(back) - i0
        u = np.r_[u_all[:nb], u_all[len(full) - (i1 + 1):]]
        t1 = _unit(back[i0 + 1] - back[i0 - 1])
        t2 = _unit(fwd[i1 - 1] - fwd[i1 + 1])
        ctrl = _fit_generate(samples, u, t1, t2)
        for _ in range(4):
            u = _fit_reparam(ctrl, samples, u)
            ctrl = _fit_generate(samples, u, t1, t2)
        err = np.linalg.norm(_fit_bez(ctrl, u) - samples, axis=1).max()
        curve = _fit_bez(ctrl, np.linspace(0, 1, max(8, int(d[-1] / STEP))))
        # la courbe ne doit pas s'écarter franchement du tracé d'origine au croisement
        dev = LineString(full).hausdorff_distance(LineString(curve))
        if not (err < 0.15 * width and dev < 0.3 * width):
            continue
        # Fondu : loin du croisement on garde le bord d'origine, près du croisement la courbe
        # lisse ; entre les deux, mélange progressif (smoothstep), sans marche ni rognage franc.
        on = _fit_bez(ctrl, u)
        sb = np.r_[0, np.cumsum(np.linalg.norm(np.diff(back[i0:], axis=0), axis=1))]      # depuis l'extrémité
        sf = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fwd[:i1 + 1][::-1], axis=0), axis=1))][::-1]
        t = np.clip(np.r_[sb, sf] / (0.7 * L), 0, 1)
        wgt = (t * t * (3 - 2 * t))[:, None]
        blended = samples + wgt * (on - samples)
        ub, uf = u[nb - 1], u[nb]
        mid = _fit_bez(ctrl, np.linspace(ub, uf, max(4, int((uf - ub) * d[-1] / STEP))))[1:-1]
        # rognage du trait S le long de ses bords réels : il ferait une marche au bord du pont
        tang = np.gradient(samples, axis=0)
        tang /= np.maximum(np.linalg.norm(tang, axis=1), 1e-9)[:, None]
        nl = np.c_[-tang[:, 1], tang[:, 0]]
        shave = float(np.max(-sgn * np.sum((blended - samples) * nl, axis=1))) if sgn else 0.0
        if stats is not None:
            stats.append((span, round(err, 1), round(shave, 1)))
        if shave > MAX_SHAVE * width:
            continue
        smooth = np.vstack([blended[:nb], mid, blended[nb:]])
        return ([tuple(p) for p in back[:i0]] + [tuple(p) for p in smooth] + [tuple(p) for p in fwd[i1 + 1:]],
                smooth)
    return None


def strip_of(cand, width, ink):
    """Pont le long du bord du trait qui passe dessus (S), posé du côté du trait coupé (R)."""
    sgn = 1 if cand["side"] == "left" else -1
    core = np.array(cand["pts"])
    path = list(cand["back"]) + [tuple(p) for p in core[(1 if cand["back"] else 0):]] + list(cand["fwd"])
    anchor = LineString(core).buffer(0.5)
    if cand["kind"] == "raccord":
        sm = _smooth_join(cand["back"], core, cand["fwd"], width, sgn)
        if sm is not None:
            path, curve = sm
            anchor = LineString(curve).buffer(0.5)
    cut = band_cut(path, sgn, width, ink, anchor)
    return cut.buffer(0.3).buffer(-0.3)


def analyse(ink, width, margin=None):
    """Plaque découpée : îles libres et zones reliées au reste par un col plus fin que ~0,9 × width."""
    margin = margin or 2.5 * width
    frame = box(*ink.bounds).buffer(margin, join_style=2)
    plate = make_valid(frame.difference(ink))
    edge = frame.exterior.buffer(margin / 2)
    r = 0.45 * width
    opened = plate.buffer(-r, join_style=1).buffer(r, join_style=1)
    main = unary_union([p for p in _polys(opened) if p.intersects(edge)])
    regions = [("île", p) for p in _polys(plate) if not p.intersects(edge) and p.area > (0.3 * width) ** 2]
    weak = make_valid(plate.difference(main.buffer(0.5)))
    bodies = [p for p in _polys(opened) if not p.intersects(edge) and p.area > 0.5 * width * width]
    for comp in _polys(weak):
        if any(comp.intersects(b) for b in bodies) and not any(comp.intersects(rg) for _, rg in regions):
            regions.append(("attache fine", comp))
    # pointes fines (aiguilles au bout des contre-poinçons) : signalées, pas corrigées
    tips = [p for p in _polys(weak) if p.area > (0.3 * width) ** 2 and not any(p.intersects(rg) for _, rg in regions)]
    return dict(frame=frame, plate=plate, main=main, regions=regions, bodies=bodies, tips=unary_union(tips) if tips else Polygon())


def widen_neck(ink, R, main, width, rings):
    """Contre-poinçon ouvert mais par un passage trop étroit (a, d, p, D…) : on retaille
    l'un des deux bords du passage. Le nouveau bord est le bord d'en face décalé de `width`,
    prolongé de part et d'autre tant qu'il entame encore l'encre, puis raccordé en douceur."""
    contact = make_valid(R.intersection(main.buffer(2.0)))
    zones = _polys(contact)
    if not zones:
        return None
    c = np.array(max(zones, key=lambda z: z.area).centroid.coords[0])
    local = make_valid(ink.intersection(Point(c).buffer(1.5 * width)))
    pieces = sorted(_polys(local), key=lambda p: p.distance(Point(c)))
    if len(pieces) < 2:
        return None
    ink_p = prep(ink.buffer(-0.5))
    options = []
    for keep in pieces[:2]:
        kp = prep(keep.buffer(1.0))
        best = None
        for r in rings:
            d = np.linalg.norm(r.pts - c, axis=1)
            for idx in np.argsort(d)[:40]:
                if kp.contains(Point(r.pts[idx])):
                    if best is None or d[idx] < best[0]:
                        best = (d[idx], r, int(idx))
                    break
        if best is None:
            continue
        _, r, i0 = best
        m = int(5 * width / STEP)
        path = [tuple(r.p(i0 + j)) for j in range(-m, m + 1)]
        # encre à gauche du contour : la plaque, et le bord d'en face à retailler, sont à droite
        cut = band_cut(path, -1, width, ink, Point(c).buffer(0.75 * width))
        cut = make_valid(cut.difference(keep.buffer(0.3)))
        if not cut.is_empty:
            options.append(cut)
    if not options:
        return None
    cut = min(options, key=lambda x: x.area)
    return dict(kind="élargissement", pts=np.array([c]), corner=None, score=0), cut.buffer(0.3).buffer(-0.3)


def thinnest_crossing(ink, R, main, width):
    """Dernier recours (0, 6, 9 : contre-poinçon lisse, sans croisement de traits) : pont
    classique à l'endroit où le trait est le plus fin, coupé selon la normale au trait."""
    ring = orient(Polygon(R.exterior), 1.0).exterior
    L = ring.length
    pts = [np.array(ring.interpolate(d).coords[0]) for d in np.arange(0, L, STEP)]
    inside = prep(ink.buffer(0.5))
    target = main.buffer(2.0)
    best = None
    for i, p in enumerate(pts):
        t = _unit(pts[(i + 1) % len(pts)] - pts[i - 1])
        for nrm in (np.array([-t[1], t[0]]), np.array([t[1], -t[0]])):
            q, s = p.copy(), 0.0
            while s < 6 * width:
                q = q + nrm * STEP
                s += STEP
                if not inside.contains(Point(q)):
                    break
            if s < 4 or s >= 6 * width or not target.contains(Point(q + nrm * 2)):
                continue
            if best is None or s < best[0]:
                best = (s, p, q, nrm)
    if best is None:
        return None
    s, p, q, nrm = best
    seg = LineString([p - nrm * 3, q + nrm * 3])
    info = dict(kind="trait fin", pts=np.array([p, q]), corner=None, score=0)
    return info, seg.buffer(width / 2, cap_style=2)


def fill_thin_counters(geom, width):
    """Contre-poinçons plus étroits que le pont sur toute leur longueur (queue du q…) :
    les attacher déformerait la lettre, on les remplit."""
    filled = []
    for p in _polys(geom):
        for h in p.interiors:
            hole = Polygon(h)
            if hole.buffer(-0.45 * width).is_empty:
                filled.append(hole)
    if not filled:
        return geom, []
    return make_valid(unary_union([geom] + filled)).buffer(0), filled


def stencilize(geom, width, max_len=None, max_iter=12, debug=None):
    """Ajoute des ponts jusqu'à ce que toute la plaque tienne par des attaches d'au moins ~width."""
    max_len = max_len or 9 * width
    # fentes quasi fermées (< 6 unités ≈ 0,25 mm pour des capitales de 3 cm) : le laser ne
    # les ouvrirait pas, et l'ajustement en courbes les refermerait ; on les ferme d'emblée
    geom = make_valid(geom.buffer(3.0).buffer(-3.0))
    geom, _ = fill_thin_counters(geom, width)
    bridges = []
    for _ in range(max_iter):
        an = analyse(geom, width)
        if not an["regions"]:
            break
        kind, R = max(an["regions"], key=lambda kr: kr[1].area)
        others = [rg for _, rg in an["regions"] if rg is not R]
        rings = []
        for p in _polys(geom):
            p = orient(p, 1.0)
            rings += [Ring(p.exterior.coords, "ext")] + [Ring(h.coords, "hole") for h in p.interiors]
        all_corners = [c for r in rings for c in r.reflex_corners()]
        Rb = prep(R.buffer(1.5))
        src = [c for c in all_corners if Rb.contains(Point(c.pt))]
        main_near = prep(an["main"].buffer(0.8 * width))
        R_in = prep(R.buffer(0.5))
        others_p = [prep(o.buffer(0.5)) for o in others]

        def classify(pt):
            P = Point(pt)
            if R_in.contains(P):
                return None
            if main_near.contains(P):
                return 0.0
            if any(o.contains(P) for o in others_p):
                return 0.6  # relie deux zones entre elles : il faudra encore un pont
            return None

        cands = _candidates(geom, src, all_corners, width, max_len, classify)
        if debug is not None:
            debug.append(cands)
        # ordre de préférence : croisement de traits > passage existant élargi >
        # bord lisse prolongé (raccord puis prolongement) > prolongement depuis une pointe
        raccords = [c for c in cands if c["kind"] == "raccord"]
        wide = widen_neck(geom, R, an["main"], width, rings) if not raccords and kind == "attache fine" else None
        smooth = []
        if not raccords and wide is None:
            pts_src = [Corner(r, i, 1, smooth=True) for r in rings for i in range(0, r.n, 3)
                       if Rb.contains(Point(r.pts[i]))]
            smooth = _candidates(geom, pts_src, all_corners, width, max_len, classify)
            smooth.sort(key=lambda c: (c["kind"] != "raccord", c["score"]))
        if raccords:
            info, s = raccords[0], strip_of(raccords[0], width, geom)
        elif wide is not None:
            info, s = wide
        elif smooth and (smooth[0]["kind"] == "raccord" or not cands):
            info, s = smooth[0], strip_of(smooth[0], width, geom)
        elif cands:
            info, s = cands[0], strip_of(cands[0], width, geom)
        else:
            fb = thinnest_crossing(geom, R, an["main"], width)
            if fb is None:
                print(f"  ! {kind} : aucun pont possible")
                break
            info, s = fb
        bridges.append((info, s))
        geom = clean(make_valid(geom.difference(s)).buffer(0))
    return clean(geom), unary_union([s for _, s in bridges]) if bridges else Polygon(), bridges


def clean(geom, r=0.8):
    """Supprime les éclats et fentes de moins de 2r unités (sans effet visible : 2r ≈ 0,07 mm
    pour des capitales de 3 cm) qui feraient se recouper les contours une fois en courbes."""
    g = make_valid(geom).buffer(-r).buffer(r).buffer(r).buffer(-r)
    return unary_union([p for p in _polys(make_valid(g)) if p.area > 4])
