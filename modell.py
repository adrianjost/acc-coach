"""Berechnet aus den 15 schnellsten Runden alle Vorgaben für Töne und Coach und legt sie in modell.pkl ab."""
import os, pickle, sys
import numpy as np
import bremston as BT
L = BT.L; BT.REG.append(globals()); FRUEH = 10      # Meter, um die KI-Bremspunkte vorsichtshalber früher liegen
def datei(): return os.path.join(BT.ordner(), 'modell.pkl')
def zeit(): return os.path.getmtime(datei()) if os.path.exists(datei()) else 0
def laden():
    if not zeit(): return None
    with open(datei(), 'rb') as h: M = pickle.load(h)
    for g in BT.REG:
        if 'SHORT' in g: g['SHORT'] = M['short']
    return M

def profile(pts):
    """Sollverlauf je Kurve pro Meter: Bremse (fällt sanft ab), Gas (steigt sanft an), Tempo. Aus den schnellsten Durchgängen."""
    K = list(BT.laps()); out = {}; gz = BT.gaspunkt(pts); glatt = lambda y, n: np.convolve(np.pad(y, n//2, 'edge'), np.ones(n)/n, 'valid')[:len(y)]
    for p in pts:
        nx = min([q for q in pts if q > p], default=L); end = min(nx-5, p+420); G = np.arange(p-60, end); rows = []
        for k in K:
            m = k['pos']*L; w = np.flatnonzero((m > p-90) & (m < end+20) & (k['t'] > .3)); b = w[(k['brake'][w] > .05) & (m[w] < p+230)]
            if not len(b): continue
            gas = np.where(w > b[-1], k['gas'][w], 0); f = np.maximum.accumulate(gas); lift = bool(((f > .7) & (gas < f-.4) & (m[w] < end)).any())
            T = np.interp([p-50, end], m[w], k['t'][w]); rows.append((T[1]-T[0], lift, [np.interp(G, m[w], y) for y in (k['brake'][w], gas, k['speed'][w])]))
        rows.sort(key=lambda r: r[0]); top = rows[:5]; ohne = [r for r in rows if not r[1]][:5] or top
        br = np.median([r[2][0] for r in top], 0); br = np.maximum.accumulate(br[::-1])[::-1]     # voll bis zum Lösen
        ga = np.maximum.accumulate(np.median([r[2][1] for r in ohne], 0))
        out[p] = dict(m0=p-60, br=glatt(br, 25), gas=glatt(ga, 25) if p in gz or BT.quelle() == 'ki' and nx-p >= 250 else None, v=np.median([r[2][2] for r in top], 0))
    return out

def linien(pts, R):
    """Übliche Linie je Kurve (Median der 5 schnellsten Durchgänge) von 170 m davor bis dahinter, mit Richtung nach innen."""
    K = list(BT.laps()); out = {}
    for p in pts:
        G = np.arange(p-170, p+260); X = []
        for k in K:
            m = k['pos']*L; u = np.where(m > p+L/2, m-L, np.where(m < p-L/2, m+L, m)); w = np.flatnonzero((u > p-200) & (u < p+290)); o = w[np.argsort(u[w])]
            t = np.interp([p-50, p+250], u[o], k['t'][o]); X.append((t[1]-t[0], np.interp(G, u[o], k['x'][o]), np.interp(G, u[o], k['z'][o]), np.interp(R[p]['b1'], u[o], k['speed'][o])))
        X.sort(key=lambda q: q[0]); x = np.median([q[1] for q in X[:5]], 0); z = np.median([q[2] for q in X[:5]], 0); dx, dz = np.gradient(x), np.gradient(z); h = np.hypot(dx, dz)
        n = np.array([-dz/h, dx/h]); i = int(R[p]['b2']-G[0]); n = n if n[:, min(i, len(G)-1)]@R[p]['innen'] > 0 else -n
        v = R[p]['vmin']/3.6; out[p] = dict(x=x, z=z, n=n, r=v*v/15)      # Radius aus Tempo und rund 1,5 g Querkraft
    return out

def innen(M, p, off, x, z):
    """Wie viele Meter weiter innen als sonst (nur was über die normale Streuung von 1,5 m hinausgeht, höchstens 5)."""
    Q = M['lin'][p]; i = int(np.clip(off+170, 0, len(Q['x'])-1)); w = (x-Q['x'][i])*Q['n'][0][i]+(z-Q['z'][i])*Q['n'][1][i]
    return float(np.clip(w-1.5, 0, 5)) if abs(w) < 14 else 0.
def tempo(M, p, w): return max(1-2.5*w/M['lin'][p]['r'], .6)**.5          # engere Linie = kleinerer Radius = weniger Kurventempo
def frueher(M, p, w):
    """Meter, um die der Bremspunkt auf dieser Linie früher liegt."""
    v = M['refs'][p]['vmin']/3.6; return (v*v-(v*tempo(M, p, w))**2)/2/M['dyn'].a[p]

def bauen():
    """Baut das Modell; Bremszonen, die sich nicht auswerten lassen, fallen einzeln weg."""
    if not BT.quelle(): return None
    pts = [p for p in BT.punkte() if 60 < p < L-40]; M = None
    while pts and M is None:
        try: M = _bauen(pts)
        except (ValueError, IndexError, KeyError):
            for p in pts:
                try: M = _bauen([q for q in pts if q != p]); print('Dropped zone', p); break
                except (ValueError, IndexError, KeyError): pass
            else: pts = pts[:-1]
    if M is None: return None
    os.makedirs(BT.ordner(), exist_ok=True); F = datei()
    with open(F+'.tmp', 'wb') as h: pickle.dump(M, h)
    os.replace(F+'.tmp', F); return M

def _bauen(pts):
    import coach as C
    C.SHORT = tuple(p for p, q in zip(pts, pts[1:]+[L+pts[0]]) if q-p < 250); M = dict(quelle=BT.quelle(), short=C.SHORT, pts=pts, dyn=BT.Dyn(pts), refs=C.refs(pts), prof=profile(pts)); M['lin'] = linien(pts, M['refs'])
    if M['quelle'] == 'ki': M['dyn'].off = {p: o-FRUEH for p, o in M['dyn'].off.items()}
    if not all(np.isfinite([M['dyn'].a[p], M['dyn'].v[p], M['refs'][p]['vmin'], M['prof'][p]['v'].sum()]).all() for p in pts): raise ValueError
    return M
def main():
    if len(sys.argv) > 2 and not BT.setze(*sys.argv[1:3]): return
    M = bauen()
    if M: print('Source', 'AI laps' if M['quelle'] == 'ki' else 'own laps', 'zones', M['pts'], 'short', M['short'])
    for p in M['pts'] if M else []: print(p, f"brake point {p+M['dyn'].off[p]:.0f}", 'half brake at', int(M['prof'][p]['m0']+np.argmax((M['prof'][p]['br'] < .5))), 'half throttle at', None if M['prof'][p]['gas'] is None else int(M['prof'][p]['m0']+np.argmax(M['prof'][p]['gas'] > .5)))
if __name__ == '__main__': main()
