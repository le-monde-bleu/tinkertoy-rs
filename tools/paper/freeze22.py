"""Recreate R22 records from immutable git objects, without checking out branches."""
import argparse
import csv
import hashlib
import io
import json
import posixpath
import re
import subprocess as sp
import tarfile
import tomllib
from graphlib import TopologicalSorter
from pathlib import Path, PurePosixPath

from replay22 import PINS

OUT = Path("results/paper/r22")
R = "results/route-a-model"
P = "results/architecture-p7"
A = "results/2026-12-18-acceptance"
ROOTS = {"acceptance": A, "r21": R, "p7": P}
CPP = {
    "Architecture": "72dc2001db8a540cd04f89c7f0a62dc608892fac",
    "EmulationController": "f7c94e73fba1a6d77f8d99c85d038907e40dcb7d",
    "Execution": "22df9e9ab55ab9e7d325504b614452e038280908",
    "Kernel-Actuator": "e1cfe22e68e9c7d54e6a49e8f83f5c69641f318d",
    "Kernel-Gateway": "9fd3f730039201cdaec994689cd6cc39cce0e3c1",
    "Kernel-Moisture": "74094b9b6563e9ecf1314f5107fd6a575af22367",
    "MemoryAllocator": "c7d9655b248e3480f08ccb0663b1416501647118",
    "Runtime": "1317ef0c04262e49f733f6cdbb097547577c0ac1",
    "Scheduler": "aeda1941af4f819eed57540ed9b8c55486af6724",
    "TinkerLibrary": "c849f0b402e4015ecae6e7c0bfa1017c982d87ef",
}


def git(*args, data=None):
    return sp.check_output(["git", *args], input=data)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def snapshot(key):
    tree = git("ls-tree", "-rz", PINS[key])
    objects = {}
    for row in tree.split(b"\0")[:-1]:
        info, name = row.decode().split("\t", 1)
        if name.startswith(ROOTS[key] + "/") or not name.startswith("results/"):
            objects[name] = info.split()[2]
    buf = io.BytesIO(git("cat-file", "--batch", data="".join(
        oid + "\n" for oid in objects.values()).encode()))
    files = {}
    for name, oid in objects.items():
        head, kind, size = buf.readline().decode().split()
        assert head == oid and kind == "blob"
        files[name] = buf.read(int(size))
        assert buf.read(1) == b"\n"
    return files


