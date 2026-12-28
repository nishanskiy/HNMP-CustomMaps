"""mkdelta.py <out.patch> <new file> <old file>...: new = copies from old + our own bytes; prints how much is ours. Format after deflate: (u32 srcoff, u32 len, u32 inslen, bytes)*"""
import sys,struct,zlib,hashlib
def delta(a,b):
    K=16; idx={}
    for i in range(0,len(a)-K+1,8): idx.setdefault(a[i:i+K],i)
    ops=[]; ins=bytearray(); t=0; d=None; n=len(b)
    def ext(s,t):
        k=0; m=min(len(a)-s,n-t); 
        while k<m:
            q=min(4096,m-k)
            if a[s+k:s+k+q]==b[t+k:t+k+q]: k+=q; continue
            while k<m and a[s+k]==b[t+k]: k+=1
            break
        return k
    while t<n:
        s=None
        if d is not None and 0<=t+d and a[t+d:t+d+8]==b[t:t+8] and t+8<=n: s=t+d      # same shift as before: small numbers changed in place
        else:
            s=idx.get(b[t:t+K])
        L=ext(s,t) if s is not None else 0
        if L>=12 or (L>=8 and d is not None and s==t+d):
            while ins and s>0 and a[s-1]==ins[-1]: ins.pop(); s-=1; t-=1; L+=1
            ops.append((bytes(ins),s,L)); ins=bytearray(); t+=L; d=s+L-t
        else: ins.append(b[t]); t+=1
    if ins: ops.append((bytes(ins),0,0))
    return ops
def apply(a,ops): return b''.join(i+a[s:s+l] for i,s,l in ops)
if __name__=='__main__':
    new=open(sys.argv[2],'rb').read(); old=b''.join(open(f,'rb').read() for f in sys.argv[3:]); ops=delta(old,new); assert apply(old,ops)==new
    raw=b''.join(struct.pack('<III',len(i),s,l)+i for i,s,l in ops); c=zlib.compressobj(9,zlib.DEFLATED,-15); z=c.compress(raw)+c.flush(); open(sys.argv[1],'wb').write(z)
    print('new',len(new),'ours',sum(len(i) for i,_,_ in ops),'pieces',len(ops),'patch file',len(z)); print('old',hashlib.sha256(old).hexdigest()); print('new',hashlib.sha256(new).hexdigest())
