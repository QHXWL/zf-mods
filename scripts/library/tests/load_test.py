"""Time and memory of the heavy part of merge.py with random data of the real size. Needs no Nikon file and no key."""
import ctypes
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import package


def peak_mb():
    if sys.platform != 'win32':
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024) / 1e6

    class Counters(ctypes.Structure):
        _fields_ = [('cb', ctypes.c_uint32), ('faults', ctypes.c_uint32)] + [(n, ctypes.c_size_t) for n in (
            'peak', 'now', 'pp', 'p', 'pnp', 'np', 'page', 'peak_page')]
    c = Counters(cb=ctypes.sizeof(Counters))
    kernel = ctypes.WinDLL('kernel32')
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.K32GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32]
    if not kernel.K32GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(c), c.cb):
        raise OSError('no memory information')
    return c.peak / 1e6


key, iv, data = os.urandom(32), os.urandom(16), os.urandom(package.BODY_SIZE)
t = time.time()
body = package._aes256_ctr_body(data, key, iv)
print(f'{sys.version.split()[0]} {sys.platform} {8 * ctypes.sizeof(ctypes.c_void_p)} bit, {os.cpu_count()} cores,',
      f'{package._aes_route().__name__}: {time.time() - t:.1f} s')
assert package._aes256_ctr_body(body, key, iv) == data
mask = package.xor(data, body)
assert package.xor(mask, body) == data
print(f'peak memory {peak_mb():.0f} MB')
t = time.time()
few = package._python_aes256_ctr(data[32:32 + (1 << 20)], key, ((int.from_bytes(iv, 'big') + 2) % (1 << 128)).to_bytes(16, 'big'))
assert few == body[32:32 + (1 << 20)]
print(f'plain Python for the whole file: about {(time.time() - t) * package.BODY_SIZE / (1 << 20):.0f} s')
