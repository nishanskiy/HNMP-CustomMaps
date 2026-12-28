"""fixdll.py <original dxgi.dll> <fixed>: frees the actor lists that the multiplayer mod's library asks the engine for and forgets.
They are not freed at once, the caller is still using them, but queued and freed 8 game frames later: every function of the library that takes a list
is done with it within the same frame. When the queue is full a list is left alone, as before."""
import sys,struct,hashlib
SRC='a2891dddbf64b63b9ec0bc5c2853b68b9e6c6a4b5285f8333d9bbc89212d7a55'   # the only version this is made for
b=bytearray(open(sys.argv[1],'rb').read()); assert hashlib.sha256(b).hexdigest()==SRC,'another version of dxgi.dll'
pe=struct.unpack_from('<I',b,0x3C)[0]; n=struct.unpack_from('<H',b,pe+6)[0]; opt=pe+24; tab=opt+struct.unpack_from('<H',b,pe+20)[0]; off=lambda rva: rva-0x1000+0x400   # .text
CODE,RING,N=0x31000,0x32000,1<<20; HEAD=RING+16*N; TAIL=HEAD+4; FRAMES=8
GETMODULE,FREE,FRAME=0x20000,0x5E33B0,0x2FD9A90   # import slot of GetModuleHandleW; in the game's exe: FMemory::Free, GFrameCounter
assert n==6 and struct.unpack_from('<I',b,opt+56)[0]==0x31000 and len(b)==0x2B200 and tab+40*8<=0x400
code=bytearray(); at=lambda: CODE+len(code)
def rip(op,target,tail=b''): code.extend(op+struct.pack('<i',target-(at()+len(op)+4+len(tail)))+tail)
def call(target): rip(b'\xE8',target)
hx=lambda t: code.extend(bytes.fromhex(t.replace(' ','')))
def short(op): code.extend(bytes([op,0])); return len(code)   # forward jump, closed by land()
def land(j): d=len(code)-j; assert 0<=d<128; code[j-1]=d
queue=at()                                   # queue(rcx = list data); game thread only, like the whole library
hx('48 85 C9 75 01 C3')                      # nothing allocated
hx('53 56 57 48 83 EC 20 48 8B D9 33 C9'); rip(b'\xFF\x15',GETMODULE)          # rbx = list
hx('48 8B F0'); code+=b'\x48\x8B\xBE'+struct.pack('<I',FRAME)                  # rsi = exe, rdi = frame now
loop=len(code)
rip(b'\x8B\x05',HEAD); rip(b'\x3B\x05',TAIL); j1=short(0x74)                   # queue empty
code+=b'\x25'+struct.pack('<I',N-1); hx('48 C1 E0 04'); rip(b'\x48\x8D\x15',RING); hx('48 03 D0 48 8B C7 48 2B 42 08'); hx('48 83 F8')
code.append(FRAMES); j2=short(0x72)                                            # the oldest one is still too young
hx('48 8B 0A'); rip(b'\xFF\x05',HEAD); code+=b'\x48\x8D\x86'+struct.pack('<I',FREE); hx('FF D0')
code+=b'\xEB'+struct.pack('<b',loop-(len(code)+2))
land(j1); land(j2)
rip(b'\x8B\x05',TAIL); hx('8B C8'); rip(b'\x2B\x0D',HEAD); code+=b'\x81\xF9'+struct.pack('<I',N); j3=short(0x73)   # full
code+=b'\x25'+struct.pack('<I',N-1); hx('48 C1 E0 04'); rip(b'\x48\x8D\x15',RING); hx('48 03 D0 48 89 1A 48 89 7A 08'); rip(b'\xFF\x05',TAIL)
land(j3); hx('48 83 C4 20 5F 5E 5B C3')
helper=at()                                  # in the GetAllActorsOfClass helper: the list is at its rsp+78h
code+=bytes.fromhex('4883EC28 488B8C24A8000000'.replace(' ','')); call(queue); code+=bytes.fromhex('4883C428 488B8C2490000000 C3'.replace(' ',''))
slots=at()                                   # after Inventory.GetActorsInSlots: the list is at rbp-39h
code+=bytes.fromhex('4883EC28 488B4DC7'.replace(' ','')); call(queue); code+=bytes.fromhex('4883C428'); rip(b'\x48\x8B\x05',0x2C210); code+=b'\xC3'
def hook(rva,old,target):
    o=off(rva); old=bytes.fromhex(old); assert b[o:o+len(old)]==old,(hex(rva),b[o:o+len(old)].hex()); b[o:o+len(old)]=b'\xE8'+struct.pack('<i',target-(rva+5))+b'\x90'*(len(old)-5)
hook(0xB825,'488B8C2488000000',helper); hook(0x130A1,'488B0568910100',slots)
raw=len(b); assert len(code)<=0x200; b+=code.ljust(0x200,b'\xCC')
for k,(nm,vs,va,rs,ro,fl) in enumerate(((b'.nfix',len(code),CODE,0x200,raw,0x60000020),(b'.nring',16*N+16,RING,0,0,0xC0000080))): struct.pack_into('<8sIIIIIIHHI',b,tab+40*(n+k),nm,vs,va,rs,ro,0,0,0,0,fl)
struct.pack_into('<H',b,pe+6,n+2); struct.pack_into('<I',b,opt+56,(RING+16*N+16+0xFFF)&~0xFFF); struct.pack_into('<I',b,opt+4,struct.unpack_from('<I',b,opt+4)[0]+0x200)
open(sys.argv[2],'wb').write(b); print('ok',len(b),hashlib.sha256(b).hexdigest())
