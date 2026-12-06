import subprocess, sys, numpy as np
fn=sys.argv[1]; ch=int(sys.argv[2]) if len(sys.argv)>2 else 1
fs=float(sys.argv[3]) if len(sys.argv)>3 else 2e6
raw=subprocess.run(['sigrok-cli','-i',fn,'-O','binary'],capture_output=True).stdout
a=np.frombuffer(raw,dtype=np.uint8)
b=(a>>ch)&1; e=np.flatnonzero(np.diff(b)); lv=b[e+1]
frames=[];cur=[];t0=None
for i in range(len(e)-1):
    d=(e[i+1]-e[i])/fs*1e6
    if lv[i]==1:
        if d>2000:
            if cur: frames.append((t0,cur))
            cur=[];t0=None
        else:
            if t0 is None: t0=e[i]/fs
            cur.append(1 if d>200 else 0)
    else:
        if d>2000 and cur: frames.append((t0,cur)); cur=[]; t0=None
for t,f in frames:
    if len(f)!=48: print(f'{t:7.3f}s  len {len(f)}'); continue
    by=[int(''.join(map(str,f[i:i+8])),2) for i in range(0,48,8)]
    print(f'{t:7.3f}s  '+' '.join(f'{x:02X}' for x in by))
gaps=np.flatnonzero(np.diff(e)/fs>0.1)
for g in gaps: print(f'gap {e[g]/fs:.2f}s -> {e[g+1]/fs:.2f}s')
print('last edge', e[-1]/fs if len(e) else None, 'total frames', len(frames))
