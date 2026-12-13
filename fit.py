"""Polylignes -> courbes de Bézier (algorithme de Schneider), puis quadratiques TrueType.

Les contours issus du traitement géométrique sont des polylignes denses. On les découpe aux
angles vifs (bords des ponts, pointes), puis on ajuste des cubiques par moindres carrés avec
une tolérance de quelques centièmes d'em, converties ensuite en quadratiques (cu2qu).
"""
import math

import numpy as np
from fontTools.cu2qu import curve_to_quadratic


def _unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


def _bez(ctrl, t):
    t = np.asarray(t)[:, None]
    u = 1 - t
    return u**3 * ctrl[0] + 3 * u * u * t * ctrl[1] + 3 * u * t * t * ctrl[2] + t**3 * ctrl[3]


def _bez_d1(ctrl, t):
    t = np.asarray(t)[:, None]
    u = 1 - t
    return 3 * (u * u * (ctrl[1] - ctrl[0]) + 2 * u * t * (ctrl[2] - ctrl[1]) + t * t * (ctrl[3] - ctrl[2]))


def _bez_d2(ctrl, t):
    t = np.asarray(t)[:, None]
    return 6 * ((1 - t) * (ctrl[2] - 2 * ctrl[1] + ctrl[0]) + t * (ctrl[3] - 2 * ctrl[2] + ctrl[1]))


def _chord_params(pts):
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    return d / d[-1] if d[-1] > 0 else d


