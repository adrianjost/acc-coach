"""Dynamic tones: two beeps as a countdown, then
BRAKE    = steady tone, high = full braking, falling = release the brake, silent = off the brake and roll
THROTTLE = continuous low hum, always below the brake tone, rises by just over an octave = more throttle; silent = full throttle reached"""
import ctypes as C, os, subprocess, sys, threading, time
from ctypes import wintypes as W
import numpy as np
import braking as BT, model
from paths import command
L = BT.L; BT.REG.append(globals()); SRC = dict(ai='AI laps', own='own laps'); SR = 44100; BLOCK = 441; NBUF = 5; CD1, CD2 = 1.5, .75; LAT = .07; LEAD = .12     # s: audio latency, reaction to the pitch

def gas_freq(g): return 120*2.5**float(np.clip((g-.3)/.6, 0, 1))      # 30 % throttle = 120 Hz, 90 % = 300 Hz, entirely below the brake tone (450-1400 Hz)

class HDR(C.Structure):
    _fields_ = [('lpData', C.c_void_p), ('len', W.DWORD), ('rec', W.DWORD), ('user', C.c_void_p), ('flags', W.DWORD), ('loops', W.DWORD), ('next', C.c_void_p), ('res', C.c_void_p)]
class FMT(C.Structure):
    _pack_ = 1; _fields_ = [('tag', W.WORD), ('ch', W.WORD), ('sr', W.DWORD), ('bps', W.DWORD), ('align', W.WORD), ('bits', W.WORD), ('cb', W.WORD)]

class Synth(threading.Thread):
    def __init__(s):
        super().__init__(daemon=True); s.f = 0.; s.a = 0.; s.kind = 'b'; s.beeps = []; s.ph = 0.; s.f0 = 600.; s.a0 = 0.; s.underruns = 0; s.n = 0; s.stop = False
    def tone(s, kind, f): s.kind = kind; s.f = f; s.a = .5
    def silence(s): s.a = 0.
    def beep(s, f=700): s.beeps.append([f, 0])
    def block(s):
        x = np.arange(1, BLOCK+1)/BLOCK
        if s.a > 0 and s.a0 < .01: s.f0 = s.f                 # a new tone starts directly at its pitch
        f1 = s.f0+(s.f-s.f0)*.35 if s.a > 0 else s.f0; a1 = s.a0+max(min(s.a-s.a0, .25), -.25)
        ph = s.ph+np.cumsum(s.f0+(f1-s.f0)*x)/SR; amp = s.a0+(a1-s.a0)*x; s.ph = ph[-1] % 1; s.f0, s.a0 = f1, a1
        y = np.sin(2*np.pi*ph)+.25*np.sin(6*np.pi*ph) if s.kind == 'b' else sum(np.sin(2*np.pi*k*ph)/k**.8 for k in range(1, 7))      # throttle: low hum, the harmonics keep it audible over the engine
        y *= amp*(.75 if s.kind == 'b' else .62)
        for q in list(s.beeps):
            n = np.arange(q[1], q[1]+BLOCK); D = int(SR*.07); y += .5*np.sin(2*np.pi*q[0]*n/SR)*np.clip(np.minimum(n, D-n)/200, 0, 1); q[1] += BLOCK
            if q[1] >= D: s.beeps.remove(q)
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
            free = [i for i, x in enumerate(H) if x.flags & 1]
            if len(free) == NBUF and s.n: s.underruns += 1
            for i in free: C.memmove(buf[i], s.block(), BLOCK*2); H[i].flags &= ~1; w.waveOutWrite(h, C.byref(H[i]), C.sizeof(HDR)); s.n += 1
            time.sleep(.002)

