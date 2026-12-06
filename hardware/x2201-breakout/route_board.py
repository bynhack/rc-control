"""Routes the breakout: breakout.kicad_pcb (gen_pcb.py's placement) -> route.json (tracks, vias, fills), with router.cpp.

EasyEDA's own autorouter left the GND in pieces (the 2026-12-04 review), so the board is routed here: two layers, 0.1 mm
grid, every net ripped up and rerouted until none conflict; the bottom layer is dear, so it stays one GND plane.
5V, VTX and the steering motor's lines keep to the top (only the low-current 5V branch to the EP2 may hop).
Then: route.json is written into the EasyEDA project through its API, checked there, read back, and eda_to_kicad.py run.
The fixed copper below (combs at J1, the GND patch under U1) is in this board's coordinates: check it after moving J1 or U1.

Run with KiCad's Python (needs clang++).
"""
import collections, json, math, os, subprocess, tempfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
board = pcbnew.LoadBoard(os.path.join(HERE, "breakout.kicad_pcb"))
os.chdir(tempfile.mkdtemp())
pads = []
for f in board.GetFootprints():
    for q in f.Pads():
        bb = q.GetBoundingBox()
        pads.append(dict(ref=f.GetReference(), num=q.GetNumber(), net=q.GetNetname(), x0=bb.GetLeft() / 1e6, y0=bb.GetTop() / 1e6,
                         x1=bb.GetRight() / 1e6, y1=bb.GetBottom() / 1e6, th=q.GetAttribute() == 0,
                         bot=q.IsOnLayer(pcbnew.B_Cu) and not q.IsOnLayer(pcbnew.F_Cu)))
json.dump(pads, open("pads.json", "w"))

# ---- the problem: fixed copper and nets
P=json.load(open("pads.json")); P=[p for p in P if p["ref"] not in("MH1","MH2")]
nets=sorted({p["net"] for p in P if p["net"]}); nid={n:i for i,n in enumerate(nets)}
def lay(p): return 3 if p["th"] else 2 if p["bot"] else 1
R=[]  # x0 y0 x1 y1 layers net ispad
for p in P: R.append((p["x0"],p["y0"],p["x1"],p["y1"],lay(p),nid.get(p["net"],-1),1))
G=nid["GND"]
R+= [(6.19,19.35,7.7,21.65,1,nid["5V"],0),(6.19,23.35,7.7,24.15,1,nid["VTX"],0)]
R+= [(13.57,9.4,15.43,11.7,1,G,0),(13.1,11.7,15.9,14.3,1,G,0),(15.9,12.3,18.6,12.9,1,G,0)]
pad=lambda r,n:next(p for p in P if p["ref"]==r and p["num"]==str(n))
def term(p):
    sx=min(.2,(p["x1"]-p["x0"])/2-.051); sy=min(.2,(p["y1"]-p["y0"])/2-.051)
    return (p["x0"]+sx,p["y0"]+sy,p["x1"]-sx,p["y1"]-sy,lay(p))
out=[]  # name realnet halfwidth viasAllowed kind(0 net,1 fanout) terminals(list of list of rects)
C5=(6.9,19.8,7.6,21.2,1); CV=(6.9,23.7,7.6,23.8,1)
T=lambda r,n:[term(pad(r,n))]
out.append(("5V","5V",.4,0,0,[[C5],T("C1",1),T("C11",2),T("C9",1)]))
out.append(("5Vu","5V",.3,0,0,[T("C1",1)+T("C11",2)+T("C9",1),T("U1",4),T("C2",1),T("C5",1),T("J4",4),T("C6",1),T("J4",2)]))
out.append(("5Vb","5V",.25,1,0,[T("C1",1)+T("C11",2)+T("C9",1)+[C5],T("C3",1),T("C4",1),T("J8",2)]))
out.append(("VTX","VTX",.3,0,0,[[CV],T("C7",1),T("C8",1),T("J5",1)]))
out.append(("STEER_A","STEER_A",.3,0,0,[T("U1",5),T("C12",2),T("J2",4)]))
out.append(("STEER_B","STEER_B",.3,0,0,[T("U1",8),T("C12",1),T("J2",5)]))
for n in nets:
    if n in("GND","5V","VTX","STEER_A","STEER_B"):continue
    out.append((n,n,.125,1,0,[[term(p)] for p in P if p["net"]==n]))
for p in P:
    if p["net"]=="GND" and not p["th"] and p["ref"]!="U1" and not p["bot"]:
        hw=.125 if p["ref"] in("J1","J5") and p["num"]!="MP" else .2
        out.append((f"g_{p['ref']}_{p['num']}_{p['y0']:.0f}","GND",hw,1,1,[[term(p)]]))
for ref,num,k in (("C1",2,2),("C11",1,1),("C9",2,1),("C6",2,1),("C5",2,1)):
    for i in range(k): out.append((f"x_{ref}_{i}","GND",.25 if ref=="C1" else .2,1,1,[T(ref,num)]))
V=[(13.8,12.4),(15.2,12.4),(13.8,13.6),(15.2,13.6)]
with open("problem.txt","w") as f:
    print(len(nets),*nets,file=f); print(len(R),file=f)
    for r in R: print(*r,file=f)
    print(len(V),file=f)
    for v in V: print(*v,G,file=f)
    print(len(out),file=f)
    for n,r,h,v,k,t in out:
        print(n,nid[r],h,v,k,len(t),file=f)
        for g in t:
            print(len(g),*[x for q in g for x in q],file=f)
print(len(out),"nets")

subprocess.run(["clang++", "-std=c++17", "-O3", "-w", os.path.join(HERE, "router.cpp"), "-o", "router"], check=True)
log = subprocess.run(["./router", "150"], check=True, capture_output=True, text=True).stderr.splitlines()
print(log[-1])
if " bad 0:" not in log[-1]:
    raise SystemExit("not routed: nets still conflict (last line above)")

