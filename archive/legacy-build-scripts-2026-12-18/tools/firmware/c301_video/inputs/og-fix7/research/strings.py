from fw import *
import json,re,hashlib
ZO,ZP=0x431a2a48,0x437c3e40
def zf(lang,tid):
    o=u64('base',ZO+8*lang); p=u64('base',ZP+8*lang); a,b=struct.unpack('<II',rd('base',o+4*tid,8)); return rd('base',p+a,b-a).decode('utf-16le')
o6=[u64('z6',0x433AA358+8*i) for i in range(29)]; p6=[u64('z6',0x43a8a878+8*i) for i in range(29)]
def z6(lang,tid):
    a,b=struct.unpack('<II',rd('z6',o6[lang]+4*tid,8)); return rd('z6',p6[lang]+a,b-a).decode('utf-16le')
zf_vft=u32('base',0x439E07BC)  # row 0x3033 label
print('zf 0x3033 label',hex(zf_vft), repr(zf(1,zf_vft)))
same=sum(zf(l,zf_vft)==z6(l,0x506) for l in range(29)); print('lang-order parity Video file type:',same,'/29')
def cave(lang,t):
    a=0x401F0000+(lang*9+t)*16; return rd('base',u64('base',a),u32('base',a+8)).decode('utf-16le')
def grp(n,sep):
    s=str(n); return s if sep=='' else s[:-3]+sep+s[-3:]
def tier(lang,tid):   # Zf 'JPEG fine'/'JPEG basic' minus the JPEG token -> Fine/Basic
    t=re.sub(r'\s*JPEG\s*','',zf(lang,tid)); t=re.sub(r'^([\u200f]?)[\s,]+',r'\1',t).strip()
    i=1 if t.startswith('\u200f') else 0
    c=t[i]; c='\u0130' if (lang==20 and c=='i') else c.upper()
    return t[:i]+c+t[i+1:]
out={}
for lang in range(29):
    fx=[cave(lang,t) for t in range(3)]
    m=re.search(r'4([ ,.]?)032',fx[0]); sep=m.group(1)
    for k,(w,h) in enumerate(((6048,4032),(4032,2688))):
        for r in range(3):
            s=fx[r].replace('[FX]','[FX 3:2]')
            s=s.replace(grp(2268,sep),'\0H').replace(grp(4032,sep),grp(w,sep)).replace('\0H',grp(h,sep))
            out.setdefault(hex(0x6009+3*k+r),[]).append(s)
    out.setdefault('0x600f',[]).append(z6(lang,0x889)); out.setdefault('0x6010',[]).append(z6(lang,0x373)); out.setdefault('0x6011',[]).append(z6(lang,0x374))
    out.setdefault('0x6012',[]).append(tier(lang,0x2e4)); out.setdefault('0x6013',[]).append(tier(lang,0x2e6))
json.dump(out,open('slicec_strings.json','w'),ensure_ascii=False,indent=1)
for t in out: print(t, repr(out[t][1]), '| JP', repr(out[t][0]), '| AR', repr(out[t][28]))
tot=sum(len(s.encode('utf-16le')) for v in out.values() for s in v); uniq=len({s for v in out.values() for s in v})
print('pool bytes(no dedup)',tot,'unique',uniq,'index bytes',29*11*16)
print('sha256 strings json',hashlib.sha256(open('slicec_strings.json','rb').read()).hexdigest())
