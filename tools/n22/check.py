"""Read-only by default. Check actual linked images, post-LTO IR and independent perturbations."""

import sys, io, re, json, hashlib, gzip, subprocess as sp, collections
from pathlib import Path as P
from exclude import modules, unit
from matrix import selected
from boot import board

assert __debug__
base = "83ddeb829e265b6dd4a7ca15ca0c95c09c734ac4"
root = P("results/open-assembly")
out = root / "n22"
old = root / "n21"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def save(f, obj):
    p = out / f
    if "--record" in sys.argv:
        p.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", newline="\n")
    assert read(p) == obj, p


def pair(a, b):
    assert len(a) == len(b)
    return dict(
        before=a,
        after=b,
        delta=[
            y - x if type(x) == int and type(y) == int else None for x, y in zip(a, b)
        ],
    )


def check_symbols(data, a, r):
    e = board.ELFFile(io.BytesIO(data))
    names = {n.name for n in e.get_section_by_name(".symtab").iter_symbols()}
    arm = {"boot", "handle", "switch", "reset"}
    pc = {"setup", "route", "_start", "vectors"}
    yes, no = (arm, pc) if a == "arm" else (pc, arm)
    assert yes <= names and not no & names, (a, r, yes - names, no & names)
    assert not any(
        re.search(r"__(?:rust|rg|rdl)_(?:realloc|dealloc|alloc)", n) for n in names
    )
    multi = any("worker" in n for n in names)
    assert multi == (r in ["gateway", "lifecycle"]), (a, r, multi)
    allocated = {
        s.name: [s["sh_addr"], s["sh_flags"], s.data_size, sha(s.data())]
        for s in e.iter_sections()
        if s["sh_flags"] & 2
    }
    return dict(
        worker=multi,
        helpers=sorted(names & {"bcmp", "memcpy", "memset", "memmove"}),
        loaded=allocated,
        elf=sha(data),
    )


def machine(v, a, r):
    name = f"{v}-{a}-{r}"

    def unpack(s):
        return gzip.decompress((out / "ir" / (name + s + ".gz")).read_bytes())

    obj = check_symbols(unpack(".elf"), a, r)
    item = read(next((root / ("n" + v) / ("defaults-" + a)).glob(r + "-*.json")))
    assert item["sha256"] == obj["elf"]
    ir = unpack(".ll").decode()
    if a == "arm":
        rx = "load volatile i32, ptr inttoptr (i32 1073795072 " in ir
        enable = "i32 -536813312 to ptr" in ir
        timer = "i32 -536813552 to ptr" in ir
    else:
        rx = '"in al,dx"' in ir
        enable = "i16 1017," in ir
        timer = "i16 67," in ir
        assert timer == ("i16 64," in ir)
    if v == "22":
        assert rx == enable == (r not in ("pipeline", "lifecycle")), (name, rx, enable)
        assert timer == (r in ("monitor", "sampler")), name
        assert ("Parents" in ir) == (
            r in ("monitor", "actuator", "thermal", "edge")
        ), name
        assert (
            ("CheckedBook" in ir) == ("CheckedReady" in ir) == (r == "lifecycle")
        ), name
        assert "bcmp" not in obj["helpers"]
    else:
        assert enable and rx == (r != "lifecycle")
        if a == "ia32":
            assert timer and len(obj["helpers"]) == 4
    obj.update(
        timer=timer,
        rx=rx,
        enable=enable,
        worker_ir="worker" in ir,
        parents_ir="Parents" in ir,
    )
    return obj


def marks(a, r, alt=False):
    d = out / "markers" / a
    idx = read(d / "sites.json")["sites"]
    raw = gzip.decompress((d / (r + ("-alt" if alt else "") + ".ll.gz")).read_bytes())
    keys = sorted(set(k.decode() for k in re.findall(rb"\bi32 (722\d{6})\b", raw)))
    paths = sorted({idx[k].split(":")[0] for k in keys})
    assert "apps/" + r + "/src/lib.rs" in paths and "assembly/" + a + ".rs" in paths
    assert "assembly/" + ("arm" if a == "ia32" else "ia32") + ".rs" not in paths
    assert not any(f.startswith("apps/") and f.split("/")[1] != r for f in paths)
    selected = sorted({unit(p) for p in paths if p.startswith(("src/", "components/"))})
    if not alt:
        assert set(selected) == modules(r, a), (a, r, selected, modules(r, a))
    elif r == "pipeline":
        assert (
            not set(selected) & {"fifo", "fixed", "pool", "scan", "table"}
            and "scheduler" in selected
        )
    elif r in ("sampler", "edge"):
        assert "systems/staging/src/lib.rs" in paths
    elif r == "lifecycle":
        assert "bounded" in selected and "guards" in selected
    elif r == "actuator":
        assert "events" not in selected
    return dict(selected=selected, paths=paths, sites=keys)


