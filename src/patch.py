"""Patch the HN multiplayer blueprints: host mod maps + swap placed neighbor. usage: patch.py <srcdir> <dstdir>"""
import sys, struct, os, re
from ua import UA
import kis
sys.stdout.reconfigure(encoding='utf-8')

# --- FName hashes stored next to every name (UE 4.20) ---
def table(msb):
    t = []
    for i in range(256):
        c = i << 24 if msb else i
        for _ in range(8):
            if msb: c = ((c << 1) ^ 0x04C11DB7 if c & 0x80000000 else c << 1) & 0xFFFFFFFF
            else: c = (c >> 1) ^ 0xEDB88320 if c & 1 else c >> 1
        t.append(c)
    return t
MSB, LSB = table(True), table(False)
def name_entry(s):
    h, c = 0, 0xFFFFFFFF
    for ch in s:
        h = (h >> 8) ^ MSB[(h ^ ord(ch.upper())) & 0xFF]; k = ord(ch)
        for _ in range(4): c = (c >> 8) ^ LSB[(c ^ k) & 0xFF]; k >>= 8
    return struct.pack('<i', len(s) + 1) + s.encode('latin1') + b'\0' + struct.pack('<HH', h & 0xFFFF, ~c & 0xFFFF)

class Pkg(UA):
    def __init__(s, path):
        super().__init__(path); b = s.b; I = lambda o: struct.unpack_from('<i', b, o)[0]
        s.o_flags = 32 + I(28); q = s.o_flags + 4
        s.sum = {k: q + 4*i for i, k in enumerate('nameC nameO gathC gathO expC expO impC impO depO softC softO searchO thumbO'.split())}
        q += 52 + 16; g = I(q); s.o_gen = q + 4; q = s.o_gen + 8*g
        for _ in range(2): q += 14 + I(q + 10)
        s.o_ar, s.o_bulk, s.o_world, s.o_preC, s.o_preO = q + 16, q + 20, q + 28, q + 36, q + 40
        s.I = I; assert I(s.o_preC) == -1 and I(s.o_world) == 0, 'unexpected package layout'
        # self-check: our hashing must reproduce every existing name entry
        p = I(s.sum['nameO'])
        for n in s.names:
            if I(p) < 0: p += 4 - 2*I(p) + 4; continue   # wide names: only stepped over, we never add any
            e = name_entry(n); assert b[p:p+len(e)] == e, f'hash mismatch {n}'; p += len(e)
        s.names_end = p; s.new_names = []; s.new_imps = []; s.edits = {}
    def nm(s, n):
        m = re.fullmatch(r'(.*[^_].*)_(0|[1-9]\d*)', n); num = int(m[2]) + 1 if m else 0   # an FName keeps a trailing _N as a number, N + 1
        if m: n = m[1]
        if n not in s.names: s.names.append(n); s.new_names.append(n)
        return struct.pack('<ii', s.names.index(n), num)
    def imp(s, cls, name, outer, pkg='/Script/CoreUObject'):
        """index of import `name` (class cls) inside import index `outer`, added when missing"""
        for i, (c, o, n) in enumerate(s.imports):
            if (c, o, n) == (cls, outer, name): return -i - 1
        s.imports.append((cls, outer, name)); s.new_imps.append(s.nm(pkg) + s.nm(cls) + struct.pack('<i', outer) + s.nm(name))
        return -len(s.imports)
    def pkg(s, path): return s.imp('Package', path, 0)
    def cls(s, module, name): return s.imp('Class', name, s.pkg(module))
    def fn(s, module, cls, name): return s.imp('Function', name, s.cls(module, cls))
    def ex(s, name, outer=None):
        r = [i for i, e in enumerate(s.exports) if e[3] == name and (outer is None or s.ref(e[2]) == outer)]
        assert len(r) == 1, (name, outer, r); return r[0]
    def script(s, func):
        """(prefix, script, suffix, memsize) of a function export"""
        e = s.exports[s.ex(func)]; d = s.b[e[5]:e[5]+e[4]]; k = kis.K(s)
        for p in range(len(d) - 8):
            ms, z = struct.unpack_from('<ii', d, p)
            if z > 0 and ms >= z and p + 8 + z <= len(d) and d[p+7+z] == 0x53:
                k.d = d[p+8:p+8+z]; k.p = k.m = 0
                try:
                    while k.p < z: k.e()
                except Exception: continue
                if k.m == ms: return d[:p], d[p+8:p+8+z], d[p+8+z:], ms
        raise SystemExit('script not found: ' + func)
    def set_script(s, func, code, mem):
        pre, _, suf, _ = s.script(func); s.edits[s.ex(func)] = pre + struct.pack('<ii', mem, len(code)) + code + suf
    def save(s, path):
        b, I = s.b, s.I; add_n = b''.join(name_entry(n) for n in s.new_names); add_i = b''.join(s.new_imps)
        io, eo = I(s.sum['impO']), I(s.sum['expO']); ie = io + 28 * I(s.sum['impC']); hdr = s.hdr
        assert s.names_end <= io and ie <= eo
        dn, d = len(add_n), len(add_n) + len(add_i)
        h = bytearray(b[:s.names_end] + add_n + b[s.names_end:ie] + add_i + b[ie:hdr])
        # export data, rebuilt in file order (sizes of edited functions change)
        body, off = bytearray(), {}; pos = hdr
        for i in sorted(range(len(s.exports)), key=lambda i: s.exports[i][5]):
            e = s.exports[i]; body += b[pos:e[5]]; data = s.edits.get(i, b[e[5]:e[5]+e[4]])
            off[i] = (hdr + d + len(body), len(data)); body += data; pos = e[5] + e[4]
        body += b[pos:]; P = lambda o, v, f='<i': struct.pack_into(f, h, o, v)
        for i, (o, z) in off.items(): P(eo + d + 104*i + 28, z, '<q'); P(eo + d + 104*i + 36, o, '<q')
        P(24, hdr + d); P(s.sum['nameC'], len(s.names)); P(s.sum['impC'], len(s.imports)); P(s.o_gen + 4, len(s.names))
        P(s.sum['impO'], io + dn); P(s.sum['expO'], eo + d); P(s.sum['depO'], I(s.sum['depO']) + d)
        P(s.o_ar, I(s.o_ar) + d); P(s.o_preO, I(s.o_preO) + d)
        P(s.o_bulk, hdr + d + len(body) - 4, '<q')
        os.makedirs(os.path.dirname(path), exist_ok=True); open(path, 'wb').write(h + body)

