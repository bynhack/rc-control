"""Fetches the approved CC0 assets of Poly Haven: models as 1k .blend with textures, materials as 2k jpg."""
import json,sys,os,hashlib,urllib.request
from concurrent.futures import ThreadPoolExecutor
M = """fir_sapling_medium pine_sapling_small tree_small_02 island_tree_02 grass_medium_01 grass_bermuda_01 shrub_03 shrub_04 fern_02 moss_01 rock_moss_set_01 namaqualand_boulder_05
rock_07 stone_01 tree_stump_01 potted_plant_01 potted_plant_02 potted_plant_04 bench_vice_01 metal_tool_chest metal_toolbox tool_cart combination_wrench adjustable_wrench
cross_pein_hammer screwdriver flathead_screwdriver pliers tongue_groove_pliers pipe_wrench ratchet_wrench Drill_01 retro_multimeter lubricant_spray spray_paint_bottles_02
measuring_tape_01 cardboard_box_01 metal_stool_01 metal_stool_02 old_tyre wine_bottles_01 korean_fire_extinguisher_01 plastic_crate_02 street_lamp_01""".split()
T = """asphalt_track clean_asphalt concrete_wall_008 concrete_wall_006 hangar_concrete_floor concrete_floor_worn_001 leafy_grass forest_ground_04 rock_face_03 pine_bark sakura_bark
bark_brown_02 plywood fabric_leather_02 metal_plate_02 rubber_tiles""".split()
root=os.path.abspath(sys.argv[1])
def op(u): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"asset-fetch"}),timeout=60)
jobs=[]
def meta(a):
    n,k=a; d=json.load(op("https://api.polyhaven.com/files/"+n)); o=[]
    if k=="M":
        b=d["blend"]["1k"]["blend"]; o.append((b,f"models/{n}/{n}.blend"))
        for p,i in b.get("include",{}).items(): o.append((i,f"models/{n}/{p}"))
    else:
        for m in ("Diffuse","nor_gl","Rough","Displacement"):
            f=d.get(m,{}).get("2k",{}).get("jpg")
            if f: o.append((f,f"textures/{n}/{m}.jpg"))
    return o
def dl(j):
    f,p=j; q=os.path.normpath(os.path.join(root,p))
    if not q.startswith(root+os.sep) or not f["url"].startswith("https://dl.polyhaven.org/"): return p+" REFUSED "+f["url"]
    if os.path.exists(q) and os.path.getsize(q)==f["size"]: return ""
    os.makedirs(os.path.dirname(q),exist_ok=True)
    for t in range(3):
        try:
            b=op(f["url"]).read()
            if hashlib.md5(b).hexdigest()==f["md5"]: open(q,"wb").write(b); return ""
            e="md5"
        except Exception as x: e=str(x)
    return p+" "+e
with ThreadPoolExecutor(8) as ex:
    for o in ex.map(meta,[(m,"M") for m in M]+[(t,"T") for t in T]): jobs+=o
    bad=[r for r in ex.map(dl,jobs) if r]
print(len(jobs),"files,",round(sum(j[0]["size"] for j in jobs)/1e6),"MB; failed:",bad)
