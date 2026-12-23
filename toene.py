"""Dynamische Töne: zwei tiefe Pieptöne als Countdown, dann
BREMSE = Dauerton, hoch = voll bremsen, sinkt = Bremse lösen, still = loslassen und rollen
GAS    = durchgehender Ton, tiefes Brummen, immer tiefer als der Bremston, steigt über gut eine Oktave = mehr Gas; still = Vollgas erreicht"""
import ctypes as C, os, subprocess, sys, threading, time
from ctypes import wintypes as W
import numpy as np
import bremston as BT, modell
from pfade import aufruf
L = BT.L; BT.REG.append(globals()); SRC = dict(ki='AI laps', eigen='own laps'); SR = 44100; BLOCK = 441; NBUF = 5; CD1, CD2 = 1.5, .75; LAT = .07; VORLAUF = .12     # s: Audiolatenz, Reaktion auf Tonhöhe

def gasf(g): return 120*2.5**float(np.clip((g-.3)/.6, 0, 1))      # 30 % Gas = 120 Hz, 90 % = 300 Hz, ganz unter dem Bremston (450-1400 Hz)

class HDR(C.Structure):
    _fields_ = [('lpData', C.c_void_p), ('len', W.DWORD), ('rec', W.DWORD), ('user', C.c_void_p), ('flags', W.DWORD), ('loops', W.DWORD), ('next', C.c_void_p), ('res', C.c_void_p)]
class FMT(C.Structure):
    _pack_ = 1; _fields_ = [('tag', W.WORD), ('ch', W.WORD), ('sr', W.DWORD), ('bps', W.DWORD), ('align', W.WORD), ('bits', W.WORD), ('cb', W.WORD)]

class Synth(threading.Thread):
    def __init__(s):
        super().__init__(daemon=True); s.f = 0.; s.a = 0.; s.art = 'b'; s.pieps = []; s.ph = 0.; s.f0 = 600.; s.a0 = 0.; s.leer = 0; s.n = 0; s.stop = False
    def ton(s, art, f): s.art = art; s.f = f; s.a = .5
    def still(s): s.a = 0.
    def piep(s, f=700): s.pieps.append([f, 0])
    def vollgas(s): s.a = 0.; s.pieps += [[2300, 0], [3070, -BLOCK*9]]      # heller Zweiklang nach oben
    def block(s):
        x = np.arange(1, BLOCK+1)/BLOCK
        if s.a > 0 and s.a0 < .01: s.f0 = s.f                 # neuer Ton startet direkt auf seiner Höhe
        f1 = s.f0+(s.f-s.f0)*.35 if s.a > 0 else s.f0; a1 = s.a0+max(min(s.a-s.a0, .25), -.25)
        ph = s.ph+np.cumsum(s.f0+(f1-s.f0)*x)/SR; amp = s.a0+(a1-s.a0)*x; s.ph = ph[-1] % 1; s.f0, s.a0 = f1, a1
        y = np.sin(2*np.pi*ph)+.25*np.sin(6*np.pi*ph) if s.art == 'b' else sum(np.sin(2*np.pi*k*ph)/k**.8 for k in range(1, 7))      # Gas: tiefes Brummen, Obertöne halten es über dem Motor hörbar
        y *= amp*(.75 if s.art == 'b' else .62)
        for q in list(s.pieps):
            n = np.arange(q[1], q[1]+BLOCK); D = int(SR*.07); y += .5*np.sin(2*np.pi*q[0]*n/SR)*np.clip(np.minimum(n, D-n)/200, 0, 1); q[1] += BLOCK
            if q[1] >= D: s.pieps.remove(q)
        return (np.clip(y, -1, 1)*30000).astype('<i2').tobytes()
    def run(s):
        w = C.WinDLL('winmm'); h = C.c_void_p(); fmt = FMT(1, 1, SR, SR*2, 2, 16, 0)
        w.waveOutOpen.argtypes = [C.POINTER(C.c_void_p), W.UINT, C.POINTER(FMT), C.c_void_p, C.c_void_p, W.DWORD]
        for n in ('waveOutPrepareHeader', 'waveOutWrite'): getattr(w, n).argtypes = [C.c_void_p, C.POINTER(HDR), W.UINT]
        e = w.waveOutOpen(C.byref(h), 0xFFFFFFFF, C.byref(fmt), None, None, 0)
        if e: print('Audio error', e, flush=True); return
        buf = [C.create_string_buffer(BLOCK*2) for _ in range(NBUF)]; H = []
        for b in buf: x = HDR(C.addressof(b), BLOCK*2); w.waveOutPrepareHeader(h, C.byref(x), C.sizeof(HDR)); x.flags |= 1; H.append(x)
        while not s.stop:
            frei = [i for i, x in enumerate(H) if x.flags & 1]
            if len(frei) == NBUF and s.n: s.leer += 1
            for i in frei: C.memmove(buf[i], s.block(), BLOCK*2); H[i].flags &= ~1; w.waveOutWrite(h, C.byref(H[i]), C.sizeof(HDR)); s.n += 1
            time.sleep(.002)

