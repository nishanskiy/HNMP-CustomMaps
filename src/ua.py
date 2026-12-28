"""Dump names/imports/exports of a cooked UE4 .uasset (uexp merged or separate). usage: ua.py <file> [names|full]"""
import sys, struct, os

class UA:
    def __init__(s, path):
        s.b = open(path, 'rb').read(); s.p = 0
        r = s.i
        assert r('<I') == 0x9E2A83C1
        s.legacy = r('<i')
        if s.legacy != -4: r('<i')
        s.fv = r('<i'); s.flv = r('<i')
        for _ in range(r('<i')): s.p += 20
        s.hdr = r('<i'); s.folder = s.s(); s.flags = r('<I')
        nc, no = r('<i'), r('<i')
        r('<i'); r('<i')                     # gatherable text
        ec, eo, ic, io = r('<i'), r('<i'), r('<i'), r('<i')
        s.names = []; s.p = no
        for _ in range(nc): s.names.append(s.s()); s.p += 4
        s.imports = []; s.p = io
        for _ in range(ic):
            a = s.n(); c = s.n(); o = r('<i'); n = s.n(); s.imports.append((c, o, n))
        s.exports = []; s.p = eo
        s.esz = None
        for _ in range(ec):
            cl, su, te, ou = r('<i'), r('<i'), r('<i'), r('<i'); n = s.n(); fl = r('<I'); sz = r('<q'); of = r('<q')
            s.p += 4*3 + 16 + 4 + 4*2 + 4*5
            s.exports.append((cl, su, ou, n, sz, of))
    def i(s, f):
        v = struct.unpack_from(f, s.b, s.p)[0]; s.p += struct.calcsize(f); return v
    def s(s):
        n = s.i('<i')
        if n < 0: r = s.b[s.p:s.p-2*n-2].decode('utf-16le'); s.p -= 2*n
        else: r = s.b[s.p:s.p+n-1].decode('latin1'); s.p += n
        return r
    def n(s):
        a, b = s.i('<i'), s.i('<i'); return s.names[a] + (f'_{b-1}' if b else '')
    def ref(s, i):
        if i == 0: return 'None'
        return s.imports[-i-1][2] if i < 0 else s.exports[i-1][3]

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    u = UA(sys.argv[1]); mode = sys.argv[2] if len(sys.argv) > 2 else 'names'
    print('##', os.path.basename(sys.argv[1]), len(u.names), 'names')
    if mode == 'names': print(' | '.join(u.names))
    else:
        for c, o, n in u.imports: print('IMP', c, n, '<', u.ref(o))
        for cl, su, ou, n, sz, of in u.exports: print('EXP', u.ref(cl), n, 'super', u.ref(su), 'in', u.ref(ou), sz, of)