# --- bytecode assembler: every term is (disk bytes, in-memory size) ---
raw = lambda *b: (bytes(b), len(b))
def cat(*t): return b''.join(x[0] for x in t), sum(x[1] for x in t)
def obj(i): return struct.pack('<i', i), 8
def u32(v): return struct.pack('<I', v), 4
def const(i): return cat(raw(0x20), obj(i))
def call(i, *a): return cat(raw(0x1C), obj(i), *a, raw(0x16))        # FinalFunction
def math(i, *a): return cat(raw(0x68), obj(i), *a, raw(0x16))        # CallMath
def ctx(o, e): return cat(raw(0x19), o, u32(e[1]), obj(0), e)
def let(prop, v, e): return cat(raw(0x0F), obj(prop), v, e)
SELF, TRUE, ZERO, ONE, NULL, POP, END = raw(0x17), raw(0x27), raw(0x25), raw(0x26), raw(0x2A), raw(0x4D), raw(0x53)
def jump(t): return cat(raw(6), u32(t))
def ifnot(t, e): return cat(raw(7), u32(t), e)

ENG, HN = '/Script/Engine', '/Script/HelloNeighbor'

def retarget(code, old, new):
    """change the resume offset inside the single LatentActionInfo that points to `old`"""
    pat = b'\x5B' + struct.pack('<I', old); assert code.count(pat) == 1, (old, code.count(pat))
    return code.replace(pat, b'\x5B' + struct.pack('<I', new))

def walk(p, code):
    """(disk offset, memory offset, text) of every statement"""
    k = kis.K(p); k.d, k.p, k.m = code, 0, 0
    while k.p < len(code): o, m = k.p, k.m; yield o, m, k.e()

