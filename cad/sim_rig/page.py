"""The scene as one page that works offline: sim_rig.html, from viewer.html and scene.py's build/web.*"""
import base64
import gzip
import os

HERE = os.path.dirname(os.path.abspath(__file__))
R = lambda *p: open(os.path.join(HERE, *p), "rb").read()
b64 = lambda b: base64.b64encode(b).decode("ascii")
z = lambda b: b64(gzip.compress(b, 9, mtime=0))
three = lambda f: z(R("..", "vendor", "three", f))
page = R("viewer.html").decode("utf-8")
for tag, text in (("CORE", three("three.core.min.js")), ("MAIN", three("three.module.min.js")), ("ORBIT", three("OrbitControls.js")),
                  ("HEAD", z(R("build", "web.json"))), ("GEO", z(R("build", "web.bin"))), ("TRACK", b64(R("data", "track.jpg")))):
    page = page.replace(f"/*{tag}*/", text, 1)
open(os.path.join(HERE, "sim_rig.html"), "w", encoding="utf-8").write(page)
print("sim_rig.html", round(len(page.encode()) / 1e6, 2), "MB")

# show.html: the same rig as a button-free show for phones, with one monitor only. Needs bun for the bundle.
import json
import subprocess
import tempfile

head, blob = json.loads(R("build", "web.json")), R("build", "web.bin")
head["meshes"] = [m for m in head["meshes"] if not m["group"].startswith("mon") or m["group"] in ("monbar", "mon" + head["monitor"])]
out = bytearray()
for m in head["meshes"]:
    for k, size in (("p", 2), ("q", 1), ("i", 4)):
        at, n = m[k]
        out += b"\0" * (-len(out) % 4)
        m[k] = [len(out), n]
        out += blob[at:at + n * size]
with tempfile.TemporaryDirectory() as tmp:
    lib = os.path.abspath(os.path.join(HERE, "..", "vendor", "three", "three.module.min.js"))
    src = R("show.js").decode("utf-8").replace('from "three"', f"from {json.dumps(lib)}")
    open(os.path.join(tmp, "show.js"), "w", encoding="utf-8").write(src)
    subprocess.run(["bun", "build", os.path.join(tmp, "show.js"), "--minify", "--outfile", os.path.join(tmp, "out.js")], check=True, stdout=subprocess.DEVNULL)
    js = open(os.path.join(tmp, "out.js"), encoding="utf-8").read().replace("</script", "<\\/script")
page = R("show.html").decode("utf-8")
for tag, text in (("HEAD", z(json.dumps(head).encode())), ("GEO", z(bytes(out))), ("SHOW", js)):
    page = page.replace(f"/*{tag}*/", text, 1)
os.makedirs(os.path.join(HERE, "h5"), exist_ok=True)
open(os.path.join(HERE, "h5", "index.html"), "w", encoding="utf-8").write(page)
print("h5/index.html", round(len(page.encode()) / 1e6, 2), "MB")
