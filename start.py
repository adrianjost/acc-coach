"""ACC Coach: starts the lap logger, AI recorder, tones and coach together. Closing the window or Ctrl+C stops everything."""
import ctypes as C, os, subprocess, sys, threading, time
from ctypes import wintypes as W
from paths import DATA, VERSION, command
PARTS = 'laps', 'ai', 'tones', 'coach'
k = C.WinDLL('kernel32', use_last_error=True)
k.CreateMutexW.argtypes = [C.c_void_p, W.BOOL, W.LPCWSTR]; k.CreateMutexW.restype = W.HANDLE
k.CreateJobObjectW.argtypes = [C.c_void_p, W.LPCWSTR]; k.CreateJobObjectW.restype = W.HANDLE
k.SetInformationJobObject.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD]
k.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]; k.GetCurrentProcess.restype = W.HANDLE

class Limits(C.Structure):      # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    _fields_ = [('t1', C.c_int64), ('t2', C.c_int64), ('flags', W.DWORD), ('mn', C.c_size_t), ('mx', C.c_size_t), ('n', W.DWORD), ('aff', C.c_size_t), ('prio', W.DWORD), ('sched', W.DWORD), ('io', C.c_uint64*6), ('mem', C.c_size_t*4)]

lock = threading.Lock(); log = None
def out(name, text):
    z = f"{time.strftime('%H:%M:%S')} [{name}] {text}"
    with lock: print(z, flush=True); log.write(z+'\n'); log.flush()
def keep_running(name):
    """Keeps one part running; restarts it after a crash (the pause grows up to 30 s)."""
    pause = 2
    while True:
        t = time.time(); p = subprocess.Popen(command(name)+(['--quiet'] if pause > 2 and name == 'tones' else []), cwd=DATA, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                              text=True, encoding='utf-8', errors='replace')
        for z in p.stdout: out(name, z.rstrip())
        code = p.wait()
        if time.time()-t > 60: pause = 2
        out(name, f'stopped (code {code}), restarting in {pause} s'); time.sleep(pause); pause = min(pause*2, 30)

def main():
    global log
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    m = k.CreateMutexW(None, False, 'Local\\ACC_Coach_'+os.environ.get('ACC_COACH_ID', '1'))
    if C.get_last_error() == 183: print('ACC Coach is already running.'); time.sleep(3); return
    job = k.CreateJobObjectW(None, None); l = Limits(); l.flags = 0x2000      # all parts end together with this program
    if not (k.SetInformationJobObject(job, 9, C.byref(l), C.sizeof(l)) and k.AssignProcessToJobObject(job, k.GetCurrentProcess())): print('Warning: parts may keep running after closing.')
    log = open(os.path.join(DATA, 'acc_coach.log'), 'w', encoding='utf-8')
    k.SetConsoleTitleW('ACC Coach'); out('start', f'ACC Coach {VERSION} is starting. Close this window to stop everything.')
    out('start', f'Data folder: {DATA}')
    for n in PARTS: threading.Thread(target=keep_running, args=(n,), daemon=True).start()
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt: out('start', 'Stopped.')
def run_part(name, args):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace', line_buffering=True); sys.argv = [name, *args]
    if name == 'laps': import logger as m
    elif name == 'ai': import ai as m
    elif name == 'tones': import tones as m
    elif name == 'coach': import coach as m
    elif name == 'model': import model as m
    else: sys.exit(f'Unknown part: {name}')
    m.main()
if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == '--part': run_part(sys.argv[2], sys.argv[3:])
    else: main()