def _generate(pts, u, t1, t2):
    p0, p3 = pts[0], pts[-1]
    b0, b1, b2, b3 = (1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u**3
    A1, A2 = np.outer(b1, t1), np.outer(b2, t2)
    C = np.array([[np.sum(A1 * A1), np.sum(A1 * A2)], [np.sum(A1 * A2), np.sum(A2 * A2)]])
    tmp = pts - (np.outer(b0 + b1, p0) + np.outer(b2 + b3, p3))
    X = np.array([np.sum(A1 * tmp), np.sum(A2 * tmp)])
    det = C[0, 0] * C[1, 1] - C[0, 1] * C[1, 0]
    seg = np.linalg.norm(p3 - p0)
    a1 = a2 = 0.0
    if abs(det) > 1e-12:
        a1 = (X[0] * C[1, 1] - X[1] * C[0, 1]) / det
        a2 = (C[0, 0] * X[1] - C[1, 0] * X[0]) / det
    if a1 < 1e-6 * seg or a2 < 1e-6 * seg:
        a1 = a2 = seg / 3
    return np.array([p0, p0 + t1 * a1, p3 + t2 * a2, p3])


def _reparam(ctrl, pts, u):
    d = _bez(ctrl, u) - pts
    d1, d2 = _bez_d1(ctrl, u), _bez_d2(ctrl, u)
    num = np.sum(d * d1, axis=1)
    den = np.sum(d1 * d1, axis=1) + np.sum(d * d2, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        nu = np.where(np.abs(den) > 1e-12, u - num / den, u)
    return np.clip(nu, 0, 1)


def _max_err(ctrl, pts, u):
    d = np.linalg.norm(_bez(ctrl, u) - pts, axis=1)
    i = int(np.argmax(d))
    return d[i], i


def _fit(pts, t1, t2, err, depth=0):
    if len(pts) == 2 or depth > 12:
        dist = np.linalg.norm(pts[-1] - pts[0]) / 3
        return [np.array([pts[0], pts[0] + t1 * dist, pts[-1] + t2 * dist, pts[-1]])]
    u = _chord_params(pts)
    ctrl = _generate(pts, u, t1, t2)
    e, split = _max_err(ctrl, pts, u)
    if e < err:
        return [ctrl]
    if e < 4 * err:
        for _ in range(12):
            u = _reparam(ctrl, pts, u)
            ctrl = _generate(pts, u, t1, t2)
            e, split = _max_err(ctrl, pts, u)
            if e < err:
                return [ctrl]
    split = min(max(split, 1), len(pts) - 2)
    tc = _unit(pts[split - 1] - pts[split + 1])
    return _fit(pts[:split + 1], t1, tc, err, depth + 1) + _fit(pts[split:], -tc, t2, err, depth + 1)


def _dedupe(ring):
    out = [ring[0]]
    for p in ring[1:]:
        if np.linalg.norm(p - out[-1]) > 0.05:
            out.append(p)
    if np.linalg.norm(out[-1] - out[0]) <= 0.05:
        out.pop()
    return np.array(out)


def _densify(ring, step=1.5):
    """Ajoute des points sur les segments longs : sinon l'ajustement n'est contraint qu'aux
    extrémités d'un bord droit et peut gonfler entre elles."""
    out = []
    n = len(ring)
    for i in range(n):
        p, q = ring[i], ring[(i + 1) % n]
        k = max(1, int(np.ceil(np.linalg.norm(q - p) / step)))
        out.extend(p + (q - p) * (j / k) for j in range(k))
    return np.array(out)


def _corners(ring, win=4.0, angle=32.0):
    """Indices des angles vifs, mesurés à ±win unités le long du contour."""
    n = len(ring)
    seg = np.linalg.norm(np.roll(ring, -1, axis=0) - ring, axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    L = cum[-1]
    idx = []
    turn = np.zeros(n)
    for i in range(n):
        # voisins à distance ~win de part et d'autre
        a = i
        while (cum[i] - cum[a % n] + L) % L < win and (i - a) < n - 1:
            a -= 1
        b = i
        while (cum[b % n] - cum[i] + L) % L < win and (b - i) < n - 1:
            b += 1
        v1, v2 = ring[i] - ring[a % n], ring[b % n] - ring[i]
        turn[i] = abs(math.atan2(v1[0] * v2[1] - v1[1] * v2[0], v1 @ v2))
    lim = math.radians(angle)
    for i in range(n):
        if turn[i] > lim and turn[i] >= turn[(i - 1) % n] and turn[i] >= turn[(i + 1) % n]:
            if not idx or i - idx[-1] > 2:
                idx.append(i)
    return idx


def ring_to_cubics(ring, err=0.8):
    """Contour fermé (n,2) -> liste de cubiques (4,2) bout à bout."""
    ring = _dedupe(np.asarray(ring, dtype=float))
    if len(ring) < 3:
        return []
    ring = _densify(ring)
    n = len(ring)
    cs = _corners(ring)
    if not cs:
        # contour lisse : on coupe en deux points opposés, tangentes continues
        cs_smooth = [0, n // 2]
        out = []
        for k in range(2):
            i0, i1 = cs_smooth[k], cs_smooth[(k + 1) % 2]
            run = ring[i0:i1 + 1] if i1 > i0 else np.vstack([ring[i0:], ring[:i1 + 1]])
            t1 = _unit(ring[(i0 + 1) % n] - ring[(i0 - 1) % n])
            t2 = -_unit(ring[(i1 + 1) % n] - ring[(i1 - 1) % n])
            out += _fit(run, t1, t2, err)
        return out
    out = []
    for k in range(len(cs)):
        i0, i1 = cs[k], cs[(k + 1) % len(cs)]
        run = ring[i0:i1 + 1] if i1 > i0 else np.vstack([ring[i0:], ring[:i1 + 1]])
        if len(run) < 2:
            continue
        if len(run) == 2:
            out.append(np.array([run[0], run[0] + (run[1] - run[0]) / 3, run[0] + 2 * (run[1] - run[0]) / 3, run[1]]))
            continue
        t1 = _unit(run[min(2, len(run) - 1)] - run[0])
        t2 = _unit(run[max(-3, -len(run))] - run[-1])
        out += _fit(run, t1, t2, err)
    return out


def _is_simple(cubics):
    from shapely.geometry import LinearRing
    t = np.linspace(0, 1, 12, endpoint=False)
    pts = np.vstack([_bez(c, t) for c in cubics])
    return len(pts) >= 3 and LinearRing(pts).is_simple


def draw_ring(pen, ring, err=0.8, qerr=0.5):
    """Trace un contour fermé dans un TTGlyphPen, en quadratiques. Si l'ajustement fait se
    recouper le contour (passages très étroits), on resserre la tolérance."""
    for e in (err, 0.4, 0.15):
        cubics = ring_to_cubics(ring, e)
        if cubics and _is_simple(cubics):
            break
    else:
        r = _dedupe(np.asarray(ring, dtype=float))  # dernier recours : segments droits
        cubics = [np.array([r[i], r[i], r[(i + 1) % len(r)], r[(i + 1) % len(r)]]) for i in range(len(r))]
    if not cubics:
        return 0
    pen.moveTo(tuple(round(v) for v in cubics[0][0]))
    for c in cubics:
        if np.linalg.norm(c[3] - c[0]) < 0.5 and np.linalg.norm(c[1] - c[0]) < 0.5:
            continue
        chord = c[3] - c[0]
        L = np.linalg.norm(chord)
        if L > 0:
            nrm = np.array([-chord[1], chord[0]]) / L
            if abs((c[1] - c[0]) @ nrm) < 0.3 and abs((c[2] - c[0]) @ nrm) < 0.3:
                pen.lineTo(tuple(round(v) for v in c[3]))
                continue
        q = curve_to_quadratic([tuple(p) for p in c], qerr)
        pts = [tuple(round(v) for v in p) for p in q[1:]]
        if len(pts) == 1:
            pen.lineTo(pts[0])
        else:
            pen.qCurveTo(*pts)
    pen.closePath()
    return len(cubics)