LABELS, LABEL, MAP_NAME = ('SizeBox_83', 'SizeBox_305', 'SizeBox_301', 'SizeBox_373'), 700, 590   # first column of the CREATE GAME rows (1814 wide), space for the map name
def lobby(src, dst):
    """MAP slider in the room screen: 0..10 stay vanilla, 11.. are the unique mod maps"""
    p = Pkg(src); F = 'ExecuteUbergraph_BPW_StartGame'; W = 'BPW_StartGame_C'
    prop = lambda n: p.ex(n, W) + 1
    var = lambda n: cat(raw(1), obj(prop(n)))
    loc = lambda n: (p.ex(n, F) + 1, cat(raw(0), obj(p.ex(n, F) + 1)))
    KM = lambda n, *a: math(p.fn(ENG, 'KismetMathLibrary', n), *a)
    lib = lambda c: const(p.imp(c, 'Default__' + c, p.pkg(ENG), ENG))
    stat = lambda c, n, *a: ctx(lib(c), call(p.fn(ENG, c, n), *a))
    STR = lambda n, *a: stat('KismetStringLibrary', n, *a)
    byte = lambda n: raw(0x2C, n); text = lambda t: raw(0x1F, *t.encode() + b'\0')
    idx = var('MapIndex'); is_mod = KM('Greater_IntInt', idx, byte(10)); flt = lambda e: KM('Conv_IntToFloat', e)
    struct_imp = lambda n: -next(i for i, x in enumerate(p.imports) if x[2] == n and x[0] == 'ScriptStruct') - 1
    slider = lambda n, *a: ctx(var('Slider_44'), call(p.fn('/Script/UMG', 'Slider', n), *a))
    ubergraph = lambda at: cat(raw(0x1B), (p.nm(F), 12), raw(0x1D), u32(at), raw(0x16))
    # temporaries of the original graph that are always reassigned before it uses them again
    (nmaps, maps), (nlist, lst), (ni, i) = loc('CallFunc_GetAllModMaps_ReturnValue1'), loc('K2Node_MakeArray_Array13'), loc('Temp_int_Variable2')
    (_, mod), (_, rest), (_, name) = (loc('CallFunc_Concat_StrStr_ReturnValue' + n) for n in ('', '1', '2'))
    size = lambda a: stat('KismetArrayLibrary', 'Array_Length', a)
    pick = cat(raw(0x6B), lst, KM('Subtract_IntInt', idx, byte(11))); last = KM('Add_IntInt', size(lst), byte(10))
    package = cat(raw(0x42), obj(p.imp('NameProperty', 'PackageName', struct_imp('AssetData'))),
                  raw(0x42), obj(p.imp('StructProperty', 'AssetData', struct_imp('ModMap'))), raw(0x6B), maps, i)
    def build(at):
        """lst = package paths of all mod maps; the game reports every map twice, so keep unique ones. Kept until something else reuses the variable"""
        head = lambda t: cat(ifnot(at + 5 + STR('StartsWith', cat(raw(0x6B), lst, ZERO), text('/'), raw(0x24, 1))[1] + 5, STR('StartsWith', cat(raw(0x6B), lst, ZERO), text('/'), raw(0x24, 1))), jump(t))
        init = cat(cat(raw(0x31), lst, raw(0x32)), let(ni, i, ZERO),
                   let(nmaps, maps, ctx(ctx(var('GameInstance'), call(p.fn(HN, 'HelloNeighborGameInstance', 'GetModKit'))), call(p.fn(HN, 'ModKit', 'GetAllModMaps')))))
        top = at + head(0)[1] + init[1]
        body = lambda t: cat(ifnot(t, KM('Less_IntInt', i, size(maps))), stat('KismetArrayLibrary', 'Array_AddUnique', lst, STR('Conv_NameToString', package)),
                             let(ni, i, KM('Add_IntInt', i, ONE)), jump(top))
        end = top + body(0)[1]; return cat(head(end), init, body(end))
    _, code, _, mem = p.script(F); code = retarget(code, 1814, mem); at = mem; tail = cat()
    def add(*t):
        nonlocal tail, at
        x = cat(*t); start = at; tail = cat(tail, x); at += x[1]; return start
    # 1. launch, resumes after CreateSession
    add(ifnot(1814, is_mod)); add(build(at))
    add(stat('GameplayStatics', 'OpenLevel', SELF, STR('Conv_StringToName', pick), TRUE, text('listen')), POP)
    # 2. every frame while the row is visible: the handle decides the index (dragging it with the mouse had no effect), then the caption
    caption = add(build(at)); add(let(prop('MapIndex'), idx, KM('Round', KM('Multiply_FloatFloat', slider('GetValue'), flt(last)))))
    show = cat(STR('Split', STR('RightChop', pick, ONE), text('/'), mod, rest, raw(0x24, 1), raw(0x24, 0)),
               STR('Split', pick, text('/'), rest, name, raw(0x24, 1), raw(0x24, 1)),
               ctx(var('TB_SelectModMap'), call(p.fn('/Script/UMG', 'TextBlock', 'SetText'),
                   stat('KismetTextLibrary', 'Conv_StringToText', STR('Concat_StrStr', mod, STR('Concat_StrStr', text('\n'), STR('Replace', name, STR('Concat_StrStr', mod, text('_')), text(''), raw(0x24, 1))))))))
    add(ifnot(at + 5 + is_mod[1] + show[1], is_mod), show, POP)
    # 3. arrow keys
    move = slider('SetValue', KM('Divide_FloatFloat', flt(idx), flt(last)))
    more = KM('Less_IntInt', idx, last); inc = let(prop('MapIndex'), idx, KM('Add_IntInt', idx, ONE))
    right = add(ifnot(at + 5 + more[1] + inc[1], more), inc); left = add(move, POP)
    # 4. a red badge in the top right corner of the multiplayer menu and a Steam card on its CREDITS page. That menu has no mouse cursor: Enter on CREDITS (it did nothing there) opens the profile
    UMG, SC = '/Script/UMG', '/Script/SlateCore'; cls = lambda n: p.cls(UMG, n); fld = lambda o, t, c, n: ctx(o, cat(raw(1), obj(p.imp(t, n, cls(c)))))
    ufn = lambda o, c, n, *a: ctx(o, call(p.fn(UMG, c, n), *a)); members = lambda n, t, m: p.imp(t, m, p.imp('ScriptStruct', n, p.pkg(SC)))
    (_, plate), (_, txt), (_, slot), (_, box), (_, page), (_, row), (_, pic) = (loc('CallFunc_Create_ReturnValue' + n) for n in ('15', '17', '14', '16', '13', '12', '11'))
    seto = lambda o, e: cat(raw(0x5F), o, e); new = lambda c: stat('GameplayStatics', 'SpawnObject', const(cls(c)), SELF); f32 = lambda v: cat(raw(0x1E), (struct.pack('<f', v), 4))
    margin = lambda *v: cat(raw(0x2F), obj(p.imp('ScriptStruct', 'Margin', p.pkg(SC))), u32(16), *map(f32, v), raw(0x30))
    lit = lambda t: cat(raw(0x29, 3), (b'\x34' + (t + '\0').encode('utf-16le'), 1 + 2 * (len(t) + 1)))   # literal text, unicode
    put = lambda t, a, c, n, e: cat(raw(0x0F), obj(p.imp(t, n, cls(c))), fld(a, t, c, n), e)   # a.n = e
    asset_ = lambda path, c: const(p.imp(c, path.rsplit('/', 1)[1], p.pkg(path), ENG))
    linear = lambda *c: cat(raw(0x2F), obj(p.imp('ScriptStruct', 'LinearColor', p.pkg('/Script/CoreUObject'))), u32(16), *map(f32, c), raw(0x30))
    size_ = lambda n: cat(raw(0x0F), obj(members('SlateFontInfo', 'IntProperty', 'Size')), raw(0x42), obj(members('SlateFontInfo', 'IntProperty', 'Size')), fld(txt, 'StructProperty', 'TextBlock', 'Font'), cat(raw(0x1D), u32(n)))
    v2 = lambda x, y: cat(raw(0x2F), obj(p.imp('ScriptStruct', 'Vector2D', p.pkg('/Script/CoreUObject'))), u32(8), f32(x), f32(y), raw(0x30))
    tint = lambda *c: put('StructProperty', txt, 'TextBlock', 'ColorAndOpacity', cat(raw(0x2F), obj(p.imp('ScriptStruct', 'SlateColor', p.pkg(SC))), u32(40), linear(*c), raw(0x24, 0), raw(0x30)))
    into = lambda parent, w: seto(slot, ufn(parent, 'PanelWidget', 'AddChild', w))
    below = lambda parent, w, align, *m: cat(into(parent, w), ufn(slot, 'VerticalBoxSlot', 'SetHorizontalAlignment', raw(0x24, align)), ufn(slot, 'VerticalBoxSlot', 'SetPadding', margin(*m)))
    beside = lambda parent, w, *m: cat(into(parent, w), ufn(slot, 'HorizontalBoxSlot', 'SetVerticalAlignment', raw(0x24, 2)), ufn(slot, 'HorizontalBoxSlot', 'SetPadding', margin(*m)))
    LEFT, CENTER = 1, 2; label = seto(txt, new('TextBlock'))   # a new TextBlock is white Roboto Bold
    say = lambda t: put('TextProperty', txt, 'TextBlock', 'Text', lit(t))   # English in every game language, the user's choice
    card = lambda c, m, w: cat(seto(plate, new('Border')), ufn(plate, 'Border', 'SetBrushFromTexture', asset_('/Game/UMG/Images/BackText_2', 'Texture2D')),   # the menu's slanted plate
        ufn(plate, 'Border', 'SetBrushColor', linear(*c)), ufn(plate, 'Border', 'SetPadding', margin(*m)), ufn(plate, 'PanelWidget', 'AddChild', w))
    # the badge, a pair to the mod's blue MULTIPLAYER TEAM one
    credit = add(seto(box, new('VerticalBox')), label, say('CUSTOM MAPS MOD BY'), size_(30), below(box, txt, CENTER, 0, 0, 0, 0), label, say('NISHA'), size_(64), below(box, txt, CENTER, 0, -4, 0, 0),
        card((0.49, 0.0144, 0.0116, 1), (56, 30, 56, 22), box), into(var('ScreenMultiplayer'), plate),
        ufn(slot, 'CanvasPanelSlot', 'SetAnchors', cat(raw(0x2F), obj(p.imp('ScriptStruct', 'Anchors', p.pkg('/Script/Slate'))), u32(16), v2(1, 0), v2(1, 0), raw(0x30))),
        ufn(slot, 'CanvasPanelSlot', 'SetAlignment', v2(1, 0)), ufn(slot, 'CanvasPanelSlot', 'SetAutoSize', TRUE), ufn(slot, 'CanvasPanelSlot', 'SetPosition', v2(-80, 110)))
    # the card: name and role like the other authors, on Steam's dark blue, then the key that opens the profile, drawn like in the menu's bottom bar
    child = lambda n: seto(page, ufn(page, 'PanelWidget', 'GetChildAt', byte(n))); font = put('StructProperty', txt, 'TextBlock', 'Font', fld(var('TextBlock_55'), 'StructProperty', 'TextBlock', 'Font'))
    add(seto(page, ufn(var('WidgetSwitcher_6'), 'WidgetSwitcher', 'GetWidgetAtIndex', byte(6))), child(0), child(1), child(1),   # the box with the authors
        ufn(fld(page, 'ObjectProperty', 'Widget', 'Slot'), 'OverlaySlot', 'SetPadding', margin(0, 90, 0, 90)))
    add(seto(row, new('HorizontalBox')), seto(box, new('VerticalBox')), label, font, say('nisha'), size_(60), below(box, txt, LEFT, 0, 0, 0, 0), label, font, size_(40), tint(0.133, 0.527, 0.905, 1), say('Custom maps mod author'), below(box, txt, LEFT, 0, -4, 0, 0), beside(row, box, 0, 0, 0, 0),
        seto(pic, new('Image')), ufn(pic, 'Image', 'SetBrushFromTexture', asset_('/Game/UMG/Images/Icon_Enter', 'Texture2D'), TRUE), beside(row, pic, 90, 0, 24, 0), label, font, say('OPEN STEAM'), beside(row, txt, 0, 0, 0, 0), card((0.011, 0.0212, 0.0395, 1), (80, 28, 80, 28), row), below(page, plate, CENTER, 0, 60, 0, 0))
    # 5. the map name shrinks until it fits between the slider and the end of the row
    name_ = var('TextBlock_277')
    add(seto(box, ufn(name_, 'Widget', 'GetParent')), seto(plate, new('ScaleBox')), ufn(plate, 'ScaleBox', 'SetStretchDirection', raw(0x24, 1)),
        seto(slot, ufn(plate, 'PanelWidget', 'AddChild', name_)), ufn(slot, 'ScaleBoxSlot', 'SetHorizontalAlignment', raw(0x24, 1)),
        ufn(box, 'PanelWidget', 'AddChild', plate), ufn(box, 'SizeBox', 'SetMaxDesiredWidth', f32(MAP_NAME)), POP)
    for t in ('WidgetTree', 'WidgetTree_0'):
        for n in LABELS:   # the labels are short: a narrower column moves all sliders of the page left together
            i_ = p.ex(n, t); e = p.exports[i_]; d = p.b[e[5]:e[5]+e[4]]; w = struct.pack('<f', 1100); assert d.count(w) == 1; p.edits[i_] = d.replace(w, struct.pack('<f', LABEL))
    link = add(ifnot(25201, KM('EqualEqual_IntInt', var('SelectorMenuMultiplayer'), byte(2)))); add(stat('KismetSystemLibrary', 'LaunchURL', text('https://steamcommunity.com/profiles/76561199505724020')), POP)
    old = b'\x07' + struct.pack('<I', 25201); assert code.count(old) == 1; code = code.replace(old, b'\x07' + struct.pack('<I', link))
    _, c, _, m = p.script('Construct'); o = c.index(p.nm(F) + b'\x1D') + 9; first = struct.unpack_from('<I', c, o)[0]
    start = add(cat(raw(0x4C), u32(credit)), jump(first)); add(END)   # the menu's own start code first, then the credit
    p.set_script('Construct', c[:o] + struct.pack('<I', start) + c[o+4:], m)
    p.set_script(F, code + tail[0], mem + tail[1])

    T = 'Get_TextBlock_277_Text_0'; _, code, _, mem = p.script(T); rv = p.ex('ReturnValue', T) + 1
    out = cat(raw(0x48), obj(rv)); ret = cat(raw(4), out); assert code.endswith(ret[0] + END[0])
    start = mem - ret[1] - 1; code = code[:-len(ret[0]) - 1]; run = ubergraph(caption)
    get = let(rv, out, ctx(var('TB_SelectModMap'), call(p.fn('/Script/UMG', 'TextBlock', 'GetText'))))
    tail = cat(run, ifnot(start + run[1] + 5 + is_mod[1] + get[1], is_mod), get, ret, END)
    p.set_script(T, code + tail[0], start + tail[1])

    U = 'UpdateButtonCreateGame'; _, code, _, mem = p.script(U)
    old = b'\x07' + struct.pack('<I', 1589); assert code.count(old) == 1; code = code.replace(old, b'\x07' + struct.pack('<I', mem))
    go = cat(ubergraph(right), jump(1711))
    o = next(o for o, m, t in walk(p, code) if m == 1584); assert code[o:o+5] == b'\x06' + struct.pack('<I', 1711)
    code = code[:o] + jump(mem + go[1])[0] + code[o+5:]
    tail = cat(go, ubergraph(left), jump(1711), END); p.set_script(U, code + tail[0], mem + tail[1])
    p.save(dst); return p