# ---- the result: tracks, vias, stitching
old=json.load(open(os.path.join(HERE,"route.json"))); old=old.get("result",old)
M=1/0.0254
L=[];V=[]
def rect(x0,y0,x1,y1,net): 
    p=[(x0,y0),(x1,y0),(x1,y1),(x0,y1),(x0,y0)]; return poly(p,net)
def poly(p,net):
    a=[p[0][0]*M,-p[0][1]*M,"L"]
    for x,y in p[1:]: a+=[x*M,-y*M]
    return dict(net=net,layer=1,poly=a)
for l in open("out.txt"):
    t=l.split()
    if t[0]=="V": V.append(dict(net=t[2],x=int(t[3])/10,y=int(t[4])/10,d=.6,drill=.3,src=t[1])); continue
    q=list(map(int,t[4:])); pts=[tuple(q[i:i+3]) for i in range(0,len(q),3)]
    i=0
    while i<len(pts)-1:
        if pts[i+1][0]!=pts[i][0]: i+=1; continue
        d=(pts[i+1][1]-pts[i][1],pts[i+1][2]-pts[i][2]); j=i+1
        while j<len(pts)-1 and pts[j+1][0]==pts[j][0] and (pts[j+1][1]-pts[j][1],pts[j+1][2]-pts[j][2])==d: j+=1
        L.append(dict(net=t[2],layer=pts[i][0]+1,x1=pts[i][1]/10,y1=pts[i][2]/10,x2=pts[j][1]/10,y2=pts[j][2]/10,w=float(t[3]))); i=j
for x in (13.8,15.2):
    for y in (12.4,13.6): V.append(dict(net="GND",x=x,y=y,d=.6,drill=.3))
L.append(dict(net="GND",layer=1,x1=15.6,y1=12.6,x2=18.6,y2=12.6,w=.6))
# each track end inside a pad goes on to the pad's centre: EasyEDA counts only that as connected
J=json
seen=set(); PP=J.load(open("pads.json"))
for t in list(L):
    for x,y in ((t["x1"],t["y1"]),(t["x2"],t["y2"])):
        for p in PP:
            if p["net"]!=t["net"] or p["ref"] in("MH1","MH2"): continue
            if not(p["th"] or (p["bot"] and t["layer"]==2) or (not p["bot"] and t["layer"]==1)): continue
            if p["x0"]<=x<=p["x1"] and p["y0"]<=y<=p["y1"]:
                cx,cy=round((p["x0"]+p["x1"])/2,4),round((p["y0"]+p["y1"])/2,4)
                k=(x,y,cx,cy,t["layer"])
                if math.hypot(cx-x,cy-y)>.01 and k not in seen:
                    seen.add(k); L.append(dict(net=t["net"],layer=t["layer"],x1=x,y1=y,x2=cx,y2=cy,w=min(t["w"],round(min(p["x1"]-p["x0"],p["y1"]-p["y0"]),3))))
# stitching: GND vias in free spots, both layers clear
J=json
P=J.load(open("pads.json"))
def segd(x,y,t):
    dx,dy=t["x2"]-t["x1"],t["y2"]-t["y1"]; q=dx*dx+dy*dy
    u=0 if q==0 else max(0,min(1,((x-t["x1"])*dx+(y-t["y1"])*dy)/q))
    return math.hypot(x-t["x1"]-u*dx,y-t["y1"]-u*dy)-t["w"]/2
def octd(x,y,a,b): 
    dx,dy=abs(x-a),abs(y-b); return max(dx,dy,(dx+dy)/2**.5)
def free(x,y):
    if not(.8<=x<=31.2 and .8<=y<=39.2) or octd(x,y,2.28,29.71)<3.05 or octd(x,y,8.71,7.68)<3.05: return False
    if min(x,32-x)+min(y,40-y)<2.6: return False
    for p in P:
        if p["ref"] in("MH1","MH2"): continue
        d=math.hypot(max(p["x0"]-x,x-p["x1"],0),max(p["y0"]-y,y-p["y1"],0))
        if d<.5: return False
    for a,b,c,d in ((6.19,19.35,7.7,21.65),(6.19,23.35,7.7,24.15)):
        if math.hypot(max(a-x,x-c,0),max(b-y,y-d,0))<.5: return False
    for t in L:
        if t["net"]!="GND" and segd(x,y,t)<.5: return False
    for v in V:
        if math.hypot(v["x"]-x,v["y"]-y)<(3.0 if v["net"]=="GND" else .8): return False
    return True
n0=len(V)
for j in range(8,393,3):
    for i in range(8,313,3):
        if free(i/10,j/10): V.append(dict(net="GND",x=i/10,y=j/10,d=.6,drill=.3))
print("stitching vias",len(V)-n0)
fills=[rect(6.19,19.35,7.7,21.65,"5V"),rect(6.19,23.35,7.7,24.15,"VTX"),
 poly([(13.57,9.4),(15.43,9.4),(15.43,11.7),(15.9,11.7),(15.9,14.3),(13.1,14.3),(13.1,11.7),(13.57,11.7),(13.57,9.4)],"GND")]
json.dump(dict(lines=L,vias=V,fills=fills,comps=old["comps"]),open(os.path.join(HERE,"route.json"),"w"))
b=collections.Counter()
for t in L:
    if t["layer"]==2: b[t["net"]]+=math.hypot(t["x1"]-t["x2"],t["y1"]-t["y2"])
print(len(L),"tracks",len(V),"vias; bottom mm:",round(sum(b.values()),1),{k:round(v,1) for k,v in b.most_common()})
