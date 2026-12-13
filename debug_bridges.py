import sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import stencil as st, preview as pv, bridges as br
font, gs, cmap = st.load(700)
XH, CAP = font["OS/2"].sxHeight, font["OS/2"].sCapHeight
chars = sys.argv[1] if len(sys.argv) > 1 else "BoefAlè"
out = sys.argv[2] if len(sys.argv) > 2 else "/private/tmp/claude-501/s/367413323300/scratchpad/debug.png"
fig, axes = plt.subplots(2, len(chars), figsize=(3.2*len(chars), 8))
for col, ch in enumerate(chars):
    g = st.glyph_geometry(gs, cmap[ord(ch)])
    w = 0.10 * (CAP if ch.isupper() else XH)
    dbg = []
    s, b, info = br.stencilize(g, w, debug=dbg)
    ax = axes[0, col]
    pv.add(ax, g, fc="#ddd", ec="#999", lw=.5)
    for it, cands in enumerate(dbg):
        for k, c in enumerate(cands[:6][::-1]):
            if c["corner"] is None: continue
            xs, ys = c["pts"][:, 0], c["pts"][:, 1]
            ax.plot(xs, ys, lw=2.2 if k == len(cands[:6]) - 1 else .8, color="red" if k == len(cands[:6]) - 1 else "#39f")
        for c in cands:
            if c["corner"] is not None: ax.plot(*c["corner"].pt, "k.", ms=4)
    ax.set_title(f"{ch}  w={w:.0f}  " + " | ".join(f'{c["kind"][:4]} {c["score"]:.1f}' for c in (dbg[0][:3] if dbg else [])), fontsize=7)
    rep = br.analyse(s, w)
    ax2 = axes[1, col]
    pv.add(ax2, rep["plate"], fc="#c8a27a", ec="#7a5a3a", lw=.4)
    pv.add(ax2, rep["tips"], fc="#f90", ec="none", alpha=.8)
    for _, rg in rep["regions"]: pv.add(ax2, rg, fc="#e33", ec="none", alpha=.8)
    ax2.set_title(f"à reprendre {len(rep['regions'])} · pointes fines {len(br._polys(rep['tips']))} · {len(info)} ponts", fontsize=8)
    for a in (ax, ax2):
        a.set_aspect("equal"); a.axis("off"); a.set_xlim(rep["frame"].bounds[0], rep["frame"].bounds[2]); a.set_ylim(rep["frame"].bounds[1], rep["frame"].bounds[3])
fig.tight_layout(); fig.savefig(out, dpi=110)
