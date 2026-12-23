"""Zeichnet die Runden aller anderen Autos (KI oder Mitspieler) auf und schätzt aus ihrer Bewegung Tempo, Bremse und Gas.
python ki.py   Ausgabe: runden/ki_<strecke>/*_ki.csv und strecke.json (Länge und Bezugslinie aus deiner eigenen Fahrt)"""
import glob, json, math, os, struct, time
import numpy as np
from pfade import RUN
N = 2000; HZ = 60; MAXF = 30
# Fahrwerte GT3 (m/s²) in Abhängigkeit vom Tempo v in m/s: Rollen, Vollbremsung, Vollgas; angepasst an eigenen Runden
ROLL, VOLLB, VOLLG = (3.03, .00023), (11.37, .00105), (-.00326, .24161, -.76891)

def glatt(y, sek, g=2, abl=0):
    """Gleitendes Polynom (Savitzky-Golay) über sek Sekunden, optional Ableitung."""
    h = max(int(sek*HZ/2), g); x = np.arange(-h, h+1)/HZ; c = np.linalg.pinv(np.vander(x, g+1, increasing=True))[abl]*(1 if abl < 2 else 2)
    p = np.concatenate([2*y[0]-y[h:0:-1], y, 2*y[-1]-y[-2:-h-2:-1]]); return np.convolve(p, c[::-1], 'valid')

def bewegung(t, x, y, z):
    """Tempo, Längsbeschleunigung (ohne Steigungsanteil) und Krümmung aus der Bahn, auf HZ gerastert."""
    T = np.arange(t[0], t[-1], 1/HZ); X, Y, Z = (np.interp(T, t, q) for q in (x, y, z)); vx, vz = glatt(X, .3, 2, 1), glatt(Z, .3, 2, 1); v = np.hypot(vx, vz)
    a = glatt(v, .25, 2, 1)+9.81*glatt(Y, .6, 2, 1)/np.maximum(v, 5); ax, az = glatt(X, .4, 2, 2), glatt(Z, .4, 2, 2)
    return T, X, Z, v, a, (vx*az-vz*ax)/np.maximum(v, 5)
def pedale(v, a):
    roll = ROLL[0]+ROLL[1]*v*v; vb = VOLLB[0]+VOLLB[1]*v*v; vg = np.maximum(np.polyval(VOLLG, v), .3)
    br = np.clip((-a-roll-.8)/(vb-roll-.8), 0, 1); g = np.clip((a+roll)/(vg+roll)/.85, 0, 1); br[br < .06] = 0; g[br > 0] = 0; return br, g

def runde(t, x, y, z, pos, L):
    T, X, Z, v, a, q = bewegung(t, x, y, z); br, g = pedale(v, a); P = np.interp(T, t, pos)
    return np.c_[T-t[0], np.clip(P/L, 0, .99999), X, Z, v*3.6, g, br, 0*v, 0*v, SEITE*q/9.81]
SEITE = -1
KOPF = 't,pos,x,z,speed,gas,brake,steer,gear,glat'

class Strecke:
    """Bezugslinie aus der eigenen Fahrt; ordnet jedem Punkt eine Streckenposition zu."""
    def __init__(s, ordner):
        s.o = ordner; s.f = os.path.join(ordner, 'strecke.json'); s.L = None; s.v = None; s.b = np.full((N, 2), np.nan)
        if os.path.exists(s.f): d = json.load(open(s.f)); s.fertig(d['L'], np.array(d['linie']))
    def fertig(s, L, C):
        s.L = L; s.C = C; d = np.roll(C, -1, 0)-np.roll(C, 1, 0); s.T = d/np.hypot(*d.T)[:, None]
    def eigen(s, pos, x, z):
        if s.L: return
        v, s.v = s.v, (pos*N, x, z)
        if v and 0 < pos*N-v[0] < 12:                      # Bahn genau an den Rasterpunkten ablesen
            for k in range(math.ceil(v[0]-.5), math.floor(pos*N-.5)+1): f = (k+.5-v[0])/(pos*N-v[0]); s.b[k % N] = v[1]+f*(x-v[1]), v[2]+f*(z-v[2])
        ok = np.isfinite(s.b[:, 0])
        if ok.sum() < .97*N: return
        i = np.flatnonzero(ok); luecke = np.diff(np.r_[i, i[0]+N]).max()
        if luecke > 12: return
        C = np.c_[[np.interp(np.arange(N), i, s.b[i, j], period=N) for j in (0, 1)]].T; C = (np.roll(C, 1, 0)+C+np.roll(C, -1, 0))/3; L = 4226 if s.o.lower().endswith('ki_misano') else int(round(np.hypot(*(np.roll(C, -1, 0)-C).T).sum()))
        os.makedirs(s.o, exist_ok=True); json.dump(dict(L=L, linie=C.round(2).tolist()), open(s.f, 'w')); s.fertig(L, C); print('Track line complete,', L, 'm', flush=True)
    def ort(s, P, i0=None):
        """P: (n,2). i0: letzter Index je Punkt (-1 = unbekannt). Gibt Position in m, Abstand und Index."""
        n = len(P); J = np.zeros(n, int); i0 = np.full(n, -1) if i0 is None else i0; neu = i0 < 0
        if (~neu).any(): w = (i0[~neu, None]+np.arange(-20, 41)) % N; q = P[~neu]; J[~neu] = w[np.arange(len(q)), ((s.C[w]-q[:, None])**2).sum(2).argmin(1)]
        for k in np.flatnonzero(neu): J[k] = ((s.C-P[k])**2).sum(1).argmin()
        e = P-s.C[J]; return ((J+.5)*s.L/N+(e*s.T[J]).sum(1)) % s.L, np.hypot(*e.T), J