def gamestate(src, dst):
    """Custom neighbor on maps that have a placed neighbor instead of a NeighborStart.
    Items keep raw pointers to the neighbor from BeginPlay on, so it is replaced before that (construction script), never later."""
    p = Pkg(src); F = 'ExecuteUbergraph_BP_GameState'
    lib = lambda c, m=ENG: const(p.imp(c, 'Default__' + c, p.pkg(m), m))
    S = lambda c, n, *a: ctx(lib(c), call(p.fn(ENG, c, n), *a))
    act = lambda o, n, *a: ctx(o, call(p.fn(ENG, 'Actor', n), *a))
    v = lambda n: cat(raw(0), obj(p.ex(n, F) + 1))
    arr, old, new = v('CallFunc_GetAllActorsOfClass_OutActors2'), v('CallFunc_Array_Get_Item1'), v('CallFunc_Array_Get_Item2')
    seto = lambda o, e: cat(raw(0x5F), o, e)
    first = cat(raw(0x6B), arr, ZERO); size = S('KismetArrayLibrary', 'Array_Length', arr); Less = p.fn(ENG, 'KismetMathLibrary', 'Less_IntInt')
    every = lambda c: cat(cat(raw(0x31), arr, raw(0x32)), S('GameplayStatics', 'GetAllActorsOfClass', SELF, const(p.cls(HN, c)), arr))
    has = ctx(ctx(S('GameplayStatics', 'GetGameInstance', SELF), call(p.fn(HN, 'HelloNeighborGameInstance', 'GetModKit'))), call(p.fn(HN, 'ModKit', 'HasActiveModNeighbor')))
    server, solo = S('KismetSystemLibrary', 'IsServer', SELF), S('KismetSystemLibrary', 'IsStandalone', SELF)
    start = const(p.imp('BlueprintGeneratedClass', 'BP_NeighborStart_C', p.pkg('/Game/Sosed/BP_NeighborStart'), ENG))
    _, code, _, mem = p.script(F)
    i_, ni_ = v('Temp_int_Loop_Counter_Variable3'), p.ex('Temp_int_Loop_Counter_Variable3', F) + 1; flat = p.cls(HN, 'FlatComponent')
    def needy(c, at, out):
        """leave when an object of class c calls the neighbor in its BeginPlay (flat component in mode 6): the game does not check that there is one, and ours comes after all BeginPlays"""
        x = cat(every(c), let(ni_, i_, ZERO)); top = at + x[1]
        call6 = math(p.fn(ENG, 'KismetMathLibrary', 'EqualEqual_ByteByte'), ctx(cat(raw(0x2E), obj(flat), act(cat(raw(0x6B), arr, i_), 'GetComponentByClass', const(flat))), cat(raw(1), obj(p.imp('EnumProperty', 'Mode', flat)))), raw(0x24, 6))
        step = cat(let(ni_, i_, math(p.fn(ENG, 'KismetMathLibrary', 'Add_IntInt'), i_, ONE)), jump(top)); more = math(Less, i_, size); n = 5 + more[1] + 5 + call6[1] + 5
        return cat(x, ifnot(top + n + step[1], more), ifnot(top + n, call6), jump(out), step)
    def swap(out):   # out = offset of the final pop
        no = lambda e, at: cat(ifnot(at + 5 + e[1] + 5, e), jump(out))   # leave when e is true
        x = cat(ifnot(out, server)); x = cat(x, no(solo, mem + x[1])); x = cat(x, ifnot(out, has), every('NeighborStart'), ifnot(out, math(Less, size, ONE)))
        for c in ('Human', 'FlatActor'): x = cat(x, needy(c, mem + x[1], out))
        x = cat(x, every('Sosed')); x = cat(x, no(math(Less, size, ONE), mem + x[1]))
        # the engine refuses to spawn from a construction script: remember the place (this actor has no other use for its own) and leave a mark
        return cat(x, seto(old, first), act(SELF, 'K2_TeleportTo', act(old, 'K2_GetActorLocation'), act(old, 'K2_GetActorRotation')), seto(new, SELF),
            act(old, 'SetReplicates', raw(0x28)), act(old, 'K2_DestroyActor'))   # no network role: friends are not told to delete theirs, see hide
    same = lambda x, y: math(p.fn(ENG, 'KismetMathLibrary', 'EqualEqual_ObjectObject'), x, y)
    spawn = cat(seto(new, S('GameplayStatics', 'BeginDeferredActorSpawnFromClass', SELF, start, act(SELF, 'GetTransform'), raw(0x24, 1), SELF)),
        S('GameplayStatics', 'FinishSpawningActor', new, act(SELF, 'GetTransform')),   # not new's own: it has no root yet and reports zero
        # owned by the game state and always sent: this is how friends know that a swap took place
        act(new, 'SetReplicates', TRUE), cat(raw(0x14), ctx(new, cat(raw(1), obj(p.imp('BoolProperty', 'bAlwaysRelevant', p.cls(ENG, 'Actor'))))), TRUE), act(new, 'SetOwner', SELF))
    n = swap(0)[1]; tail = cat(swap(mem + n), POP); hide_at = mem + tail[1]
    # friends: their own copy of the placed neighbor is hidden and switched off, not deleted
    lat = -next(i for i, x in enumerate(p.imports) if x[2] == 'LatentActionInfo' and x[0] == 'ScriptStruct') - 1
    again = cat(S('KismetSystemLibrary', 'Delay', SELF, cat(raw(0x1E), (struct.pack('<f', 0.2), 4)),
        cat(raw(0x2F), obj(lat), u32(24), raw(0x5B), u32(hide_at), raw(0x1D), u32(20261224), raw(0x21), (p.nm(F), 12), SELF, raw(0x30))))
    def hide(out):
        few = math(Less, size, ONE); no = lambda at: cat(ifnot(at + 5 + few[1] + 5, few), jump(out))
        x = every('NeighborStart'); x = cat(x, no(hide_at + x[1]), ifnot(out, same(act(first, 'GetOwner'), SELF)), every('Sosed'))
        return cat(x, no(hide_at + x[1]), act(first, 'SetActorHiddenInGame', TRUE), act(first, 'SetActorEnableCollision', raw(0x28)), act(first, 'SetActorTickEnabled', raw(0x28)))
    # friends: the script of a mod neighbor (lights, HUD, ...) starts when the neighbor arrives, often before the player does; then run it once more
    flt = lambda v: cat(raw(0x1E), (struct.pack('<f', v), 4)); life = p.imp('FloatProperty', 'InitialLifeSpan', p.cls(ENG, 'Actor'))   # unused after BeginPlay
    KM = lambda n, *a: math(p.fn(ENG, 'KismetMathLibrary', n), *a); now = S('GameplayStatics', 'GetTimeSeconds', SELF)
    ready, done = cat(raw(1), obj(life)), ctx(old, cat(raw(1), obj(life)))   # when the player was first seen / neighbor already handled
    def rerun(at, out):
        x = ifnot(out, S('KismetSystemLibrary', 'IsValid', S('GameplayStatics', 'GetPlayerCharacter', SELF, ZERO)))
        unset, store = KM('EqualEqual_FloatFloat', ready, flt(0)), let(life, ready, now); x = cat(x, ifnot(at + x[1] + 5 + unset[1] + store[1], unset), store)
        x = cat(x, every('Sosed')); few = math(Less, size, ONE); x = cat(x, ifnot(at + x[1] + 5 + few[1] + 5, few), jump(out))
        x = cat(x, seto(old, cat(raw(0x6B), arr, KM('Subtract_IntInt', size, ONE))), ifnot(out, KM('EqualEqual_FloatFloat', done, flt(0))), let(life, done, flt(1)))
        game = S('KismetStringLibrary', 'StartsWith', S('KismetSystemLibrary', 'GetPathName', S('GameplayStatics', 'GetObjectClass', old)), raw(0x1F, *b'/Game/\0'), raw(0x24, 1))
        x = cat(x, ifnot(at + x[1] + 5 + game[1] + 5, game), jump(out))
        early = KM('Less_FloatFloat', KM('Subtract_FloatFloat', now, act(old, 'GetGameTimeSinceCreation')), ready)
        return cat(x, ifnot(out, early), ctx(old, cat(raw(0x1B), (p.nm('ReceiveBeginPlay'), 12), raw(0x16))))
    def reinit(at, out):
        """the mod tells a joiner to initialize only once; when that comes before the player is ready it is lost: no game mode, broken pause menu"""
        me = S('GameplayStatics', 'GetPlayerCharacter', SELF, ZERO); gm = S('KismetSystemLibrary', 'IsValid', S('GameplayStatics', 'GetGameMode', SELF))
        # naming the class here also keeps it in memory: a joiner may unload it on the way to the map, and then the mod's DLL cannot create its game mode
        keep = const(p.imp('BlueprintGeneratedClass', 'BP_GameMode_C', p.pkg('/Game/BP_GameMode'), ENG))
        x = cat(ifnot(out, S('KismetSystemLibrary', 'IsValid', keep)), ifnot(out, KM('NotEqual_FloatFloat', ready, flt(0))), ifnot(out, KM('Greater_FloatFloat', KM('Subtract_FloatFloat', now, ready), flt(1.5))))
        x = cat(x, ifnot(at + x[1] + 5 + gm[1] + 5, gm), jump(out)); x = cat(x, seto(old, me), ifnot(out, S('KismetSystemLibrary', 'IsValid', old)))
        return cat(x, ctx(old, cat(raw(0x1B), (p.nm('RPC Multicast OnInitialize'), 12), raw(0x16))))
    def hud(at, out):
        """creating the player clears the screen; put back what the map's own script had shown before. Runs once, right when the player is ready"""
        UMG = '/Script/UMG'; path = S('KismetSystemLibrary', 'GetPathName', SELF); STR = lambda n, *a: S('KismetStringLibrary', n, *a); T = lambda t: raw(0x1F, *t.encode() + b'\0')
        root, junk, i, ni = v('CallFunc_Concat_StrStr_ReturnValue'), v('CallFunc_GetDisplayName_ReturnValue'), v('Temp_int_Loop_Counter_Variable3'), p.ex('Temp_int_Loop_Counter_Variable3', F) + 1
        w = cat(raw(0x6B), arr, i); W = lambda n, *a: ctx(w, call(p.fn(UMG, 'UserWidget' if n != 'GetParent' else 'Widget', n), *a)); valid = lambda o: S('KismetSystemLibrary', 'IsValid', o)
        x = cat(ifnot(out, KM('EqualEqual_FloatFloat', ready, flt(0))), ifnot(out, valid(S('GameplayStatics', 'GetPlayerCharacter', SELF, ZERO))))
        x = cat(x, STR('Split', STR('RightChop', path, ONE), T('/'), root, junk, raw(0x24, 1), raw(0x24, 0))); game = STR('EqualEqual_StrStr', root, T('Game')); x = cat(x, ifnot(at + x[1] + 5 + game[1] + 5, game), jump(out))
        lib_ = const(p.imp('WidgetBlueprintLibrary', 'Default__WidgetBlueprintLibrary', p.pkg(UMG), UMG))
        x = cat(x, ctx(lib_, call(p.fn(UMG, 'WidgetBlueprintLibrary', 'GetAllWidgetsOfClass'), SELF, arr, const(p.cls(UMG, 'UserWidget')), raw(0x28))), let(ni, i, ZERO)); top = at + x[1]
        def body():
            a = ifnot(out, math(Less, i, size)); step = let(ni, i, KM('Add_IntInt', i, ONE)); own = STR('StartsWith', S('KismetSystemLibrary', 'GetPathName', S('GameplayStatics', 'GetObjectClass', w)), STR('Concat_StrStr', T('/'), STR('Concat_StrStr', root, T('/'))), raw(0x24, 1))
            nxt = lambda n: top + a[1] + n
            def rest(end):
                y = ifnot(end, own)
                for c in (valid(W('GetParent')), W('IsInViewport')): y = cat(y, ifnot(nxt(y[1]) + 5 + c[1] + 5, c), jump(end))
                return cat(y, W('AddToViewport', ZERO))
            n = rest(0)[1]; return cat(a, rest(nxt(n)), step, jump(top))
        return cat(x, body())
    parts = (hide, hud, rerun, reinit); at = hide_at; body = cat()
    for f in parts:   # each part leaves to the start of the next one
        g = (lambda a, o: f(o)) if f is hide else f; n = g(at, 0)[1]; body = cat(body, g(at, at + n)); at += n
    tail = cat(tail, body, again, POP); play_at = mem + tail[1]
    # the neighbor's AI (host only) keeps raw pointers to items and players; once a removed one is freed the host crashes. So the host frees nothing until the map changes
    purge = lambda t: S('KismetSystemLibrary', 'ExecuteConsoleCommand', SELF, raw(0x1F, *f'gc.TimeBetweenPurgingPendingKillObjects {t}'.encode() + b'\0'), NULL)
    hold, usual = purge(100000), purge(60); a_ = 5 + server[1] + 5 + solo[1] + 5   # host of a room / everything else, the menu included
    gc_ = cat(ifnot(play_at + a_ + hold[1] + 5, server), ifnot(play_at + a_, solo), jump(play_at + a_ + hold[1] + 5), hold, jump(play_at + a_ + hold[1] + 5 + usual[1]), usual); tail = cat(tail, gc_)
    begin_at = mem + tail[1]
    stub = 'ReceiveBeginPlay'; _, c, _, m = p.script(stub); k = c.index(p.nm(F) + b'\x1D') + 9; entry = struct.unpack_from('<I', c, k)[0]
    p.set_script(stub, c[:k] + struct.pack('<I', play_at) + c[k+4:], m)
    g = cat(ifnot(begin_at + 5 + server[1] + 5 + same(new, SELF)[1] + spawn[1] + 5, server), ifnot(entry, same(new, SELF)), spawn, jump(entry)); tail = cat(tail, g, again, jump(entry), END)
    p.set_script(F, code + tail[0], mem + tail[1])
    U = 'UserConstructionScript'; assert p.script(U)[1] == b'\x04\x0B\x53'
    u = cat(raw(0x1B), (p.nm(F), 12), raw(0x1D), u32(mem), raw(0x16), raw(4, 0x0B), END); p.set_script(U, *u)
    p.save(dst); return p

