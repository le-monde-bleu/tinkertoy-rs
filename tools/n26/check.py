"""Replay the complete prior suite and N26's paired Edge evidence."""

import sys, gzip, re, json, io, subprocess as sp
from pathlib import Path as P
from edge import delayed

assert __debug__
# Reuse the existing checks with isolated output and the pinned N25 baseline.
s = P("tools/n25/check.py").read_text().split('if __name__ == "__main__":')[0]
s = (
    s.replace("tools/n25/prepare.py", "tools/n26/prepare.py")
    .replace("target/n25run", "target/n26run")
    .replace("audit25", "audit26")
)
s = s.replace('root / "n24"', 'root / "n25"').replace(
    "open-assembly/n24/manifest", "open-assembly/n25/manifest"
)
s = s.replace(
    "ed21a8281f0ca8b8f3a095e47550387164c2c6be",
    "780de0162e1f33b23951d9162620cd6756fdc580",
)
s = s.replace("PASS N24 inputs", "PASS N25 inputs").replace(
    "assert sum(runs.values()) == 238",
    'runs["closed"]=3\n    assert sum(runs.values()) == 241',
)
exec(compile(s, "N25 regression", "exec"))
from history import details
from fallback import describe


def host():
    privacy = get(out / "privacy.json")
    assert {k: v[:2] for k, v in privacy.items()} == {
        "owned": [0, None],
        "submit": [101, "E0599"],
        "private": [101, "E0616"],
        "borrow": [101, "E0515"],
    }
    log = get(out / "histories.json")
    for mode in ["host", "miri"]:
        lines = log[mode]
        n = 4 if mode == "host" else 3
        assert lines[-1].startswith(f"test result: ok. {n} passed; 0 failed;")
        assert lines[:-1] == (["test exhaustion ... ok"] if mode == "host" else []) + [
            "test histories ... prefixes=41",
            "ok",
            "test retry_and_interleave ... ok",
            "test revoked_writer ... ok",
        ]


def historical():
    folder = out / "history"
    ia = get(folder / "ia32.json")
    assert ia["n25"] == ia["n26"]
    for label in ("n25", "n26", "closed"):
        assert ia[label] == describe(
            gzip.decompress((folder / f"{label}-ia32.elf.gz").read_bytes())
        )
        ir = gzip.decompress((folder / f"{label}-ia32.ll.gz").read_bytes())
        assert not re.search(rb"define .*?(?:5serve17|4pair17)", ir)
    h = get(folder / "history.json")
    rows = {}
    for name in ["direct", "block", "ungrouped", "n25", "n26", "closed"]:
        data = gzip.decompress((folder / (name + ".elf.gz")).read_bytes())
        assert details(data) == h[name]
        ir = gzip.decompress((folder / (name + ".ll.gz")).read_bytes())
        copies = list(
            map(int, re.findall(rb"call void @llvm.memcpy.*?i32 (\d+), i1", ir))
        )
        assert copies == ([12, 10, 3] * 2 if name == "block" else [])
        assert not re.search(rb"define .*?(?:5serve17|4pair17)", ir)
        rows[name] = dict(
            frame=h[name]["prologue"][2], run=h[name]["run"], copies=copies
        )
    for archived, replica in [("F", "direct"), ("fallback", "block")]:
        assert h[archived]["sections"] == h[replica]["sections"]
        assert h[archived]["run"] == h[replica]["run"]
    assert h["fallback"]["run"] - h["F"]["run"] == 96
    assert h["direct"] == h["ungrouped"] and h["n25"] == h["n26"]
    emit("constructor.json", rows)
    print("PASS historical constructor controls and same-path ARM and IA-32 fallback")


def replay(a, row):
    # Check the complete original wire oracle including the interrupt frame.
    cfg = dict(
        clients=1 if "one-client" in row["features"] else 2,
        scheduler="coop" if "cooperative" in row["features"] else "preempt",
    )
    verify.run5.check(None, "edge", cfg, a, row["base"], row["frames"])
    delayed(None, row["delayed"])
    normal = []
    for f in row["frames"]:
        tx = bytes.fromhex(f["tx"])
        rx = bytes.fromhex(f["rx"])
        if tx[0] == 7 and len(rx) == 8 and rx[3] >= 80:
            rx = rx[:4]
        if tx[0] == 9 and len(rx) == 32:
            words = [rx[i : i + 4] for i in range(0, 32, 4)]
            first = int(cfg["scheduler"] == "coop")
            rx = b"".join(
                v for j, v in enumerate(words) if j - first not in [1, 2, 5, 6]
            )
        normal.append([f["path"], f["tx"], rx.hex()])
    return normal