def table(fields, rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(fields.split())
    writer.writerows(rows)
    return buf.getvalue()


def packages(key, files):
    entries = {}
    graph = {}
    for path in sorted(files):
        if PurePosixPath(path).name != "Cargo.toml":
            continue
        m = tomllib.loads(files[path].decode())
        if "package" in m:
            entries[path] = m
    names = {p: m["package"]["name"] for p, m in entries.items()}
    assert len(set(names.values())) == len(names)
    for path, m in entries.items():
        groups = []
        for kind in ("dependencies", "dev-dependencies", "build-dependencies"):
            group = []
            for spec in m.get(kind, {}).values():
                dep = posixpath.normpath(posixpath.join(
                    posixpath.dirname(path), spec["path"], "Cargo.toml"))
                group.append(names[dep] + ("?" if spec.get("optional") else ""))
            groups.append(" ".join(sorted(group)))
        graph[names[path]] = [x.rstrip("?") for x in groups[0].split()]
        yield [key, names[path], path, *groups]
    list(TopologicalSorter(graph).static_order())
    if key == "p7":
        closure = {"image-thermal"}
        for _ in graph:
            closure.update(d for x in list(closure) for d in graph[x])
        lock = tomllib.loads(files["systems/thermal/Cargo.lock"].decode())
        assert closure == {p["name"] for p in lock["package"]}
        assert len(closure) == 12 and "tinkertoy-rs" not in closure
    else:
        assert graph["demo-sampler"] == ["tinkertoy-rs"]


def modules(files):
    paths = re.findall(r'#\[path = "(.*?)"\]\s*pub mod (\w+);', files["src/lib.rs"].decode())
    graph = {}
    for rel, name in paths:
        code = files["src/" + rel].decode()
        deps = set(re.findall(r"crate::(\w+)", code))
        for block in re.findall(r"crate::\{(.*?)\n\};", code, re.S):
            deps.update(re.findall(r"^    (\w+)::", block, re.M))
        graph[name] = deps - {name}
        yield [name, rel, " ".join(sorted(graph[name]))]
    assert len(graph) == 19 and all(d <= graph.keys() for d in graph.values())
    list(TopologicalSorter(graph).static_order())


def metrics(snapshots):
    a, r, p = (snapshots[k] for k in ("acceptance", "r21", "p7"))
    for group, roles in json.loads(a[A + "/accept-apps/apps.json"]).items():
        for role, v in roles.items():
            image = A + "/accept-apps/" + v["variant"] + "-" + role + ".elf"
            assert sha(a[image]) == v["sha256"]
            yield ["acceptance", v["variant"], role, "arm", v["flash"], v["static_ram"],
                   v["kernel"], max(v["users"]), v["sha256"], image]
    for suite, index, count in [("platforms", "matrix", 20), ("model", "summary", 30)]:
        base = R + "/" + suite
        rows = list(csv.DictReader(r[base + "/" + index + ".csv"].decode().splitlines()))
        assert len(rows) == count
        for x in rows:
            name, arch = x["case"], x["arch"]
            if suite == "platforms":
                directory = f"{base}/{arch}/{name}"
                image = directory + "/monitor.elf"
                values = x["file_B"], x["static_or_loaded_B"], x["msp"], x["task_max"]
            else:
                directory = f"{base}/{name}/{arch}"
                image = directory + "/lifecycle.elf"
                values = x["flash_or_filesz"], x["static_ram_or_memsz"], x["msp"], x["psp"]
            assert sha(r[image]) == x["sha256"], image
            assert directory + "/system.toml" in r
            yield ["r21", suite, name, arch, *values, x["sha256"], image]
    for group, arch in [("thermal", "arm"), ("ia32", "ia32")]:
        base = P + "/client/" + group
        v = json.loads(p[base + "/record.json"])
        image = base + "/thermal.elf"
        assert sha(p[image]) == v["hashes"][0]
        fields = ("flash", "static", "msp", "psp_max") if arch == "arm" else ("file", "loaded")
        yield ["p7", "client", "thermal", arch, *(v["sizes"][k] for k in fields),
               *([] if arch == "arm" else ["", ""]), sha(p[image]), image]


def records():
    assert git("merge-base", PINS["r21"], PINS["p7"]).decode().strip() == PINS["common"]
    trees = {k: git("rev-parse", v + "^{tree}").decode().strip() for k, v in PINS.items()}
    snapshots = {k: snapshot(k) for k in ROOTS}
    yield "pins.json", json.dumps(dict(commits=PINS, trees=trees, cpp=CPP, results=ROOTS),
                                  indent=2, sort_keys=True) + "\n"
    yield "files.csv", table("version path bytes sha256", (
        [k, f, len(raw), sha(raw)] for k, files in snapshots.items()
        for f, raw in sorted(files.items())))
    yield "packages.csv", table("version package manifest normal dev build", (
        row for k in ("r21", "p7") for row in packages(k, snapshots[k])))
    yield "modules.csv", table("module file imports", modules(snapshots["r21"]))
    yield "metrics.csv", table("version suite case arch flash_or_filesz static_or_memsz msp psp_max sha256 image",
                               metrics(snapshots))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="initialize an empty baseline only")
    parser.add_argument("--cpp", type=Path, help="verify original Git archive tar inputs")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("assertions required")
    if args.cpp:
        for name, commit in CPP.items():
            with tarfile.open(args.cpp / (name + ".tar")) as archive:
                assert archive.pax_headers["comment"] == commit, name
        print("C++ archive revision headers:", len(CPP))
    outputs = dict(records())
    if args.write:
        OUT.mkdir(parents=True, exist_ok=True)
        if any((OUT / f).exists() for f in outputs):
            raise SystemExit("baseline exists, refusing to overwrite")
    for name, content in outputs.items():
        dest = OUT / name
        if args.write:
            dest.write_text(content, encoding="utf8", newline="\n")
        assert dest.read_text(encoding="utf8") == content, name
        print("PASS", name, len(content.splitlines()) - 1 if name.endswith(".csv") else sha(content.encode()))
