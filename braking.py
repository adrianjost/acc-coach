"""Load laps, find braking zones, compute the brake point from the speed."""
import glob, json, os
import numpy as np
from paths import DATA, LAP_DIR
CFG = os.path.join(DATA, 'brake_points.json')      # optional: hand-kept points for Misano in the 720S GT3
L = 4226; TRACK, CAR = '', ''; REG = [globals()]

_cache = {}
def select(track, car):
    """Switches all modules to this track and car. False while the track length is unknown."""
    global TRACK, CAR
    TRACK, CAR = track, car; f = os.path.join(LAP_DIR, 'ai_'+track, 'track.json'); l = 4226 if track.lower() == 'misano' else None
    try: l = l or json.load(open(f))['L']
    except (OSError, ValueError, KeyError): pass
    for g in REG: g['L'] = l or 4226
    return bool(l)
def folder(): return os.path.join(LAP_DIR, f'{TRACK}_{CAR}')
def lap_files():
    ms = lambda f: int(f.split('_')[-2])
    return [sorted(glob.glob(os.path.join(*o)), key=ms) for o in ((folder(), '*_ok.csv'), (LAP_DIR, 'ai_'+TRACK, '*_ai.csv'))]
def best_lap():
    """Your fastest valid lap on this track in ms, or None."""
    e = lap_files()[0]; return int(e[0].split('_')[-2]) if e else None
def source():
    """'own' from 3 valid laps if your best is at most 3 % slower than the AI, from 10 laps in any case; 'ai' before that."""
    e, k = lap_files(); ms = lambda f: int(f.split('_')[-2])
    if len(e) >= 3 and (len(k) < 3 or len(e) >= 10 or ms(e[0]) <= 1.03*ms(k[0])): return 'own'
    return 'ai' if len(k) >= 3 else None
def brake_points():
    """Brake points: the hand-kept list at Misano if there is one, otherwise computed from the laps."""
    if TRACK.lower() == 'misano' and CAR == 'mclaren_720s_gt3' and source() == 'own' and os.path.exists(CFG):
        with open(CFG) as h: return json.load(h)['points']
    return compute_points()
def laps(n=15):
    """The n fastest valid laps (cached within the process)."""
    q = source(); F = lap_files()[q == 'ai'][:n] if q else []
    for f in F:
        if f not in _cache:
            with open(f) as h: c = h.readline().strip().split(','); d = np.loadtxt(h, delimiter=',')
            _cache[f] = {q: d[:, j] for j, q in enumerate(c)}
        yield _cache[f]
def compute_points():
    al = []; n = 0
    for k in laps():
        n += 1; m = k['pos']*L; b = k['brake']
        for o in np.flatnonzero((b[1:] > .05) & (b[:-1] <= .05))+1:
            if b[o:o+25].max() > .6 and b[max(o-20, 0):o].max() <= .05 and k['t'][o] > 1: al.append(m[o])
    if not al: return []
    al.sort(); gr = [[al[0]]]
    for x in al[1:]:
        if x-gr[-1][-1] < 25: gr[-1].append(x)
        else: gr.append([x])
    gr = [g for g in gr if len(g) >= n/2]
    return [int(round(np.median(g))) for g in gr]
STEERING = {'mclaren_720s_gt3': (9.7617, .00577)}      # cars with a known steering model
def car_laps(car):
    """The 10 latest valid laps in this car, on any track."""
    return sorted(glob.glob(os.path.join(LAP_DIR, '*_'+glob.escape(car), '*_ok.csv')), key=os.path.basename)[-10:]
