"""UE4.20 kismet disassembler. usage: kis.py <uasset> [funcname-substr]"""
import sys, struct
from ua import UA

class K:
    def __init__(s, u): s.u = u
    def rd(s, f):
        v = struct.unpack_from('<' + f, s.d, s.p); n = struct.calcsize('<' + f); s.p += n; s.m += n
        return v[0] if len(v) == 1 else v
    def obj(s):
        i = struct.unpack_from('<i', s.d, s.p)[0]; s.p += 4; s.m += 8; return s.u.ref(i)
    def name(s):
        a, b = struct.unpack_from('<ii', s.d, s.p); s.p += 8; s.m += 12
        return s.u.names[a] + (f'_{b-1}' if b else '')
    def many(s, end):
        r = []
        while True:
            if s.d[s.p] == end: s.p += 1; s.m += 1; return r
            r.append(s.e())
    def cstr(s):
        q = s.d.index(0, s.p); r = s.d[s.p:q].decode('latin1'); s.m += q + 1 - s.p; s.p = q + 1; return repr(r)
    def e(s):
        o = s.rd('B')
        if o in (0, 1, 2, 0x48): return s.obj()
        if o == 4: return 'return ' + s.e()
        if o == 6: return f'goto {s.rd("I")}'
        if o == 7: t = s.rd('I'); return f'if !({s.e()}) goto {t}'
        if o == 9: s.rd('H'); s.rd('B'); return f'assert {s.e()}'
        if o == 0x0B: return 'nop'
        if o == 0x0F: s.obj(); a = s.e(); return f'{a} = {s.e()}'
        if o in (0x14, 0x43, 0x44, 0x5F, 0x60): a = s.e(); return f'{a} = {s.e()}'
        if o in (0x13, 0x2E, 0x52, 0x54, 0x55): c = s.obj(); return f'cast<{c}>({s.e()})'
        if o == 0x17: return 'self'
        if o == 0x18: s.rd('I'); return s.e()
        if o in (0x19, 0x1A, 0x12): a = s.e(); s.rd('I'); s.obj(); return f'{a}.{s.e()}'
        if o in (0x1B, 0x45): n = s.name(); return f'{n}({", ".join(s.many(0x16))})'
        if o in (0x1C, 0x46, 0x68, 0x63): n = s.obj(); return f'{n}({", ".join(s.many(0x16))})'
        if o == 0x1D: return str(s.rd('i'))
        if o == 0x1E: return f'{s.rd("f"):g}f'
        if o == 0x1F: return s.cstr()
        if o == 0x20: return '@' + s.obj()
        if o == 0x21: return f"'{s.name()}'"
        if o in (0x22, 0x23): return str(s.rd('3f'))
        if o in (0x24, 0x2C): return str(s.rd('B'))
        if o == 0x25: return '0'
        if o == 0x26: return '1'
        if o == 0x27: return 'true'
        if o == 0x28: return 'false'
        if o == 0x29:
            t = s.rd('B')
            if t == 0: return 'T""'
            if t == 1: return 'T' + '|'.join(s.e() for _ in range(3))
            if t in (2, 3): return 'T' + s.e()
            if t == 4: s.obj(); return 'T' + '|'.join(s.e() for _ in range(2))
            raise ValueError(f'text {t}')
        if o in (0x2A, 0x2D): return 'null'
        if o == 0x2B: return 'Transform' + str(s.rd('10f'))
        if o == 0x2F: n = s.obj(); s.rd('i'); return f'{n}{{{", ".join(s.many(0x30))}}}'
        if o == 0x31: a = s.e(); return f'{a} = [{", ".join(s.many(0x32))}]'
        if o == 0x34:
            q = s.p
            while s.d[q:q+2] != b'\0\0': q += 2
            r = s.d[s.p:q].decode('utf-16le'); s.m += q + 2 - s.p; s.p = q + 2; return repr(r)
        if o == 0x35: return str(s.rd('q'))
        if o == 0x36: return str(s.rd('Q'))
        if o == 0x38: t = s.rd('B'); return f'prim{t}({s.e()})'
        if o == 0x39: a = s.e(); s.rd('i'); return f'{a} = set[{", ".join(s.many(0x3A))}]'
        if o == 0x3B: a = s.e(); s.rd('i'); return f'{a} = map[{", ".join(s.many(0x3C))}]'
        if o == 0x3D: s.obj(); s.rd('i'); return f'set[{", ".join(s.many(0x3E))}]'
        if o == 0x3F: s.obj(); s.obj(); s.rd('i'); return f'map[{", ".join(s.many(0x40))}]'
        if o == 0x42: p = s.obj(); return f'{s.e()}.{p}'
        if o == 0x4B: return f'delegate({s.name()})'
        if o == 0x4C: return f'push {s.rd("I")}'
        if o == 0x4D: return 'pop'
        if o == 0x4E: return f'goto *{s.e()}'
        if o == 0x4F: return f'pop if !({s.e()})'
        if o in (0x50, 0x5A, 0x5E): return 'trace'
        if o == 0x51: return s.e()
        if o == 0x53: return 'END'
        if o == 0x5B: return f'#{s.rd("I")}'
        if o == 0x5C: a = s.e(); return f'{a} += {s.e()}'
        if o == 0x5D: return f'clear {s.e()}'
        if o == 0x61: n = s.name(); a = s.e(); return f'bind {a} = {s.e()}.{n}'
        if o == 0x62: a = s.e(); return f'{a} -= {s.e()}'
        if o == 0x64: s.p += 0; p = s.obj(); return f'frame.{p} = {s.e()}'
        if o == 0x65: s.obj(); s.rd('i'); return f'[{", ".join(s.many(0x66))}]'
        if o == 0x67: return f'soft({s.e()})'
        if o == 0x69:
            n = s.rd('H'); s.rd('I'); x = s.e(); r = []
            for _ in range(n): c = s.e(); s.rd('I'); r.append(f'{c}: {s.e()}')
            return f'switch({x}){{{", ".join(r)}, default: {s.e()}}}'
        if o == 0x6B: a = s.e(); return f'{a}[{s.e()}]'
        raise ValueError(f'op {o:#x} at {s.p-1}')
    def func(s, ex):
        d = s.u.b[ex[5]:ex[5] + ex[4]]
        for p in range(0, len(d) - 8):
            ms, z = struct.unpack_from('<ii', d, p)
            if z > 0 and ms >= z and p + 8 + z <= len(d) and d[p + 7 + z] == 0x53:
                s.d = d[p+8:p+8+z]; s.p = s.m = 0; out = []
                try:
                    while s.p < z: at = s.m; out.append((at, s.e()))
                except Exception as x:
                    if len(out) < 2: continue
                    out.append((s.m, f'!! {x}'))
                if s.m == ms or len(out) > 2: return out
        return []

def funcs(path):
    u = UA(path); k = K(u)
    for ex in u.exports:
        if u.ref(ex[0]) == 'Function': yield u, ex[3], k.func(ex)

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for _, n, code in funcs(sys.argv[1]):
        if len(sys.argv) > 2 and sys.argv[2] not in n: continue
        print(f'\n--- {n}')
        for a, t in code: print(f'{a:6} {t}')