def edge_tests():
    pairs = {}
    for a in ["arm", "ia32"]:
        cut = get(out / ("prune-" + a + ".json"))
        for mode, other, n in [("queue", "close", 16), ("close", "queue", 8)]:
            assert len(cut[mode]["probes"]) == n
            assert cut[mode]["positive"][".text"] != cut[other]["probes"]["12"][".text"]
        for i in range(16):
            name = f"edge-{i}.json"
            flags = [
                x
                for x, b in [
                    ("cooperative", i < 8),
                    ("external", i & 1),
                    ("one-client", not i & 4),
                    ("shift", i & 2),
                ]
                if b
            ]
            data = {}
            for mode in ["queue", "close"]:
                f = out / (mode + "-" + a) / name
                r = get(f)
                assert r["features"] == flags + (
                    ["closed-session"] if mode == "close" else []
                )
                if mode == "close" and "shift" in flags:
                    assert (
                        r["diagnostic"]
                        == "error: closed sessions have no notification queue"
                        and "sizes" not in r
                    )
                    continue
                assert r["no_heap"] and not r["diagnostic"] and len(r["delayed"]) == 18
                elf = gzip.decompress(f.with_suffix(".elf.gz").read_bytes())
                obj = audit.check_symbols(elf, a, "edge")
                assert (
                    obj["elf"] == r["sha256"]
                    and obj["loaded"] == cut[mode]["probes"][str(i)]
                )
                assert r["sections"] == {k: v[2] for k, v in obj["loaded"].items()}
                if a == "arm":
                    assert r["base"] == obj["loaded"][".stacks"][0] + 16
                    assert r["sizes"][:2] == [
                        sum(
                            r["sections"].get(k, 0)
                            for k in [".vectors", ".text", ".rodata", ".data"]
                        ),
                        r["sections"][".data"] + r["sections"][".bss"],
                    ]
                else:
                    e = audit.board.ELFFile(io.BytesIO(elf))
                    (stack,) = [
                        s["st_value"]
                        for s in e.get_section_by_name(".symtab").iter_symbols()
                        if "6STACKS" in s.name
                    ]
                    assert stack == r["base"]
                    seg = [x for x in e.iter_segments() if x["p_type"] == "PT_LOAD"]
                    assert r["sizes"][:2] == [
                        sum(x[key] for x in seg) for key in ["p_filesz", "p_memsz"]
                    ]
                data[mode] = (r, replay(a, r))
            q, normal = data["queue"]
            assert q["sizes"] == get(old / a / name)["sizes"]
            if "shift" in flags:
                continue
            c, light = data["close"]
            assert normal == light and q["delayed"] == c["delayed"]
            row = dict(
                features=flags,
                commands=len(normal) + 18,
                **verify.pair(q["sizes"], c["sizes"]),
            )
            if a == "arm":
                peaks = []
                for mode in ["queue", "close"]:
                    path = out / "alarm" / f"{mode}-{i}.json"
                    x = get(path)
                    assert x["meta"]["sha256"] == data[mode][0]["sha256"]
                    verify.play(path.with_suffix(".gz"), x)
                    peaks.append([x["active"][k] for k in ["kernel", "user", "joint"]])
                row["active"] = verify.pair(*peaks)
            pairs[a + "/" + str(i)] = row
    assert len(pairs) == 16
    emit("edge.json", pairs)
    print(
        "PASS 16 Edge pairs, 16 conflicts, 48 pruning probes, 4 controls and 16 ARM traces"
    )


if __name__ == "__main__":
    original()
    host()
    historical()
    edge_tests()
    audit.proof()
    audit.symbols()
    pipeline()
    sp.run([sys.executable, "-B", "target/n26run/verify.py", *sys.argv[1:]], check=True)
    compare()
    verify.manifest()
    assert get(out / "manifest.json")["base"] == base
    print("PASS N26 full replay")
