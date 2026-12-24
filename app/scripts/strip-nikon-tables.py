#!/usr/bin/env python3
"""Keep Nikon's data out of the published mod files.

Mods repeat pieces of Nikon's tables at new places. This replaces every such piece by "copy N bytes from
address X of the user's own firmware". sync-and-build-release.py runs it after each export; parts that
are already done stay as they are. Needs numpy:

    python3 app/scripts/strip-nikon-tables.py ORIGINAL_EG [CHECKOUT]
"""
import bisect,hashlib,json,struct,sys,zlib
from pathlib import Path
import numpy as np
MIN=16            # shortest piece worth a copy
STOCK=Path(sys.argv[1]).read_bytes(); ROOT=Path(sys.argv[2]) if len(sys.argv)>2 else Path(__file__).resolve().parents[2]; sha=lambda b:hashlib.sha256(b).hexdigest()
off=lambda va: va-0x40160000 if va<0xA0000000 else va-0x9FE091000
if sha(STOCK)!='0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8': sys.exit('not Nikon\'s original C 3.01 EG')
A=np.frombuffer(STOCK,np.uint8)
def plain(b): return len(set(b))<5
# index: every 8 bytes at 4-byte steps, sorted
P=np.arange(0,len(A)-8,4,dtype=np.int64); W=np.frombuffer(STOCK,'<u4',len(A)//4).astype(np.uint64)
V=(W[:-1]|(W[1:]<<np.uint64(32)))[:len(P)]; order=np.argsort(V,kind='stable'); V=V[order]; P=P[order]
def places(b8):
    v=np.uint64(int.from_bytes(b8,'little')); i=int(np.searchsorted(V,v)); j=int(np.searchsorted(V,v,'right')); return P[i:min(j,i+400)].tolist()
def pieces(o,new):
    """[(rel,src,n)]: longest pieces of `new` that Nikon has elsewhere and not already at the same place."""
    old=STOCK[o:o+len(new)]; out=[]; i=done=0
    while i+MIN<=len(new):
        if new[i:i+MIN]==old[i:i+MIN] or plain(new[i:i+MIN]): i+=1; continue
        best=(0,0,0)
        for s in places(new[i:i+8]):
            if new[i:i+MIN]!=STOCK[s:s+MIN]: continue
            n=MIN
            while i+n<len(new) and s+n<len(STOCK)-2 and new[i+n]==STOCK[s+n]: n+=1
            b=0
            while i-b>done and s-b>0 and new[i-b-1]==STOCK[s-b-1]: b+=1
            best=max(best,(n+b,i-b,s-b))
        n,at,s=best
        if n: out.append((at,s,n)); i=done=at+n
        else: i+=1
    return out
def split(o,mask):
    """(mask with zeros at the copied places, copies)"""
    new=bytes(a^b for a,b in zip(STOCK[o:o+len(mask)],mask)); c=pieces(o,new); m=bytearray(mask)
    for at,s,n in c: m[at:at+n]=bytes(n)
    return bytes(m),c
stats=[0,0]
def count(c): stats[0]+=len(c); stats[1]+=sum(x[2] for x in c)
# 1. scripts/library
L=ROOT/'scripts/library'; index=json.loads((L/'library.json').read_bytes()); old_index=(L/'library.json').read_bytes()
for row in index['features']:
    p=L/'features'/(row['id']+'.json'); raw=p.read_bytes(); j=json.loads(raw); hit=0
    if row['id']!='33-afmodels' and not any(op[0]=='c' for r in j['records'] for op in r[3]):
        for r in j['records']:
            m,c=split(off(int(r[0],16)),bytes.fromhex(r[3][0][1]))
            if not c: continue
            hit+=len(c); ops=[]; at=0
            for rel,s,n in c:
                if rel>at: ops.append(['x',m[at:rel].hex()])
                ops.append(['c',s,n]); at=rel+n
            if at<len(m): ops.append(['x',m[at:].hex()])
            r[3]=ops; count(c)
    if hit:
        p.write_text(json.dumps(j,indent=1)+('\n' if raw.endswith(b'\n') else ''),encoding='utf-8'); row['sha256']=sha(p.read_bytes())
print('scripts: copies',stats)
new_index=(json.dumps(index,indent=1)+('\n' if old_index.endswith(b'\n') else '')).encode(); (L/'library.json').write_bytes(new_index)
m=ROOT/'scripts/merge.py'; t=m.read_text(); assert t.count(sha(old_index))==1; m.write_text(t.replace(sha(old_index),sha(new_index)))
# 2. app library (a checkout that only holds the scripts has none)
z=ROOT/'app/embedded/zf-mods-library.zfm'
if not z.exists(): print('app: no library here, skipped'); sys.exit(0)
b=z.read_bytes(); n,=struct.unpack_from('<I',b,8); H=json.loads(b[12:12+n]); p=12+n; k,=struct.unpack_from('<I',b,p); p+=4; E=[]
for _ in range(k):
    n,=struct.unpack_from('<H',b,p); name=b[p+2:p+2+n].decode(); p+=2+n; raw_len,=struct.unpack_from('<I',b,p); digest=b[p+4:p+36]; p+=36; n,=struct.unpack_from('<I',b,p); p+=4; E.append([name,raw_len,digest,b[p:p+n]]); p+=n
assert p==len(b); stats[:]=[0,0]; cache={}
for e in E:
    if e[0]=='library.json':
        assert zlib.decompress(e[3])==old_index; raw=new_index; H['index_sha256']=sha(raw)
    elif e[0].endswith('.json') and e[0].split('/')[0] in ('banks','glue'):
        j=json.loads(zlib.decompress(e[3])); copies=[]
        if 'copies' in j: continue
        for i,r in enumerate(j['records']):
            key=(r[0],r[3])
            if key not in cache: cache[key]=split(off(int(r[0],16)),bytes.fromhex(r[3]))
            mask,c=cache[key]
            if c: r[3]=mask.hex(); copies+=[[i,*x] for x in c]; count(c)
        if not copies: continue
        j['copies']=copies; raw=json.dumps(j,separators=(',',':'),sort_keys=False).encode()
        if e[0].startswith('banks/'): next(x for x in H['banks'] if x['id']==j['id'])['sha256']=sha(raw)
        else: H['glue_sha256'][j['mask']]=sha(raw)
    else: continue
    e[1:]=[len(raw),hashlib.sha256(raw).digest(),zlib.compress(raw,9)]
h=json.dumps(H,separators=(',',':'),ensure_ascii=False).encode(); o=b[:8]+struct.pack('<I',len(h))+h+struct.pack('<I',len(E))
for name,l,d,c in E: o+=struct.pack('<H',len(name))+name.encode()+struct.pack('<I',l)+d+struct.pack('<I',len(c))+c
z.write_bytes(o); print('app: copies',stats,'library',len(b),'->',len(o))
q=ROOT/'app/embedded/library-meta.json'; M=json.loads(q.read_text()); M.update(container_bytes=len(o),container_sha256=sha(o),raw_payload_bytes=sum(e[1] for e in E),compressed_payload_bytes=sum(len(e[3]) for e in E),index_sha256=sha(new_index))
for x in M['banks']:
    y=next(y for y in H['banks'] if y['id']==x['id'])
    if 'sha256' in x: x['sha256']=y['sha256']
if 'glue_sha256' in M: M['glue_sha256']=H['glue_sha256']
q.write_text(json.dumps(M,indent=2,ensure_ascii=False)+'\n')
