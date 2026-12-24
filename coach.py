"""Spoken live feedback after each braking zone, only when there is time before the next brake tone."""
import math, struct, subprocess, threading, time
import braking as BT
L = BT.L; BT.REG.append(globals())
PS = ("Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
      "$v=$s.GetInstalledVoices()|?{$_.Enabled -and $_.VoiceInfo.Culture.Name -like 'en*'}|select -First 1; if($v){$s.SelectVoice($v.VoiceInfo.Name)}; "
      "$s.Rate=3; [Console]::Out.WriteLine('Voice: '+$s.Voice.Name+' '+$s.Voice.Culture.Name); while($null -ne ($l=[Console]::In.ReadLine())){$s.Speak($l)}")

import numpy as np
SHORT = (137, 3118)                 # the next braking zone follows right away: short message only
def dur(t): return .35 + .075*len(t) + .12*sum(c.isdigit() for c in t)

def trace(k, p, ex):
    """Key data of one pass from a recorded lap."""
    m = k['pos']*L; w = np.flatnonzero((m > p-60) & (m < ex+10) & (k['t'] > .3)); return m, w

def refs(pts):
    """Best pass per corner, split into braking / mid corner / exit."""
    K = list(BT.laps()); R = {}
    for p in pts:
        nxt = min([q for q in pts if q > p], default=L); full = []; rows = []
        for k in K:
            m = k['pos']*L; w = np.flatnonzero((m > p+30) & (m < min(nxt, p+260)) & (k['t'] > 1)); vm = w[np.argmin(k['speed'][w])]
            f = np.flatnonzero((m > m[vm]) & (m < nxt) & (k['gas'] > .95)); full.append(m[f[0]] if len(f) else m[vm]+40)
        ex = min(float(np.median(full))+(15 if p in SHORT or nxt-p < 200 else 80), nxt-5)
        for k in K:
            m, w = trace(k, p, ex); T = np.interp([p-50, ex], m[w], k['t'][w]); rows.append((T[1]-T[0], k))
        _, k = min(rows, key=lambda r: r[0]); m, w = trace(k, p, ex); I = lambda x, n: float(np.interp(x, m[w], k[n][w]))
        z = w[(m[w] > p-50) & (m[w] < p+190) & (k['brake'][w] > .5)]; b1 = float(m[z[-1]])
        z = w[(m[w] > b1) & (m[w] < min(p+260, ex))]; b2 = float(m[z[np.argmin(k['speed'][z])]]); b2 = min(max(b2, b1+15), ex-15)
        turn = 1 if I(b2, 'glat') > 0 else -1; hx, hz = I(b2+4, 'x')-I(b2-4, 'x'), I(b2+4, 'z')-I(b2-4, 'z'); h = np.hypot(hx, hz)
        c = np.array([I(b2+15, 'x')+I(b2-15, 'x')-2*I(b2, 'x'), I(b2+15, 'z')+I(b2-15, 'z')-2*I(b2, 'z')]); nrm = np.array([-hz, hx])/h; nrm = nrm if nrm@c > 0 else -nrm
        z = w[(m[w] > p) & (-k['steer'][w]*turn > .1)]; f = w[(m[w] > b2-10) & (k['gas'][w] > .95)]
        gears = []                     # gear at the apex in the 4 fastest passes; only if at least 3 agree
        for _, q in sorted(rows, key=lambda r: r[0])[:4]:
            g = q['gear'][(q['pos']*L < b2) & (q['pos']*L > b2-60) & (q['gear'] > 0) & (q['t'] > .3)]; gears.append(int(g[-1]) if len(g) else 0)
        gear = max(set(gears), key=gears.count); gear = gear if gear and gears.count(gear) >= 3 else None
        R[p] = dict(gears=gears, gear=gear, exit=ex, b1=b1, b2=b2, t=[I(x, 't') for x in (p-50, b1, b2, ex)], vmin=float(k['speed'][w][(m[w] > b1) & (m[w] < ex)].min()), vin=I(p-50, 'speed'),
                    turn=turn, turnin=float(m[z[0]]) if len(z) else None, full=float(m[f[0]]) if len(f) else ex, x=I(b2, 'x'), z=I(b2, 'z'), inside=nrm.tolist(),
                    coast=float(np.diff(k['t'][w])[((k['gas'][w] < .1) & (k['brake'][w] < .03))[:-1]].sum()))
        # line: median of the 4 fastest passes at turn-in, apex and exit; the normal points inward
        R[p]['line'] = {}
        for name, pos in (('entry', max(R[p]['turnin'] or b1, p+5)), ('mid', b2), ('exit', ex-1)):
            Q = []
            for _, q in sorted(rows, key=lambda r: r[0])[:4]:
                o = (q['t'] > .3) & (abs(q['pos']*L-pos) < 40); Q.append([[np.interp(pos+e, q['pos'][o]*L, q[n][o]) for n in 'xz'] for e in (-4, 0, 4)])
            A = np.median(np.array(Q), 0); dx, dz = A[2]-A[0]; h = np.hypot(dx, dz); N = np.array([-dz, dx])/h
            if N@nrm < 0: N = -N       # nrm: inside at the apex
            R[p]['line'][name] = (float(pos), float(A[1][0]), float(A[1][1]), N.tolist())
        # throttle feedback in the middle of the straight: 3.7 s after the corner exit, if there is still time before the next brake tone
        R[p]['gas'] = None; n2 = nxt if nxt < L else L+min(pts)
        if p not in SHORT:
            Q = []
            for _, q in sorted(rows, key=lambda r: r[0])[:4]:
                o = (q['t'] > .3) & (q['pos']*L > b2-30); mm, tt, vv, gg = q['pos'][o]*L, q['t'][o], q['speed'][o], q['gas'][o]
                f = np.flatnonzero((gg > .95) & (mm > b2-10)); Q.append((np.interp(np.interp(ex, mm, tt)+3.7, tt, mm), mm, vv, mm[f[0]] if len(f) else ex))
            pos = float(np.median([a[0] for a in Q])); v = float(np.median([np.interp(pos, a[1], a[2]) for a in Q]))
            if (n2-pos)/(v/3.6)-1.05 > 2.6 and pos < L-5: R[p]['gas'] = dict(pos=pos, v=v, full=float(np.median([a[3] for a in Q])))
    return R

