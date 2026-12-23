"""Liest ACCs Shared Memory (nur lesend, legt nichts an)."""
import ctypes as C, struct
from ctypes import wintypes as W
k = C.WinDLL('kernel32', use_last_error=True)
k.OpenFileMappingW.argtypes = [W.DWORD, W.BOOL, W.LPCWSTR]; k.OpenFileMappingW.restype = W.HANDLE
k.MapViewOfFile.argtypes = [W.HANDLE, W.DWORD, W.DWORD, W.DWORD, C.c_size_t]; k.MapViewOfFile.restype = C.c_void_p
k.UnmapViewOfFile.argtypes = [C.c_void_p]; k.CloseHandle.argtypes = [W.HANDLE]

class Page:
    def __init__(s, name, size):
        s.size = size
        s.h = k.OpenFileMappingW(4, False, 'Local\\' + name)
        if not s.h: raise OSError(name + ' nicht vorhanden (ACC läuft nicht?)')
        s.p = k.MapViewOfFile(s.h, 4, 0, 0, 0)
        if not s.p: k.CloseHandle(s.h); raise OSError('MapViewOfFile ' + name)
    def read(s): return C.string_at(s.p, s.size)
    def close(s): k.UnmapViewOfFile(s.p); k.CloseHandle(s.h)

def i(b, o): return struct.unpack_from('<i', b, o)[0]
def f(b, o): return struct.unpack_from('<f', b, o)[0]
def w(b, o, n): return b[o:o+2*n].decode('utf-16-le', 'ignore').split('\0')[0]

def static(b): return dict(version=w(b, 30, 15), car=w(b, 68, 33), track=w(b, 134, 33))
def physics(b):
    return dict(pid=i(b,0), gas=f(b,4), brake=f(b,8), fuel=f(b,12), gear=i(b,16)-1, rpm=i(b,20), steer=f(b,24),
                speed=f(b,28), glat=f(b,44), glon=f(b,52), tc=f(b,204), heading=f(b,208), abs=f(b,252),
                press=struct.unpack_from('<4f',b,88), core=struct.unpack_from('<4f',b,152))
def graphics(b):
    pid = i(b,1216); ids = struct.unpack_from('<60i', b, 976)
    n = ids.index(pid) if pid in ids else 0
    x, _, z = struct.unpack_from('<3f', b, 256+12*n)
    return dict(status=i(b,4), session=i(b,8), laps=i(b,132), cur=i(b,140), last=i(b,144), best=i(b,148),
                inpit=i(b,160), sector=i(b,164), pos=f(b,248), x=x, z=z, pitlane=i(b,1236), grip=f(b,1240),
                tcl=i(b,1268), absl=i(b,1280), rain=i(b,1316), valid=i(b,1408))
def open_all(): return Page('acpmf_physics',800), Page('acpmf_graphics',1580), Page('acpmf_static',800)
