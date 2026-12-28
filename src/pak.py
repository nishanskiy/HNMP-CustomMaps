"""Minimal UE4 pak (v3-v7) reader. usage: pak.py list <pak> | extract <pak> <outdir> [substr]"""
import sys, struct, zlib, os

class Pak:
    def __init__(s, path):
        s.f = open(path, 'rb'); s.f.seek(0, 2); size = s.f.tell()
        tail = min(size, 400); s.f.seek(size - tail); b = s.f.read()
        i = b.rfind(struct.pack('<I', 0x5A6F12E1))
        if i < 0: raise SystemExit('no pak magic: ' + path)
        s.ver, off, isz = struct.unpack('<IQQ', b[i+4:i+24])
        s.enc = b[i-1]
        s.f.seek(off); s.d = s.f.read(isz); s.p = 0
        s.mount = s.str(); n = s.u('<I'); s.files = {}
        for _ in range(n):
            name = s.str(); s.files[name] = s.entry()
    def u(s, fmt):
        v = struct.unpack_from(fmt, s.d, s.p); s.p += struct.calcsize(fmt); return v[0]
    def str(s):
        n = s.u('<i')
        if n < 0:
            r = s.d[s.p:s.p-2*n-2].decode('utf-16le'); s.p -= 2*n
        else:
            r = s.d[s.p:s.p+n-1].decode('latin1'); s.p += n
        return r
    def entry(s):
        off = s.u('<Q'); csz = s.u('<Q'); usz = s.u('<Q'); m = s.u('<I'); s.p += 20
        bl = []
        if m:
            for _ in range(s.u('<I')): bl.append((s.u('<Q'), s.u('<Q')))
        enc = s.u('<B'); s.u('<I')
        return off, csz, usz, m, bl, enc
    def read(s, name):
        off, csz, usz, m, bl, enc = s.files[name]
        if not m:
            s.f.seek(off + 8*3 + 4 + 20 + 1 + 4); return s.f.read(usz)
        out = b''
        for a, b in bl:
            if s.ver >= 5: a += off; b += off
            s.f.seek(a); out += zlib.decompress(s.f.read(b - a))
        return out

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    p = Pak(sys.argv[2])
    print(f'ver={p.ver} enc={p.enc} mount={p.mount} files={len(p.files)}')
    if sys.argv[1] == 'list':
        for n, e in p.files.items(): print(f'{e[2]:>12} {n}')
    else:
        root = os.path.abspath(sys.argv[3]); sub = sys.argv[4] if len(sys.argv) > 4 else ''
        for n in p.files:
            if sub in n:
                t = os.path.abspath(os.path.join(root, n))
                if not t.startswith(root + os.sep): print('SKIP unsafe', n); continue
                os.makedirs(os.path.dirname(t), exist_ok=True); open(t, 'wb').write(p.read(n))