class Traffic:
    """Close fight: a car alongside or bumper to bumper (centre to centre at most 10 m ahead, 7 m behind)."""
    def __init__(s): s.p = None; s.h = (1, 0)
    def near(s, x, z, cars):
        if s.p:
            dx, dz = x-s.p[0], z-s.p[1]; d = (dx*dx+dz*dz)**.5
            if d > 1: s.h = (dx/d, dz/d); s.p = (x, z)
        else: s.p = (x, z)
        for cx, cz in cars:
            dx, dz = cx-x, cz-z; lon = dx*s.h[0]+dz*s.h[1]; lat = abs(dx*s.h[1]-dz*s.h[0])
            if lat < 8 and -7 < lon < 10: return True
        return False
def cars(b, x, z):
    n = struct.unpack_from('<i', b, 252)[0]
    if not 1 < n <= 60: return []
    C = [struct.unpack_from('<3f', b, 256+12*i) for i in range(n)]
    return [(c[0], c[2]) for c in C if all(map(math.isfinite, c)) and (c[0] or c[2]) and (c[0]-x)**2+(c[2]-z)**2 > .25]

class Coach:
    FAST, POINT = .35, 6            # s, metres
    PUSH = .0154                    # front sliding: this much more steering than needed, relative to kc
    def __init__(s, say, ref, dyn=None): s.say = say; s.dyn = BT.Dyn(list(ref)) if dyn is None else dyn; s.ref = ref; s.busy = 0; s.info = None; s.log = False; s.steering = None; s.note = None; s.earlier = None; s.clear()
    def clear(s): s.prev = s.z = s.msg = s.g = None
    def feed(s, now, m, kmh, gas, brake, pts, steer=0, glat=0, x=0, zz=0, near=False, gear=0):
        if s.prev is None: s.prev = (now, m, brake); return
        t0, m0, _ = s.prev; s.prev = (now, m, brake); dt = min(now-t0, .1); step = (m-m0) % L
        if step > 60: s.z = s.msg = s.g = None; return
        cross = lambda q: step > 0 and (q-m0) % L < step
        at = lambda q: t0+(now-t0)*((q-m0) % L)/step
        for p in pts:
            if cross((p-50) % L) and p in s.ref:
                s.z = dict(p=p, t=[at((p-50) % L)], d=None, peak=0, hi=now, on=None, slow=0, rel=None, vmin=999, push=0, pm=[0, 0, 0], cs=[0, 0, 0], full=None, vin=kmh, coast=0, gmax=0, lift=False, turnin=None, line={}, near=0, gear=0)
        q = s.g
        if q:                          # straight: track throttle and speed up to the measuring point
            if near: q['near'] += dt
            if (m-q['p']) % L < q['r']['pos']-q['p']-20:
                q['gmax'] = max(q['gmax'], gas); q['lift'] |= brake < .03 and q['gmax'] > .7 and gas < q['gmax']-.4
            if gas > .95 and not q['full']: q['full'] = m
            if cross(q['r']['pos']): s.g = None; s.msg = (s.throttle(q, kmh), now+3)
        z = s.z
        if z:
            p = z['p']; off = (m-p+L/2) % L - L/2; r = s.ref[p]; ph = len(z['t'])-1
            for name, (pos, lx, lz, N) in r['line'].items():
                if cross(pos): z['line'][name] = (x-lx)*N[0]+(zz-lz)*N[1]      # + = further inside than usual
            if near: z['near'] += dt
            if ph < 2 and gear > 0: z['gear'] = gear
            if z['d'] is None and brake > .05: z['d'] = off - s.dyn.shift(p, kmh/3.6) + (s.earlier(p, off, x, zz) if s.earlier else 0); z['on'] = now   # measured against the speed-dependent point
            if z['rel'] is None and z['d'] is not None:
                z['peak'] = max(z['peak'], brake)
                if off < r['b1']-p-10 and brake < .8: z['slow'] += dt
                if brake > .9*z['peak']: z['hi'] = now
                if brake < .05 and z['peak'] > .6:
                    z['rel'] = now-z['hi']
                    if p in SHORT: s.msg = (s.short(z), now+3)
            if z['turnin'] is None and off > 0 and -steer*r['turn'] > .1: z['turnin'] = m
            v = kmh/3.6; g = abs(glat)*9.81
            if v > 8 and g > 5:
                kc, kg = s.steering or (9e9, 0)      # unknown car: no verdict on the front tyres
                real = -steer if glat > 0 else steer
                z['push'] = z['push']+dt if real-(kc*g/v**2+kg*g) > s.PUSH*kc else 0; z['pm'][ph] = max(z['pm'][ph], z['push'])
                if real < -.05: z['cs'][ph] += dt
            if ph and off < r['exit']-p: z['vmin'] = min(z['vmin'], kmh)
            if gas < .1 and brake < .03: z['coast'] += dt
            if ph == 2 and brake < .03: z['gmax'] = max(z['gmax'], gas); z['lift'] |= z['gmax'] > .7 and gas < z['gmax']-.4
            if gas > .95 and off > r['b2']-p-10: z['full'] = z['full'] or m
            if ph < 2 and cross(r[('b1', 'b2')[ph]]):
                z['t'].append(at(r[('b1', 'b2')[ph]]))
            elif cross(r['exit']):
                if p not in SHORT and z['d'] is not None and ph == 2:
                    z['t'].append(at(r['exit'])); t = s.review(z)
                    if t: s.msg = (t, now+3)
                    if s.log: print('   Corner', p, 'loss braking/mid/exit', s.info[0], 'seconds in traffic', s.info[1], '' if t else '-> silent', flush=True)
                    if r['gas']: s.g = dict(p=p, r=r['gas'], full=z['full'], lift=z['lift'], gmax=z['gmax'], cs=z['cs'][2], near=z['near'], vmin=z['vmin']-r['vmin'])
                s.z = None
        if s.msg and now > s.msg[1]: s.msg = None
        if s.msg and brake < .05 and now > s.busy and kmh > 40:
            free = min(((p-m) % L for p in pts), default=9e9)/(kmh/3.6) - 1.55
            for t in s.msg[0]:
                if dur(t) < free*.7: s.busy = now+dur(t); s.msg = None; s.say(t); break
        if s.note and not s.msg and not s.z and brake < .05 and now > s.busy and kmh > 40:      # news that can wait for a quiet moment
            free = min([(p-m) % L for p in pts]+([(s.g['r']['pos']-m) % L] if s.g else []), default=9e9)/(kmh/3.6) - 1.55
            for t in s.note:
                if dur(t) < free*.7: s.busy = now+dur(t); s.note = None; s.say(t); break
    def throttle(s, q, kmh):
        """Judges by the speed on the straight. Long TC interventions do not count as mistakes: in the recorded data such exits are not slower."""
        dv = kmh-q['r']['v']; full = (q['full'] or q['r']['pos'])-q['r']['full']
        if q['lift']: t = 'Too much throttle, you lifted'
        elif q['cs'] >= .2: t = 'Too much throttle, rear slid'
        elif dv > -1.5: t = 'Great acceleration'
        elif full > 10: t = 'Full throttle earlier'
        elif dv > -3: t = 'Good acceleration'
        elif q['vmin'] < -4: t = 'Slow exit, more apex speed'
        else: t = 'Slow exit'
        if s.log: print(f"   Straight after {q['p']}: {dv:+.1f} km/h, full throttle {full:+.0f} m, lifted {q['lift']}", flush=True)
        return [t+'.', t.split(',')[0]+'.']
    def where(s, z):
        d = round(z['d']); return 'Good braking' if abs(d) <= 3 else f'Braked {d} late' if d > 0 else f'Braked {-d} early'
    def short(s, z):
        w = s.where(z); tag = 'release brake slower' if z['rel'] < s.FAST and z['p'] != 137 else None
        return [f'{w}, {tag}', w] if tag else [w]
    def review(s, z):
        """Largest time loss: first the phase, then its strongest cause."""
        r = s.ref[z['p']]; d = z['d']; w = s.where(z); T = np.diff(z['t'])-np.diff(r['t']); loss = float(T.sum()); ph = int(np.argmax(T)); s.info = (T.round(2).tolist(), round(z['near'], 1))
        if z['near'] >= .5: return [f'{w}, great corner.', w] if loss < .05 else [w] if abs(d) > s.POINT else [f'{w}', w]   # in traffic, only judge the braking
        sliding = 'Front sliding, turn in softer' if max(z['pm']) >= .25 else 'Rear sliding' if sum(z['cs']) >= .2 else None
        if loss < .05: return [f'{w}, good corner. {sliding}.', f'{w}. {sliding}.', w] if sliding else ([f'{w}, great corner, clean line.'] if z['line'] and max(map(abs, z['line'].values())) < 1 else [])+[f'{w}, great corner.', w]   # top rating only with clean steering
        slow = min((r['vmin']-z['vmin'])/5, .99); ti = z['turnin']-r['turnin'] if z['turnin'] and r['turnin'] else 0; full = (z['full'] or r['exit'])-r['full']
        dg = z['gear']-r['gear'] if r['gear'] and z['gear'] else 0; n = abs(round(d)); li = z['line']; l_in, l_mid, l_out = li.get('entry', 0), li.get('mid', 0), li.get('exit', 0); wide = min(-l_mid/1.5, 2); late = (d/7, f'Braked {n} late'); apex = [(slow, 'More apex speed'), (wide, 'Closer to apex')]
        entry = [(min(l_in/1.5, 2), 'Turn in from wider'), (min(-l_in/2, 2), 'Entry too wide')]; out = [(min(-l_out/2.5, 1.5), 'Ran wide on exit'), (min(l_out/2.5, 1.5), 'Use more track on exit')]
        C = [[(-d/6, f'Braked {n} early'), (z['slow']/.35, 'Brake harder'), (min((r['vin']-z['vin'])/5, 1.5), 'Slow entry')],
             [(max(z['pm'][:2])/.25, 'Front sliding, slower entry' if d > s.POINT or z['vin'] > r['vin']+2 else 'Front sliding, turn in softer'), (sum(z['cs'][:2])/.2, 'Rear sliding, release softer'), late, (-ti/8, 'Turn in later'), (ti/8, 'Turn in earlier'), (min((z['coast']-r['coast'])/.4, 1.5), 'Less coasting')]+apex+entry,
             [(z['pm'][2]/.25, 'Front sliding, softer throttle'), (z['cs'][2]/.2, 'Rear sliding, softer throttle'), (1.6*z['lift'], 'Throttle later'), (full/12, 'Throttle earlier'), late, (1.4*(dg != 0), f"{'One gear' if abs(dg) == 1 else 'Two gears'} {'lower' if dg > 0 else 'higher'}")]+apex+out]
        if r['gas']: C[2] = [c for c in C[2] if 'hrottle' not in c[1] or 'sliding' in c[1]]    # there the throttle is judged on the straight
        top = lambda q, exclude='': max([c for c in C[q] if c[1] != exclude])
        sc, tip = top(ph); second = []
        if sc < .6: tip = ('Lost under braking', 'Lost mid corner', 'Lost on exit')[ph]
        else:                          # a second point only if it was clear and the corner cost noticeable time
            second = [(top(q, tip)[0]*float(T[q]), top(q, tip)) for q in range(3) if T[q] > .1 and loss >= .15 and top(q, tip)[0] >= 1]
        t2 = max(second)[1][1] if second else None
        if not t2 and loss >= .1:      # otherwise a clear line deviation as the second point
            l = max(e for e in [apex[1]]+entry+out if e[1] != tip); t2 = l[1] if l[0] >= 1 else None
        if t2 and t2.startswith('Braked') and not tip.startswith('Braked'): tip, t2 = t2, tip      # mention the brake point first
        head = '' if tip.startswith('Braked') else f'{w}. '
        return ([f'{head}{tip}. {t2}.'] if t2 else [])+[f'{head}{tip}.', f'{tip}.', w]