def gamemode(src, dst):
    """Items: every player simulates throws on their own, so they come to rest in different places. Once an item lies still (or a door
    changed state) on the host, its state is sent again with the mod's own join-time sync."""
    p = Pkg(src); F = 'ExecuteUbergraph_BP_GameMode'
    lib = lambda c, m=ENG: const(p.imp(c, 'Default__' + c, p.pkg(m), m))
    S = lambda c, n, *a: ctx(lib(c), call(p.fn(ENG, c, n), *a))
    KM = lambda n, *a: math(p.fn(ENG, 'KismetMathLibrary', n), *a)
    loc = lambda n: (p.ex(n, F) + 1, cat(raw(0), obj(p.ex(n, F) + 1)))
    act = lambda o, n, *a: ctx(o, call(p.fn(ENG, 'Actor', n), *a))
    # temporaries of the original graph, all of them set again before it reads them
    (_, a), (nj, j), (nk, k), (ns, s), (_, pc) = map(loc, ('CallFunc_Array_Get_Item4', 'Temp_int_Loop_Counter_Variable3', 'Temp_int_Array_Index_Variable3', 'Temp_float_Variable', 'CallFunc_GetPlayerController_ReturnValue1'))
    life = p.imp('FloatProperty', 'InitialLifeSpan', p.cls(ENG, 'Actor'))   # read by the engine only in BeginPlay: free to remember what was sent
    mine, sent = cat(raw(1), obj(life)), ctx(a, cat(raw(1), obj(life)))
    i32 = lambda v: cat(raw(0x1D), u32(v)); flt = lambda v: cat(raw(0x1E), (struct.pack('<f', v), 4)); seto = lambda o, e: cat(raw(0x5F), o, e)
    size = lambda x: S('KismetArrayLibrary', 'Array_Length', x); objs = cat(raw(1), obj(p.ex('ReplicatedActors', 'BP_GameMode_C') + 1))
    state = S('GameplayStatics', 'GetGameState', SELF); players = ctx(state, cat(raw(1), obj(next(-i - 1 for i, x in enumerate(p.imports) if x[2] == 'ConnectedPlayers'))))
    lat = next(-i - 1 for i, x in enumerate(p.imports) if x[2] == 'LatentActionInfo' and x[0] == 'ScriptStruct')
    again = lambda at: S('KismetSystemLibrary', 'Delay', SELF, flt(0.1), cat(raw(0x2F), obj(lat), u32(24), raw(0x5B), u32(at), raw(0x1D), u32(20261225), raw(0x21), (p.nm(F), 12), SELF, raw(0x30)))
    iff = lambda at, cond, yes, no=(b'', 0): cat(ifnot(at + 5 + cond[1] + yes[1] + (5 if no[1] else 0), cond), yes, *([jump(at + 5 + cond[1] + yes[1] + 5 + no[1]), no] if no[1] else []))
    _, code, _, mem = p.script(F); code = retarget(code, 15, mem)
    begin = cat(again(0), jump(15)); R = mem + begin[1]; begin = cat(again(R), jump(15))
    door = cat(raw(0x2E), obj(p.cls(HN, 'Door')), a); simulates = ctx(act(a, 'K2_GetRootComponent'), call(p.fn(ENG, 'SceneComponent', 'IsSimulatingPhysics'), cat(raw(0x21), (p.nm('None'), 12))))
    vec = cat(raw(0x23), (struct.pack('<3f', 1, 1.7, 2.3), 12))
    def step(end):
        top = R + 0; head = cat(ifnot(end, KM('Greater_IntInt', size(objs), ZERO)), let(nk, k, ZERO)); top = R + head[1]
        def body(nxt):
            at = top; out = []
            def add(x): nonlocal at; out.append(x); at += x[1]
            add(ifnot(end, KM('Less_IntInt', k, i32(60)))); add(let(nk, k, KM('Add_IntInt', k, ONE)))
            wrap = KM('Less_IntInt', KM('FTrunc', mine), size(objs)); z = let(life, mine, flt(0)); add(ifnot(at + 5 + wrap[1] + 5, wrap)); add(jump(at + 5 + z[1])); add(z)
            add(seto(a, cat(raw(0x6B), objs, KM('FTrunc', mine)))); add(let(life, mine, KM('Add_FloatFloat', mine, flt(1))))
            add(ifnot(nxt, S('KismetSystemLibrary', 'IsValid', a))); add(let(ns, s, flt(0)))
            still = KM('Less_FloatFloat', KM('VSize', act(a, 'GetVelocity')), flt(25)); where = let(ns, s, KM('Dot_VectorVector', act(a, 'K2_GetActorLocation'), vec))
            add(iff(at, simulates, cat(ifnot(nxt, still), where)))
            add(iff(at, S('KismetSystemLibrary', 'IsValid', door), let(ns, s, KM('Multiply_FloatFloat', KM('Add_FloatFloat', KM('Conv_ByteToFloat', ctx(door, call(p.fn(HN, 'Door', 'GetDoorState')))), flt(1)), flt(1000)))))
            add(ifnot(nxt, KM('NotEqual_FloatFloat', s, flt(0))))   # carried, stored or fixed in place: leave alone
            moved = KM('Greater_FloatFloat', KM('Abs', KM('Subtract_FloatFloat', s, sent)), flt(5)); isdoor = S('KismetSystemLibrary', 'IsValid', door); add(ifnot(nxt, KM('BooleanOR', moved, isdoor)))
            now = S('GameplayStatics', 'GetTimeSeconds', SELF); settled = KM('Greater_FloatFloat', now, flt(20)); keep = let(life, sent, s); add(let(nj, j, ZERO))
            # right after the start only remember the places; afterwards s = -1 means: changed, send to everybody
            add(iff(at, moved, cat(keep, ifnot(nxt, settled), let(ns, s, flt(-1)))))
            loop = at; add(ifnot(nxt, KM('Less_IntInt', j, size(players)))); add(seto(pc, act(cat(raw(0x6B), players, j), 'GetOwner'))); add(let(nj, j, KM('Add_IntInt', j, ONE)))
            add(ifnot(loop, S('KismetSystemLibrary', 'IsValid', pc))); local = ctx(pc, call(p.fn(ENG, 'Controller', 'IsLocalController'))); add(ifnot(at + 5 + local[1] + 5, local)); add(jump(loop))
            # a friend gets nothing about objects farther than about 150 m, so doors opened there before the join stay closed for that friend. Send all doors again
            # 8 s and 25 s after a join through the game state, which reaches everybody (the mod sends live door changes the same way)
            ps = cat(raw(0x6B), players, KM('Subtract_IntInt', j, ONE)); joined = ctx(ps, cat(raw(1), obj(life)))   # unused otherwise: when this player was first seen
            fresh = KM('EqualEqual_FloatFloat', joined, flt(0)); add(iff(at, fresh, let(life, joined, now))); since = KM('Subtract_FloatFloat', now, joined)
            lap = KM('Add_FloatFloat', KM('Divide_FloatFloat', KM('Conv_IntToFloat', size(objs)), flt(450)), flt(0.2))   # longer than one round over all items
            due = lambda t: KM('BooleanAND', KM('Greater_FloatFloat', since, flt(t)), KM('Less_FloatFloat', since, KM('Add_FloatFloat', lap, flt(t))))
            late = cat(ctx(state, cat(raw(0x1B), (p.nm('RPC Multicast SetDoorState'), 12), door, ctx(door, call(p.fn(HN, 'Door', 'GetDoorState'))), NULL, flt(0), ctx(door, cat(raw(1), obj(p.imp('ObjectProperty', 'm_pBlockChair', p.cls(HN, 'Door'))))), raw(0x16))), jump(loop))
            add(iff(at, KM('BooleanAND', isdoor, KM('BooleanOR', due(8), due(25))), late)); add(ifnot(loop, KM('Less_FloatFloat', s, flt(0))))
            comp = act(a, 'GetComponentByClass', const(next(-i - 1 for i, x in enumerate(p.imports) if x[2] == 'BP_BaseSyncComponent_C')))
            add(ctx(comp, cat(raw(0x1B), (p.nm('RPC Server SyncActor'), 12), pc, raw(0x16)))); add(jump(loop))
            return cat(*out)
        return cat(head, body(top))   # `next` is the top of the loop
    n = step(0)[1]; tail = cat(begin, step(R + n), again(R), POP, END)
    p.set_script(F, code + tail[0], mem + tail[1]); p.save(dst); return p

