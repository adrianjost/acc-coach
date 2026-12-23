"""Schreibt jede ACC-Runde als CSV nach runden/<strecke>_<auto>/. Start: python logger.py  |  Ende: Strg+C"""
import csv, os, sys, time
import accshm as A
from pfade import RUN
COLS = ['t','pos','x','z','speed','gas','brake','steer','gear','rpm','glat','glon','tc','abs','fuel','valid','pit','core_f','core_r','press_f','press_r']

class Recorder:
    def __init__(s, out): s.out = out; s.reset(); s.pending = None; s.prev = None; s.saved = []
    def reset(s): s.rows = []; s.stash = None
    def feed(s, p, g, st, now):
        if g['status'] != 2:                       # Menü, Pause, Replay
            if g['status'] in (0, 1): s.flush(g, st, now, True); s.reset(); s.prev = None
            return
        s.flush(g, st, now)
        if s.prev:
            if g['laps'] == s.prev['laps'] + 1:    # Ziellinie
                if s.pending: s.flush(g, st, now, True)
                if s.stash and now - s.stash[1] < 1.5:   # Zeit sprang vor dem Rundenzähler um
                    rows, s.stash = s.stash[0], None
                    if g['cur'] < s.prev['cur'] - 1000: s.rows = []
                else: rows = s.rows; s.reset()
                s.pending = (rows, g['laps'], g['session'], now, s.prev['last'])
            elif g['laps'] != s.prev['laps'] or g['session'] != s.prev['session']:
                s.reset()                          # Neustart / Sessionwechsel
            elif g['cur'] < s.prev['cur'] - 1000:  # Ziellinie (Zähler folgt gleich) oder Neustart
                s.stash = (s.rows, now); s.rows = []
        if not s.prev or g['cur'] != s.prev['cur']:
            c, r = p['core'], p['press']
            s.rows.append([g['cur']/1000, g['pos'], g['x'], g['z'], p['speed'], p['gas'], p['brake'], p['steer'], p['gear'], p['rpm'],
                           p['glat'], p['glon'], p['tc'], p['abs'], p['fuel'], g['valid'], int(bool(g['inpit'] or g['pitlane'])),
                           (c[0]+c[1])/2, (c[2]+c[3])/2, (r[0]+r[1])/2, (r[2]+r[3])/2])
        s.prev = g
    def flush(s, g, st, now, force=False):
        if not s.pending: return
        rows, lap, sess, t0, oldlast = s.pending
        if g['last'] == oldlast and now - t0 < 1 and not force: return   # iLastTime kommt evtl. etwas später
        s.pending = None
        if len(rows) < 500: return
        ms = g['last'] if abs(g['last']/1000 - rows[-1][0]) < 1 else int(rows[-1][0]*1000)
        early = [r for r in rows if r[0] < 2]
        full = bool(early) and min(min(r[1], 1-r[1]) for r in early) < 0.03 and rows[0][0] < 2
        tag = 'unvollst' if not full else 'box' if any(r[16] for r in rows) else 'ungueltig' if any(not r[15] for r in rows if r[0] > 1) else 'ok'
        d = os.path.join(s.out, f"{st['track']}_{st['car']}"); os.makedirs(d, exist_ok=True)
        fn = os.path.join(d, f"{time.strftime('%Y%m%d-%H%M%S')}_s{sess}_L{lap:02d}_{ms}_{tag}.csv")
        with open(fn, 'w', newline='') as h:
            c = csv.writer(h); c.writerow(COLS); c.writerows([[round(v, 5) for v in r] for r in rows])
        s.saved.append(fn); print(f"Lap {lap}: {ms//60000}:{ms%60000/1000:06.3f} {tag}", flush=True)

def main():
    rec = Recorder(RUN); pages = None; last = 0
    print('Logger waiting for ACC ...', flush=True)
    while True:
        try:
            if pages is None:
                pages = A.open_all(); print('Connected.', flush=True)
            if time.time() - last > 5:             # nach ACC-Neustart neu verbinden
                last = time.time()
                for q in pages: q.close()
                pages = None; pages = A.open_all(); st = A.static(pages[2].read())
            rec.feed(A.physics(pages[0].read()), A.graphics(pages[1].read()), st, time.time())
            time.sleep(0.01)
        except OSError: pages = None; time.sleep(3)
if __name__ == '__main__':
    try: main()
    except KeyboardInterrupt: sys.exit()
