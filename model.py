"""Computes all references for the tones and the coach from the 15 fastest laps and stores them in model.pkl."""
import os, pickle, sys
import numpy as np
import braking as BT
L = BT.L; BT.REG.append(globals()); EARLIER = 10      # metres by which AI brake points are moved earlier as a precaution
def model_file(): return os.path.join(BT.folder(), 'model.pkl')
def built_at(): return os.path.getmtime(model_file()) if os.path.exists(model_file()) else 0
def load():
    if not built_at(): return None
    with open(model_file(), 'rb') as h: M = pickle.load(h)
    for g in BT.REG:
        if 'SHORT' in g: g['SHORT'] = M['short']
    return M

def profile(pts):
    """Target curves per corner and metre: brake (eases off), throttle (builds up), speed. Taken from the fastest passes."""
    K = list(BT.laps()); out = {}; gz = BT.throttle_point(pts); smooth = lambda y, n: np.convolve(np.pad(y, n//2, 'edge'), np.ones(n)/n, 'valid')[:len(y)]
    for p in pts:
        nx = min([q for q in pts if q > p], default=L); end = min(nx-5, p+420); G = np.arange(p-60, end); rows = []
        for k in K:
            m = k['pos']*L; w = np.flatnonzero((m > p-90) & (m < end+20) & (k['t'] > .3)); b = w[(k['brake'][w] > .05) & (m[w] < p+230)]
            if not len(b): continue
            gas = np.where(w > b[-1], k['gas'][w], 0); f = np.maximum.accumulate(gas); lift = bool(((f > .7) & (gas < f-.4) & (m[w] < end)).any())
            T = np.interp([p-50, end], m[w], k['t'][w]); rows.append((T[1]-T[0], lift, [np.interp(G, m[w], y) for y in (k['brake'][w], gas, k['speed'][w])]))
        rows.sort(key=lambda r: r[0]); top = rows[:5]; no_lift = [r for r in rows if not r[1]][:5] or top
        br = np.median([r[2][0] for r in top], 0); br = np.maximum.accumulate(br[::-1])[::-1]     # full until the release
        ga = np.maximum.accumulate(np.median([r[2][1] for r in no_lift], 0))
        out[p] = dict(m0=p-60, br=smooth(br, 25), gas=smooth(ga, 25) if p in gz or BT.source() == 'ai' and nx-p >= 250 else None, v=np.median([r[2][2] for r in top], 0))
    return out

def lines(pts, R):
    """Usual line per corner (median of the 5 fastest passes) from 170 m before it to beyond it, with the inward direction."""
    K = list(BT.laps()); out = {}
    for p in pts:
        G = np.arange(p-170, p+260); X = []
        for k in K:
            m = k['pos']*L; u = np.where(m > p+L/2, m-L, np.where(m < p-L/2, m+L, m)); w = np.flatnonzero((u > p-200) & (u < p+290)); o = w[np.argsort(u[w])]
            t = np.interp([p-50, p+250], u[o], k['t'][o]); X.append((t[1]-t[0], np.interp(G, u[o], k['x'][o]), np.interp(G, u[o], k['z'][o]), np.interp(R[p]['b1'], u[o], k['speed'][o])))
        X.sort(key=lambda q: q[0]); x = np.median([q[1] for q in X[:5]], 0); z = np.median([q[2] for q in X[:5]], 0); dx, dz = np.gradient(x), np.gradient(z); h = np.hypot(dx, dz)
        n = np.array([-dz/h, dx/h]); i = int(R[p]['b2']-G[0]); n = n if n[:, min(i, len(G)-1)]@R[p]['inside'] > 0 else -n
        v = R[p]['vmin']/3.6; out[p] = dict(x=x, z=z, n=n, r=v*v/15)      # radius from speed and roughly 1.5 g of lateral force
    return out

def inside(M, p, off, x, z):
    """How many metres further inside than usual (only beyond the normal spread of 1.5 m, at most 5)."""
    Q = M['lin'][p]; i = int(np.clip(off+170, 0, len(Q['x'])-1)); w = (x-Q['x'][i])*Q['n'][0][i]+(z-Q['z'][i])*Q['n'][1][i]
    return float(np.clip(w-1.5, 0, 5)) if abs(w) < 14 else 0.
def corner_speed(M, p, w): return max(1-2.5*w/M['lin'][p]['r'], .6)**.5          # tighter line = smaller radius = less corner speed
def earlier(M, p, w):
    """Metres by which the brake point is earlier on this line."""
    v = M['refs'][p]['vmin']/3.6; return (v*v-(v*corner_speed(M, p, w))**2)/2/M['dyn'].a[p]

def build():
    """Builds the model; braking zones that cannot be evaluated are dropped one by one."""
    if not BT.source(): return None
    pts = [p for p in BT.brake_points() if 60 < p < L-40]; M = None
    while pts and M is None:
        try: M = _build(pts)
        except (ValueError, IndexError, KeyError):
            for p in pts:
                try: M = _build([q for q in pts if q != p]); print('Dropped zone', p); break
                except (ValueError, IndexError, KeyError): pass
            else: pts = pts[:-1]
    if M is None: return None
    os.makedirs(BT.folder(), exist_ok=True); F = model_file()
    with open(F+'.tmp', 'wb') as h: pickle.dump(M, h)
    os.replace(F+'.tmp', F); return M

def _build(pts):
    import coach as C
    C.SHORT = tuple(p for p, q in zip(pts, pts[1:]+[L+pts[0]]) if q-p < 250); M = dict(source=BT.source(), short=C.SHORT, pts=pts, dyn=BT.Dyn(pts), refs=C.refs(pts), prof=profile(pts)); M['lin'] = lines(pts, M['refs'])
    if M['source'] == 'ai': M['dyn'].off = {p: o-EARLIER for p, o in M['dyn'].off.items()}
    if not all(np.isfinite([M['dyn'].a[p], M['dyn'].v[p], M['refs'][p]['vmin'], M['prof'][p]['v'].sum()]).all() for p in pts): raise ValueError
    return M
def main():
    if len(sys.argv) > 2 and not BT.select(*sys.argv[1:3]): return
    M = build()
    if M: print('Source', 'AI laps' if M['source'] == 'ai' else 'own laps', 'zones', M['pts'], 'short', M['short'])
    for p in M['pts'] if M else []: print(p, f"brake point {p+M['dyn'].off[p]:.0f}", 'half brake at', int(M['prof'][p]['m0']+np.argmax((M['prof'][p]['br'] < .5))), 'half throttle at', None if M['prof'][p]['gas'] is None else int(M['prof'][p]['m0']+np.argmax(M['prof'][p]['gas'] > .5)))
if __name__ == '__main__': main()