def menupause(src, dst):
    """A friend's pause menu is created before his game mode is; its start code gave up then and left the editor's placeholders (English texts, MMMM).
    Now it starts without the game mode and picks it up as soon as there is one."""
    p = Pkg(src); F = 'ExecuteUbergraph_BPW_MenuPause'; var = lambda n: cat(raw(0), obj(p.ex(n, F) + 1))
    S = lambda c, n, *a: ctx(const(p.imp(c, 'Default__' + c, p.pkg(ENG), ENG)), call(p.fn(ENG, c, n), *a))
    lat = next(-i - 1 for i, x in enumerate(p.imports) if x[2] == 'LatentActionInfo' and x[0] == 'ScriptStruct')
    wait = lambda at: S('KismetSystemLibrary', 'Delay', SELF, cat(raw(0x1E), (struct.pack('<f', 0.2), 4)), cat(raw(0x2F), obj(lat), u32(24), raw(0x5B), u32(at), raw(0x1D), u32(20261226), raw(0x21), (p.nm(F), 12), SELF, raw(0x30)))
    _, code, _, mem = p.script(F); gm = p.ex('GameMode', 'BPW_MenuPause_C') + 1; base = p.cls(HN, 'HelloNeighborRebornGameMode')
    mode = cat(raw(0x2E), obj(base), S('GameplayStatics', 'GetGameMode', SELF)); ready = S('KismetSystemLibrary', 'IsValid', mode)
    first = cat(wait(0), jump(3086)); again_ = mem + first[1]; first = cat(wait(again_), jump(3086)); take = cat(raw(0x5F), cat(raw(1), obj(gm)), mode, cat(raw(0x1B), (p.nm('UpdateButtonGraphics'), 12), raw(0x24, 6), raw(0x16)))
    n = 5 + ready[1] + take[1] + 1; tail = cat(first, ifnot(again_ + n, ready), take, POP, wait(again_), POP, END)
    old = b'\x07' + struct.pack('<I', 4472); assert code.count(old) == 1
    p.set_script(F, code.replace(old, b'\x07' + struct.pack('<I', mem)) + tail[0], mem + tail[1]); p.save(dst); return p