def proof():
    table = {}
    for a in ["arm", "ia32"]:
        d = out / "markers" / a
        counts = collections.Counter(
            x.split(":")[0]
            for x in read(d / "sites.json")["sites"].values()
            if x.startswith(("src/", "components/"))
        )
        for (
            r
        ) in "pipeline lifecycle sampler edge actuator monitor gateway thermal".split():
            before, after = [machine(v, a, r) for v in ["21", "22"]]
            witness = read(d / (r + ".json"))
            assert witness["original"] == witness["rebuilt"] == after["loaded"], (a, r)
            assert witness["perturbed"] == {
                p: n for p, n in counts.items() if unit(p) not in modules(r, a)
            }
            record = dict(
                before=before,
                after=after,
                perturbed=sum(witness["perturbed"].values()),
                positive=marks(a, r),
            )
            if r != "thermal":
                record["alternative"] = marks(a, r, True)
            table[a + "/" + r] = record
    for role in ("actuator", "monitor"):
        moved = read(out / "ir" / ("21-ia32-" + role + ".lines.json"))
        assert [row[1:] for row in moved] == [[185, 187], [240, 252]]
    assert not list((out / "ir").glob("22-*.lines.json"))
    save("audit.json", table)
    print("PASS 16 exact load-image exclusion probes and 30 instrumented controls")


def symbols():
    records = {}
    for a in ["arm", "ia32"]:
        for f, d in [(a, "final22-"), ("recipes-" + a, "recipes22-")]:
            for p in (out / f).glob("*.json"):
                row = read(p)
                if not row.get("no_heap"):
                    continue
                k = f + "/" + p.stem
                if "--record" in sys.argv:
                    data = (P("target") / (d + a) / (p.stem + ".elf")).read_bytes()
                    x = check_symbols(data, a, row["role"])
                    assert row["sha256"] == x["elf"], k
                    records[k] = x
                else:
                    records[k] = row["sha256"]
    assert len(records) == 334, len(records)
    if "--record" in sys.argv:
        save("symbols.json", records)
    else:
        assert records == {k: v["elf"] for k, v in read(out / "symbols.json").items()}
    per_image = read(out / "symbols.json")
    for a in ["arm", "ia32"]:
        sample = read(out / "markers" / a / "sites.json")
        universe = {
            site.split(":")[0]
            for site in sample["sites"].values()
            if site.startswith(("src/", "components/"))
        }
        probes = read(out / ("exclusion-" + a + ".json"))
        expected = {p.split("/")[1] for p in per_image if p.startswith(a + "/")}
        assert len(probes) == 111 and probes.keys() == expected
        for k, test in probes.items():
            rec = read(out / a / (k + ".json"))
            includes = selected(a, rec["role"], rec["features"])
            assert test["excluded"] == sorted(
                p for p in universe if unit(p) not in includes
            ), k
            assert test["loaded"] == per_image[a + "/" + k]["loaded"], k
    print("PASS 334 application and recipe ELF receipts, 222 exclusion rebuilds")


def compare():
    manifest = read(old / "manifest.json")
    assert (
        json.loads(
            sp.check_output(
                ["git", "show", base + ":results/open-assembly/n21/manifest.json"]
            )
        )
        == manifest
    )
    for f, h in manifest["files"].items():
        data = P(f).read_bytes()
        assert (
            sha(data if f.startswith("results/") else data.replace(b"\r\n", b"\n")) == h
        ), f
    for k in ["comparison", "applications", "station-comparison", "defaults"]:
        before = read(old / (k + ".json"))
        after = read(
            out / ("since-n20" + ("" if k == "comparison" else "-" + k) + ".json")
        )
        assert before.keys() == after.keys()
        rows = {}
        for name, x in after.items():
            y = before[name]
            rec = pair(y["after"], x["after"])
            if "activity" in x:
                rec["activity"] = pair(y["activity"]["after"], x["activity"]["after"])
            rows[name] = rec
        save(k + ".json", rows)
        print(
            k,
            len(rows),
            collections.Counter(
                (v["delta"][0] > 0) - (v["delta"][0] < 0) for v in rows.values()
            ),
        )
    prior, now = read(old / "scope.json"), read(out / "since-n20-scope.json")
    scopes = {}
    for k in ("framework", "extended", "foundation"):
        scopes[k] = dict(before=prior[k]["after"], after=now[k]["after"])
    scopes["changed"] = [
        k for k, v in now["sources"].items() if prior["sources"].get(k) != v
    ]
    save("scope.json", scopes)
    assert (
        len(scopes["changed"]) == 6 and prior["sources"].keys() == now["sources"].keys()
    )
    print("PASS frozen N21, metrics and resource tables")


if __name__ == "__main__":
    sp.run([sys.executable, "-B", "tools/n22/prepare.py"], check=True)
    proof()
    symbols()
    sp.run([sys.executable, "-B", "target/n22run/verify.py", *sys.argv[1:]], check=True)
    compare()
    if "--record" in sys.argv:
        sp.run(
            [
                sys.executable,
                "-B",
                "-c",
                "import sys;sys.path.insert(0,'target/n22run');import verify;verify.manifest()",
                "--record",
            ],
            check=True,
        )