class Leit:
    """Macht aus Position und Tempo die aktuellen Vorgaben für Bremse und Gas."""
    def __init__(s, syn, M): s.syn = syn; s.M = M; s.clear()
    def clear(s): s.w = 0.; s.p = None; s.ph = 0; s.m0 = None; s.voll = 0; s.syn.still()
    def neu(s, M):
        """Neue Vorgaben übernehmen; die Bremszonen können sich dabei etwas verschoben haben."""
        s.M = M
        if s.p is not None and s.p not in M['pts']:
            q = min(M['pts'], key=lambda q: abs(q-s.p))
            if abs(q-s.p) < 60: s.p = q; s.ph = 3
            else: s.clear()
    def feed(s, now, m, kmh, x=None, z=None, gas=None):
        M = s.M; v = max(kmh/3.6, 1)
        if s.m0 is not None and (m-s.m0) % L > 60: s.clear()
        s.m0 = m; soll = None
        if s.p is None or s.ph == 3:                     # nächste Kurve suchen
            for p in M['pts']:
                d = (p-m+L/2) % L - L/2
                if p == s.p or not 0 < d < 240: continue
                w = modell.innen(M, p, -d, x, z) if x is not None and d < 165 else 0.
                if (d+M['dyn'].ahead(p, m, v)-modell.frueher(M, p, w))/v-LAT < CD1: s.w = w; s.p = p; s.ph = 0; s.syn.still(); s.voll = 0; s.syn.piep(); break
        if s.p is None: return None
        p = s.p; P = M['prof'][p]; off = (m-p+L/2) % L - L/2
        if s.ph < 2:
            if x is not None and off > -165: s.w += .1*(modell.innen(M, p, off, x, z)-s.w)
            r = (M['dyn'].ahead(p, m, v)-modell.frueher(M, p, s.w)-off)/v-LAT      # Sekunden bis zum Bremspunkt
            if s.ph == 0 and r < CD2: s.ph = 1; s.syn.piep()
            if r <= 0: s.ph = 2
        if s.ph == 2 and x is not None and off < 90: s.w += .05*(modell.innen(M, p, off, x, z)-s.w)
        fak = 1-(1-modell.tempo(M, p, s.w))*float(np.clip((off-10)/60, 0, 1))      # Zieltempo sinkt zum Einlenken hin auf das der engeren Linie
        spaet = min(2*s.w, 10)                           # auf enger Linie später ans Gas
        look = off+v*(LAT+VORLAUF); i = int(np.clip(look+60, 0, len(P['br'])-1)); dv = kmh-fak*P['v'][int(np.clip(off+60, 0, len(P['v'])-1))]; ig = int(np.clip(look+60-spaet, 0, len(P['br'])-1))
        if s.ph == 2:                                    # bremsen; schneller als üblich = länger und stärker
            br = P['br'][i]; b = 1. if br > .97 and dv > -8 else float(np.clip(br+np.clip(.03*dv, -.5, .5)*(br > .02), 0, 1))
            ende = i > int(np.flatnonzero(P['br'] >= .02)[-1])+20      # spätestens 20 m nach dem üblichen Lösen ist Schluss
            if br < .02 and dv > 8 and not ende: b = .35              # noch deutlich zu schnell: leicht weiterbremsen
            if b < .12 or look > 300 or kmh < 45: s.ph = 2.5; s.syn.still()
            else: soll = ('b', b); s.syn.ton('b', 450+950*b)
        if s.ph == 2.5:                                  # rollen
            if P['gas'] is None: s.ph = 3
            elif P['gas'][ig] > .3 and (dv < 8 or P['gas'][ig] > .6): s.ph = 2.7
            elif look > 380: s.ph = 3
        if s.ph == 2.7:
            g = float(np.clip(P['gas'][ig]-.04*max(dv-3, 0), .05, 1)) if P['gas'][ig] < .9 else 1.
            if g >= .9: s.voll = s.voll or now             # Vollgas-Punkt erreicht: still, sobald das Pedal unten ist, spätestens nach 0,8 s
            if s.voll and (gas is None or gas > .95 or now-s.voll > .8): s.ph = 3; s.syn.still()
            elif look > len(P['gas'])-62: s.ph = 3; s.syn.still()
            else: soll = ('g', g); s.syn.ton('g', gasf(g))
        if s.ph == 3 and off > 200 and off < 1e9: pass
        return soll