class Typed(kis.K):
    """disassembler that also checks operand kinds: names alone hid a class used as a variable"""
    def kind(s, at):
        i = struct.unpack_from('<i', s.d, at)[0]
        return s.u.imports[-i-1][0] if i < 0 else s.u.ref(s.u.exports[i-1][0]) if i else 'None'
    def e(s):
        o, at = s.d[s.p], s.p + 1
        if o in (0, 1, 2, 0x48, 0x42, 0x0F): assert s.kind(at).endswith('Property') or o == 0x0F and s.kind(at) == 'None', (hex(o), at, s.kind(at))
        if o in (0x1C, 0x68): assert s.kind(at) == 'Function', (hex(o), at, s.kind(at))
        return super().e()

def check(src, dst, changed):
    q = Pkg(dst)
    for n in changed:
        _, c, _, m = q.script(n); k = Typed(q); k.d, k.p, k.m = c, 0, 0
        while k.p < len(c): k.e()
        assert k.m == m
    a = {n: c for _, n, c in kis.funcs(src)}; b = {n: c for _, n, c in kis.funcs(dst)}; assert a.keys() == b.keys()
    ua, ub = UA(src), UA(dst); assert len(ua.exports) == len(ub.exports)
    for x, y in zip(ua.exports, ub.exports):
        if x[3] in LABELS: assert x[4] == y[4]
        elif x[3] not in changed: assert ua.b[x[5]:x[5]+x[4]] == ub.b[y[5]:y[5]+y[4]], x[3]
        else: print('changed', x[3], x[4], '->', y[4])
    for n in a:
        if n not in changed: assert a[n] == b[n], n
        else:
            offs = {o for o, _ in b[n]}
            for o, t in b[n]:
                assert '!!' not in t, t
                if 'goto ' in t and '*' not in t: assert int(t.rsplit('goto ', 1)[1]) in offs, t
            print('\n'.join(f'{o:6} {t}' for o, t in b[n] if (o, t) not in a[n]))

if __name__ == '__main__':
    s, d = sys.argv[1:3]
    for rel, fn, ch in (('Content/UMG/Start/BPW_StartGame.uasset', lobby, ('ExecuteUbergraph_BPW_StartGame', 'Get_TextBlock_277_Text_0', 'UpdateButtonCreateGame', 'Construct')),
                        ('Content/BP_GameState.uasset', gamestate, ('ExecuteUbergraph_BP_GameState', 'ReceiveBeginPlay', 'UserConstructionScript')),
                        ('Content/UMG/Menus/BPW_MenuPause.uasset', menupause, ('ExecuteUbergraph_BPW_MenuPause',)),
                        ('Content/BP_GameMode.uasset', gamemode, ('ExecuteUbergraph_BP_GameMode',))):
        p = fn(f'{s}/{rel}', f'{d}/{rel}'); print('\n##', rel, 'new names', p.new_names, 'new imports', len(p.new_imps)); check(f'{s}/{rel}', f'{d}/{rel}', ch)
    print('\nOK')
