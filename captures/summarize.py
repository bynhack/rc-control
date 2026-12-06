import sys, subprocess, collections
rev=lambda x:int(f'{x:08b}'[::-1],2)
out=subprocess.run(['python3','decode_pin5.py',sys.argv[1],'1','2e6'],capture_output=True,text=True).stdout
vals=[]
for l in out.splitlines():
    p=l.split()
    if len(p)==7: vals.append((float(p[0][:-1]),)+tuple(int(x,16) for x in p[1:]))
print('frames',len(vals))
print('held values (flags hex, throttle, steering, b5, b6):')
c=collections.Counter((f'{v[2]:02X}',rev(v[3]),rev(v[4]),f'{v[5]:02X}',f'{v[6]:02X}') for v in vals)
for k,n in c.most_common(8): print(' ',k,n)
prev=None
for v in vals:
    k=(v[2],v[5],v[6],v[1]>>4)
    if k!=prev: print(f'  change {v[0]:.2f}s B0={v[1]:02X} flags={v[2]:02X} th={rev(v[3])} st={rev(v[4])} B5={v[5]:02X} B6={v[6]:02X}'); prev=k
