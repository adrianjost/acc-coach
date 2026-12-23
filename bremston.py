"""Runden laden, Bremszonen finden, Bremspunkt nach Tempo berechnen."""
import glob, json, os
import numpy as np
from pfade import DATEN, RUN
CFG = os.path.join(DATEN, 'bremspunkte.json')      # optional: von Hand gepflegte Punkte für Misano im 720S GT3
L = 4226; TRACK, CAR = '', ''; REG = [globals()]

_cache = {}
def setze(track, car):
    """Stellt alle Module auf Strecke und Auto ein. False, solange die Streckenlänge unbekannt ist."""
    global TRACK, CAR
    TRACK, CAR = track, car; f = os.path.join(RUN, 'ki_'+track, 'strecke.json'); l = 4226 if track.lower() == 'misano' else None
    try: l = l or json.load(open(f))['L']
    except (OSError, ValueError, KeyError): pass
    for g in REG: g['L'] = l or 4226
    return bool(l)
def ordner(): return os.path.join(RUN, f'{TRACK}_{CAR}')
def runden():
    ms = lambda f: int(f.split('_')[-2])
    return [sorted(glob.glob(os.path.join(*o)), key=ms) for o in ((ordner(), '*_ok.csv'), (RUN, 'ki_'+TRACK, '*_ki.csv'))]
def quelle():
    """'eigen' ab 3 gültigen Runden, wenn deine beste höchstens 3 % langsamer als die KI ist, spätestens ab 10; vorher 'ki'."""
    e, k = runden(); ms = lambda f: int(f.split('_')[-2])
    if len(e) >= 3 and (len(k) < 3 or len(e) >= 10 or ms(e[0]) <= 1.03*ms(k[0])): return 'eigen'
    return 'ki' if len(k) >= 3 else None
def punkte():
    """Bremspunkte: in Misano die gepflegte Liste, sonst aus den Runden."""
    if TRACK.lower() == 'misano' and CAR == 'mclaren_720s_gt3' and quelle() == 'eigen' and os.path.exists(CFG):
        with open(CFG) as h: return json.load(h)['punkte']
    return berechnen()
def laps(n=15):
    """Die n schnellsten gültigen Runden (im Prozess zwischengespeichert)."""
    q = quelle(); F = runden()[q == 'ki'][:n] if q else []
    for f in F:
        if f not in _cache:
            with open(f) as h: c = h.readline().strip().split(','); d = np.loadtxt(h, delimiter=',')
            _cache[f] = {q: d[:, j] for j, q in enumerate(c)}
        yield _cache[f]
def berechnen():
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
class Dyn:
    """Bremspunkt nach Tempo: Bremsweg ~ v²/(2a). a und übliches Tempo stammen aus den eigenen Runden."""
    VOR, NACH = 15, 60                 # höchstens so viele Meter früher / später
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
    def shift(s, p, v):                # v in m/s am Bremspunkt; + = später bremsen
        return s.off[p]+min(max((s.v[p]**2-v*v)/2/s.a[p], -s.VOR), s.NACH) if p in s.v else 0
    def ahead(s, p, m, v):             # aus dem Tempo hier auf das Tempo am Bremspunkt schließen
        return s.shift(p, s.v[p]+v-s.prof[int(m) % L]) if p in s.v else 0

def gaspunkt(pts):
    """Wo du in deinen 5 schnellsten Durchgängen ohne späteres Lupfen aufs Gas gegangen bist, und wie schnell du dort warst."""
    K = list(laps()); Z = {}
    for p in pts:
        nx = min([q for q in pts if q > p], default=L)
        if nx-p < 250: continue        # gleich folgt der nächste Bremston
        end = min(nx-10, p+420); o = []
        for k in K:
            m = k['pos']*L; t = k['t']; w = np.flatnonzero((m > p-50) & (m < end) & (t > .3)); b = w[(k['brake'][w] > .05) & (m[w] < p+230)]
            if not len(b): continue
            g = k['gas']; q = w[(w > b[-1]) & (g[w] > .3)]; i = next((j for j in q if g[j:j+14].min() > .3), None)
            if i is None: continue
            n = w[(w > i) & (t[w] < t[i]+2)]; mx = np.maximum.accumulate(g[n]); lift = bool(((mx > .7) & (g[n] < mx-.4)).any())
            T = np.interp([p-50, end], m[w], t[w]); o.append((T[1]-T[0], m[i], k['speed'][i], lift))
        gut = sorted(x for x in o if not x[3])[:5]
        if len(gut) >= 3: Z[p] = dict(m=float(np.median([x[1] for x in gut])), v=float(np.median([x[2] for x in gut])), alle=[round(float(x[1])) for x in gut])
    return Z
