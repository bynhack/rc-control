"""KiCad 10 board -> KiCad 9 syntax for the nets (numbered net table), for importers that do not read v10 yet."""
import re, sys
src, dst = sys.argv[1], sys.argv[2]
L = open(src).read().split("\n")
names = sorted({m.group(1) for l in L for m in [re.match(r'^\t+\(net "(.*)"\)$', l)] if m} - {""})
num = {n: i + 1 for i, n in enumerate(names)}
out, top, done = [], None, False
for l in L:
    m = re.match(r'^\t\((\w+)', l)
    if m:
        top = m.group(1)
        if top == "footprint" and not done:
            out.append('\t(net 0 "")')
            out += [f'\t(net {i} "{n}")' for n, i in num.items()]
            done = True
    m = re.match(r'^(\t+)\(net "(.*)"\)$', l)
    if m:
        ind, n = m.groups()
        i = num.get(n, 0)
        if top == "footprint":
            out.append(f'{ind}(net {i} "{n}")')
        elif top == "zone":
            out += [f'{ind}(net {i})', f'{ind}(net_name "{n}")']
        else:
            out.append(f'{ind}(net {i})')
        continue
    l = l.replace("(version 20260206)", "(version 20241229)").replace('(generator_version "10.0")', '(generator_version "9.0")')
    out.append(l)
open(dst, "w").write("\n".join(out))
print(len(names), "nets; table inserted:", done)