class Autos:
    def __init__(s, strecke): s.s = strecke; s.puffer = []; s.a = {}; s.n = 0
    def feed(s, t, C):
        """C: {id: (x, y, z)}"""
        if s.s.L is None:
            s.puffer.append((t, C)); s.puffer = s.puffer[-20000:]; return
        if s.puffer: p, s.puffer = s.puffer, []; [s._feed(*q) for q in p]
        s._feed(t, C)
    def _feed(s, t, C):
        if not C: return
        ids = list(C); P = np.array([(C[i][0], C[i][2]) for i in ids]); i0 = []
        for i, p in zip(ids, P):
            a = s.a.get(i)
            if a and (t-a['t'] > .5 or math.hypot(*(p-a['p'])) > 60): a = s.a.pop(i) and None
            i0.append(a['j'] if a else -1)
        pos, ab, J = s.s.ort(P, np.array(i0))
        for i, p, q, d, j in zip(ids, P, pos, ab, J):
            a = s.a.setdefault(i, dict(r=None, lap=0, q=q)); L = s.s.L
            if a['q'] > .9*L and q < .1*L:                                   # Ziellinie
                f = (L-a['q'])/max(L-a['q']+q, .1); tz = a['t']+f*(t-a['t'])
                if a['r']: s.ende(i, a, tz)
                a['r'] = []; a['tz'] = tz; a['lap'] += 1; a['weg'] = 0
            if d > 30: a['weg'] = a.get('weg', 0)+1
            if a['r'] is not None and (not a['r'] or t > a['r'][-1][0]): a['r'].append((t, p[0], C[i][1], p[1], q))
            a.update(t=t, p=p, q=q, j=j if d < 60 else -1)
    def ende(s, i, a, tz):
        R = np.array(a['r']); lz = tz-a['tz']; L = s.s.L
        if a.get('weg') or len(R) < 15*lz or np.diff(R[:, 0]).max() > .4 or lz < 30 or R[0, 4] > 60 or R[-1, 4] < L-60: return
        q = np.maximum.accumulate(R[:, 4]); F = sorted(glob.glob(os.path.join(s.s.o, '*_ki.csv')), key=lambda f: int(f.split('_')[-2])); ms = int(lz*1000)
        if F and ms > 1.03*int(F[0].split('_')[-2]) or len(F) >= MAXF and ms >= int(F[-1].split('_')[-2]): return
        D = runde(R[:, 0], R[:, 1], R[:, 2], R[:, 3], q, L); D[:, 0] += R[0, 0]-a['tz']; s.n += 1
        fn = os.path.join(s.s.o, f"{time.strftime('%Y%m%d-%H%M%S')}{s.n:04d}_c{i}_L{a['lap']:02d}_{ms}_ki.csv")
        np.savetxt(fn+'.tmp', D, '%.5f', ',', header=KOPF, comments=''); os.replace(fn+'.tmp', fn)
        for f in F[MAXF-1:]: os.remove(f)                                    # nur eigene KI-Dateien, die langsamsten
        print(time.strftime('%H:%M:%S'), f'Car {i}: {ms/1000:.3f} s', flush=True)

def lesen(b):
    n = struct.unpack_from('<i', b, 252)[0]; pid = struct.unpack_from('<i', b, 1216)[0]
    if not 1 < n <= 60: return {}
    ids = struct.unpack_from('<60i', b, 976); K = {ids[i]: struct.unpack_from('<3f', b, 256+12*i) for i in range(n)}
    return {i: c for i, c in K.items() if i != pid and all(map(math.isfinite, c)) and (c[0] or c[2])}

def main():
    import accshm as A
    print('AI lap recorder running.', flush=True); pg = None; last = 0; name = None; T = 0; cur = None; wand = time.time(); paket = None; S = K = None
    while True:
        try:
            if pg is None or time.time()-last > 5:
                last = time.time(); old, pg = pg, None
                for q in old or (): q.close()
                pg = A.open_all(); tr = A.static(pg[2].read())['track']
                if tr and tr != name: name = tr; S = Strecke(os.path.join(RUN, 'ki_'+tr)); K = Autos(S); print('Track:', tr, flush=True)
            b = pg[1].read(); g = A.graphics(b); id0 = struct.unpack_from('<i', b, 0)[0]
            if id0 != paket and K:
                paket = id0; w = time.time(); dc = (g['cur']-cur)/1000 if cur is not None else -1
                if g['status'] == 2:
                    T += dc if 0 < dc < .5 else min(w-wand, 1); K.feed(T, lesen(b))        # Spieluhr, sonst Wanduhr
                    if not g['inpit'] and not g['pitlane']: S.eigen(g['pos'], g['x'], g['z'])
                elif g['status'] == 0: K.a.clear(); K.puffer.clear()
                cur = g['cur']; wand = w
            time.sleep(.012)
        except OSError: pg = None; time.sleep(3)
if __name__ == '__main__':
    try: main()
    except KeyboardInterrupt: pass
