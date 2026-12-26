"""After independent review of the full traces, install only the compared bindings."""

import sys

assert __debug__
from pathlib import Path as P
import json, hashlib, shutil

b = P(".")
r = P("results/open-assembly")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


rows = []
files = {}
for a in ["arm", "ia32"]:
    name = a + "-review.json"
    f = b / "target/n21" / ("kit-" + a) / "target/candidate" / name
    prev, new = [json.loads(p.read_bytes()) for p in [r / "n20/review" / name, f]]
    assert (
        prev["history"] == new["history"]
        and prev["binding"] == new["binding"]
        and new["exit"] == 0
    )
    if a == "arm":
        assert (
            prev["switches"] == new["switches"] and new["meta"]["sha256"] == new["sha"]
        )
    else:
        words = lambda v: [
            (x["byte"], [(y["slot"], y["eax"]) for y in x["frames"]])
            for x in v["ia32_frames"]
        ]
        assert words(prev) == words(new)
    t, k, scope, edge, *d = new["report"].split()
    assert prev["report"].split()[3:] == [edge, *d] and all("keep:" in i for i in d)
    assert sha(f"{edge} {t} {scope}".encode()) == k
    print(a, prev["sizes"], new["sizes"], k[:12], len(new["history"]), d)
    receipt = (
        f"{k}\n{edge}\nfull-elf {new['sha']}\nreview {sha(f.read_bytes())}\n".encode()
    )
    rows.append(f"{t} {k} {sha(receipt)}\n")
    files[P("host/contract-check/review") / (t + ".txt")] = receipt
    files[r / "n21/review" / name] = f.read_bytes()
files[P("host/contract-check/open.tsv")] = "".join(rows).encode()

if "--install" in sys.argv:
    for p, data in files.items():
        p.write_bytes(data)