def learn_steering(c, car):
    """Runs in the background: learns the steering of cars without a known model, from 3 valid laps on any track."""
    seen = q = None
    while True:
        k = car()
        if k and k not in BT.STEERING:
            try:
                F = BT.car_laps(k)
                if len(F) >= 3:
                    if (k, F) != seen: seen = k, F; q = BT.steering(F)
                    if q and c.steering != q and k == car(): print(f'Steering learned for {k} from {len(F)} laps', flush=True); c.steering = q
            except (OSError, ValueError) as e: print('Steering not learned:', e, flush=True)
        time.sleep(10)

def main():
    import accshm as A
    v = subprocess.Popen(['powershell', '-NoProfile', '-Command', PS], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    print(v.stdout.readline().strip(), flush=True)
    def say(t): print(time.strftime('%H:%M:%S'), t, flush=True); v.stdin.write(t+'\n'); v.stdin.flush()
    import model; M = None; mz = 0; key = None; announced = None; say('Coach ready'); c = Coach(say, {}, 0); tr = Traffic(); c.log = True; c.earlier = lambda p, off, x, z: model.earlier(M, p, model.inside(M, p, off, x, z)); pg = None; last = 0; pts = []; known = False; best = {}
    threading.Thread(target=learn_steering, args=(c, lambda: key and key[1]), daemon=True).start()
    while True:
        try:
            if pg is None or time.time()-last > 5:
                last = time.time(); old, pg = pg, None
                for q in old or (): q.close()
                pg = A.open_all(); st = A.static(pg[2].read())
                k = (st['track'], st['car'])
                if all(k) and (k != key or not known): known = BT.select(*k)
                if all(k) and k != key: key = k; M = None; mz = 0; pts = []; c.clear(); c.note = None; c.steering = BT.STEERING.get(k[1]); print('Track:', *k, flush=True)
                if key and known and model.built_at() != mz and not (c.z or c.g):
                    mz = model.built_at(); M = model.load(); c.ref = M['refs']; c.dyn = M['dyn']; pts = M['pts']; print('New reference loaded, source:', 'AI laps' if M['source'] == 'ai' else 'own laps', flush=True)
                    if (key, M['source']) != announced and not (announced is None and M['source'] == 'own'): say('Learning from the AI' if M['source'] == 'ai' else 'Now using your own laps')
                    elif M['source'] == 'own' and key in best and BT.best_lap() < best[key]: c.note = ['New best lap, reference updated.', 'New best lap.']
                    announced = (key, M['source']); b = BT.best_lap()
                    if b: best[key] = min(b, best.get(key, b))
            b = pg[1].read(); g = A.graphics(b)
            if pts and g['status'] == 2 and not g['inpit'] and not g['pitlane']:
                p = A.physics(pg[0].read()); c.feed(time.time(), g['pos']*L, p['speed'], p['gas'], p['brake'], pts, p['steer'], p['glat'], g['x'], g['z'], tr.near(g['x'], g['z'], cars(b, g['x'], g['z'])), p['gear'])
            else: c.clear()
            time.sleep(.01)
        except OSError: pg = None; time.sleep(3)