def steering(files):
    """Learns how much steering a car needs: steer = kc*g/v² + kg*g (curvature and lateral force). None if the laps do not give a clear answer."""
    P = []
    for f in files:
        with open(f) as h: c = h.readline().strip().split(','); t, v, y, s = np.loadtxt(h, delimiter=',', usecols=[c.index(q) for q in ('t', 'speed', 'glat', 'steer')]).T
        g = abs(y)*9.81; o = (v > 29) & (g > 5) & (t > 1); P.append(np.c_[g[o]/(v[o]/3.6)**2, g[o], np.where(y[o] > 0, -s[o], s[o])])
    P = np.concatenate(P) if P else np.empty((0, 3))
    if len(P) < 2000: return None
    A, r = P[:, :2], P[:, 2]; w = np.ones(len(P), bool)
    for _ in range(12):            # ignore slides: refit without the outliers
        k = np.linalg.lstsq(A[w], r[w], rcond=None)[0]; e = r-A@k; m = np.median(e[w]); d = 1.4826*np.median(abs(e[w]-m)); w = abs(e-m) < 2.5*d
    return (float(k[0]), float(k[1])) if 2 < k[0] < 40 and d < .01*k[0] else None
class Dyn:
    """Brake point by speed: braking distance ~ v²/(2a). a and the usual speed come from the recorded laps."""
    MAX_EARLY, MAX_LATE = 15, 60                 # at most this many metres earlier / later
    def __init__(s, pts):
        K = list(laps()); best = min(k['t'][-1] for k in K); K = [k for k in K if k['t'][-1] < best*1.03]; G = np.arange(L); s.v = {}; s.a = {}; s.off = {}
        V = []
        for k in K:
            o = k['t'] > 1; V.append(np.interp(G, k['pos'][o]*L, k['speed'][o]))
        s.prof = np.median(V, 0)/3.6
        for p in pts:
            A = []; W = []; O = []
            for k in K:
                m = k['pos']*L; b = np.flatnonzero((abs(m-p) < 45) & (k['brake'] > .05) & (k['t'] > 1))
                if not len(b): continue
                o = b[0]; e = o+np.argmax(k['brake'][o:] < .05); v0, v1 = k['speed'][o]/3.6, k['speed'][e]/3.6
                w = (m > p-50) & (m < p+250) & (k['t'] > .3); T = np.interp([p-50, p+250], m[w], k['t'][w]); O.append((T[1]-T[0], m[o]-p, v0))
                if m[e]-m[o] > 15: A.append((v0*v0-v1*v1)/2/(m[e]-m[o]))
            O = sorted(O)[:5]; s.off[p] = float(np.clip(np.median([x[1] for x in O]), -20, 20)); s.v[p] = float(np.median([x[2] for x in O])); s.a[p] = float(np.median(A))
    def shift(s, p, v):                # v in m/s at the brake point; + = brake later
        return s.off[p]+min(max((s.v[p]**2-v*v)/2/s.a[p], -s.MAX_EARLY), s.MAX_LATE) if p in s.v else 0
    def ahead(s, p, m, v):             # infer the speed at the brake point from the speed here
        return s.shift(p, s.v[p]+v-s.prof[int(m) % L]) if p in s.v else 0

def throttle_point(pts):
    """Where you got on the throttle in your 5 fastest passes without a later lift, and how fast you were there."""
    K = list(laps()); Z = {}
    for p in pts:
        nx = min([q for q in pts if q > p], default=L)
        if nx-p < 250: continue        # the next brake tone follows right away
        end = min(nx-10, p+420); o = []
        for k in K:
            m = k['pos']*L; t = k['t']; w = np.flatnonzero((m > p-50) & (m < end) & (t > .3)); b = w[(k['brake'][w] > .05) & (m[w] < p+230)]
            if not len(b): continue
            g = k['gas']; q = w[(w > b[-1]) & (g[w] > .3)]; i = next((j for j in q if g[j:j+14].min() > .3), None)
            if i is None: continue
            n = w[(w > i) & (t[w] < t[i]+2)]; mx = np.maximum.accumulate(g[n]); lift = bool(((mx > .7) & (g[n] < mx-.4)).any())
            T = np.interp([p-50, end], m[w], t[w]); o.append((T[1]-T[0], m[i], k['speed'][i], lift))
        good = sorted(x for x in o if not x[3])[:5]
        if len(good) >= 3: Z[p] = dict(m=float(np.median([x[1] for x in good])), v=float(np.median([x[2] for x in good])), all=[round(float(x[1])) for x in good])
    return Z
