"""Ziellinie in allen Reihenfolgen: Rundenzeit, Rundenzähler und letzte Zeit springen versetzt um."""
import tempfile, os, logger
def run(dc, dl, dt):                       # Versatz in Ticks
    out = tempfile.mkdtemp(); R = logger.Recorder(out); n = 3000; now = 0
    P = dict(gas=1,brake=0,steer=0,speed=100,gear=3,rpm=1,glat=0,glon=0,tc=0,abs=0,fuel=1,core=(1,)*4,press=(1,)*4)
    for k in range(4*n):
        now += .01; ph = lambda d: max(k-d, 0)
        cur = ph(dc) % n * 10; laps = ph(dl)//n; last = 2147483647 if ph(dt) < n else 30000
        bad = (ph(dc)//n) == 1 and cur > 15000
        R.feed(P, dict(status=2,session=2,laps=laps,cur=cur,last=last,pos=(k % n)/n,x=0,z=0,valid=int(not bad),inpit=0,pitlane=0), dict(track='t',car='c'), now)
    R.feed(P, dict(status=0), dict(track='t',car='c'), now)
    return [os.path.basename(f).split('_', 2)[2][:-4] for f in R.saved]
for o in [(0,0,0),(0,5,5),(0,5,30),(5,0,0),(0,30,0),(5,0,30)]:
    r = run(*o); print(o, r); assert r == ['L01_30000_ok','L02_30000_ungueltig','L03_30000_ok'], o
print('OK')