class Guide:
    """Turns position and speed into the current brake and throttle targets."""
    def __init__(s, syn, M): s.syn = syn; s.M = M; s.clear()
    def clear(s): s.w = 0.; s.p = None; s.ph = 0; s.m0 = None; s.full = 0; s.syn.silence()
    def update(s, M):
        """Takes over new references; the braking zones may have moved slightly."""
        s.M = M
        if s.p is not None and s.p not in M['pts']:
            q = min(M['pts'], key=lambda q: abs(q-s.p))
            if abs(q-s.p) < 60: s.p = q; s.ph = 3
            else: s.clear()
    def feed(s, now, m, kmh, x=None, z=None, gas=None):
        M = s.M; v = max(kmh/3.6, 1)
        if s.m0 is not None and (m-s.m0) % L > 60: s.clear()
        s.m0 = m; target = None
        if s.p is None or s.ph == 3:                     # look for the next corner
            for p in M['pts']:
                d = (p-m+L/2) % L - L/2
                if p == s.p or not 0 < d < 240: continue
                w = model.inside(M, p, -d, x, z) if x is not None and d < 165 else 0.
                if (d+M['dyn'].ahead(p, m, v)-model.earlier(M, p, w))/v-LAT < CD1: s.w = w; s.p = p; s.ph = 0; s.syn.silence(); s.full = 0; s.syn.beep(); break
        if s.p is None: return None
        p = s.p; P = M['prof'][p]; off = (m-p+L/2) % L - L/2
        if s.ph < 2:
            if x is not None and off > -165: s.w += .1*(model.inside(M, p, off, x, z)-s.w)
            r = (M['dyn'].ahead(p, m, v)-model.earlier(M, p, s.w)-off)/v-LAT      # seconds until the brake point
            if s.ph == 0 and r < CD2: s.ph = 1; s.syn.beep()
            if r <= 0: s.ph = 2
        if s.ph == 2 and x is not None and off < 90: s.w += .05*(model.inside(M, p, off, x, z)-s.w)
        factor = 1-(1-model.corner_speed(M, p, s.w))*float(np.clip((off-10)/60, 0, 1))      # towards turn-in the target speed drops to that of the tighter line
        later = min(2*s.w, 10)                           # on a tight line, get on the throttle later
        look = off+v*(LAT+LEAD); i = int(np.clip(look+60, 0, len(P['br'])-1)); dv = kmh-factor*P['v'][int(np.clip(off+60, 0, len(P['v'])-1))]; ig = int(np.clip(look+60-later, 0, len(P['br'])-1))
        if s.ph == 2:                                    # braking; faster than usual = longer and harder
            br = P['br'][i]; b = 1. if br > .97 and dv > -8 else float(np.clip(br+np.clip(.03*dv, -.5, .5)*(br > .02), 0, 1))
            done = i > int(np.flatnonzero(P['br'] >= .02)[-1])+20      # stop at the latest 20 m after the usual release
            if br < .02 and dv > 8 and not done: b = .35              # still clearly too fast: keep braking lightly
            if b < .12 or look > 300 or kmh < 45: s.ph = 2.5; s.syn.silence()
            else: target = ('b', b); s.syn.tone('b', 450+950*b)
        if s.ph == 2.5:                                  # coasting
            if P['gas'] is None: s.ph = 3
            elif P['gas'][ig] > .3 and (dv < 8 or P['gas'][ig] > .6): s.ph = 2.7
            elif look > 380: s.ph = 3
        if s.ph == 2.7:
            g = float(np.clip(P['gas'][ig]-.04*max(dv-3, 0), .05, 1)) if P['gas'][ig] < .9 else 1.
            if g >= .9: s.full = s.full or now             # full-throttle point reached: silent once the pedal is down, at the latest after 0.8 s
            if s.full and (gas is None or gas > .95 or now-s.full > .8): s.ph = 3; s.syn.silence()
            elif look > len(P['gas'])-62: s.ph = 3; s.syn.silence()
            else: target = ('g', g); s.syn.tone('g', gas_freq(g))
        if s.ph == 3 and off > 200 and off < 1e9: pass
        return target

def main():
    import accshm as A
    syn = Synth(); syn.start(); l = Guide(syn, None); time.sleep(.3)
    if '--quiet' not in sys.argv:                    # sound sample only on a normal start
        for _ in range(2): syn.beep(); time.sleep(.5)                              # sound sample: countdown, brake, throttle
        for b in [1]*8+list(np.linspace(1, .05, 14)): syn.tone('b', 450+950*b); time.sleep(.05)
        syn.silence(); time.sleep(.5)
        for g in np.linspace(.05, 1, 18): syn.tone('g', gas_freq(g)); time.sleep(.05)
        syn.silence()
    print('Tones running.', flush=True)
    pg = None; last = 0; ok = False; key = None; state = None; builder = None; tb = 0; mz = 0
    while True:
        try:
            if pg is None or time.time()-last > 5:
                last = time.time(); old, pg = pg, None
                for q in old or (): q.close()
                pg = A.open_all(); st = A.static(pg[2].read()); k = (st['track'], st['car'])
                if all(k) and (k != key or not ok): ok = BT.select(*k)
                if all(k) and k != key: key = k; l.clear(); l.M = None; mz = 0; state = None; print('Track:', *k, '' if model.built_at() else '- not learned yet: race the AI for 2-3 laps, or drive 3 valid laps alone', flush=True)
                if key and ok and (builder is None or builder.poll() is not None) and time.time()-tb > (45 if l.M else 5):
                    q = BT.source(); c = (q, BT.lap_files()[q == 'ai'][:15]) if q else None
                    if c and c != state and not (state is None and os.path.exists(model.model_file()) and model.built_at() > max(map(os.path.getmtime, c[1]))):       # the set of fastest laps changed: recompute in the background
                        builder = subprocess.Popen(command('model', *key), stdout=subprocess.DEVNULL, creationflags=0x4000); tb = time.time()
                    state = c
            if key and ok and model.built_at() != mz and l.ph in (0, 3) and (l.p is None or l.ph == 3): mz = model.built_at(); l.update(model.load()); print(time.strftime('%H:%M:%S'), 'New reference loaded, source:', SRC[l.M['source']], flush=True)
            b = pg[1].read(); g = A.graphics(b)
            if ok and l.M and g['status'] == 2 and not g['inpit'] and not g['pitlane']: q = A.physics(pg[0].read()); l.feed(time.time(), g['pos']*L, q['speed'], g['x'], g['z'], q['gas'])
            elif l.p is not None or syn.a: l.clear()
            time.sleep(.008)
        except OSError: pg = None; l.clear(); time.sleep(3)