def main():
    import accshm as A
    syn = Synth(); syn.start(); l = Leit(syn, None); time.sleep(.3)
    if '--leise' not in sys.argv:                    # Hörprobe nur beim normalen Start
        for _ in range(2): syn.piep(); time.sleep(.5)                              # Hörprobe: Countdown, Bremse, Gas
        for b in [1]*8+list(np.linspace(1, .05, 14)): syn.ton('b', 450+950*b); time.sleep(.05)
        syn.still(); time.sleep(.5)
        for g in np.linspace(.05, 1, 18): syn.ton('g', gasf(g)); time.sleep(.05)
        syn.still()
    print('Tones running.', flush=True)
    pg = None; last = 0; ok = False; key = None; stand = None; bau = None; tb = 0; mz = 0
    while True:
        try:
            if pg is None or time.time()-last > 5:
                last = time.time(); old, pg = pg, None
                for q in old or (): q.close()
                pg = A.open_all(); st = A.static(pg[2].read()); k = (st['track'], st['car'])
                if all(k) and (k != key or not ok): ok = BT.setze(*k)
                if all(k) and k != key: key = k; l.clear(); l.M = None; mz = 0; stand = None; print('Track:', *k, '' if modell.zeit() else '- not learned yet: race the AI for 2-3 laps, or drive 3 valid laps alone', flush=True)
                if key and ok and (bau is None or bau.poll() is not None) and time.time()-tb > (45 if l.M else 5):
                    q = BT.quelle(); c = (q, BT.runden()[q == 'ki'][:15]) if q else None
                    if c and c != stand and not (stand is None and os.path.exists(modell.datei()) and modell.zeit() > max(map(os.path.getmtime, c[1]))):       # andere schnellste Runden: im Hintergrund neu rechnen
                        bau = subprocess.Popen(aufruf('model', *key), stdout=subprocess.DEVNULL, creationflags=0x4000); tb = time.time()
                    stand = c
            if key and ok and modell.zeit() != mz and l.ph in (0, 3) and (l.p is None or l.ph == 3): mz = modell.zeit(); l.neu(modell.laden()); print(time.strftime('%H:%M:%S'), 'New reference loaded, source:', SRC[l.M['quelle']], flush=True)
            b = pg[1].read(); g = A.graphics(b)
            if ok and l.M and g['status'] == 2 and not g['inpit'] and not g['pitlane']: q = A.physics(pg[0].read()); l.feed(time.time(), g['pos']*L, q['speed'], g['x'], g['z'], q['gas'])
            elif l.p is not None or syn.a: l.clear()
            time.sleep(.008)
        except OSError: pg = None; l.clear(); time.sleep(3)
