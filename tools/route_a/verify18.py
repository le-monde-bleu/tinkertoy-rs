"""Verify archived R18 images, traces, capacity and negative controls."""

import csv, json, hashlib
from attribute18 import OUT, TABLE, VARIANTS, exercise, stale, report
from stage import PRIOR, R17, R18, R19, R20, R21
from verify16 import Replay
from measure import ELFFile


def rows(path):
    return list(csv.DictReader(path.read_text().splitlines()))


def fifo_image(path):
    # Rust symbol hashes can change when the crate gains a generic impl.
    # Compare every load and all sections other than the symbol name table.
    with path.open("rb") as f:
        elf = ELFFile(f)
        return (
            elf.header["e_entry"],
            [
                (s.header, s.data())
                for s in elf.iter_segments()
                if s["p_type"] == "PT_LOAD"
            ],
            [
                (s.name, s.header, s.data())
                for s in elf.iter_sections()
                if s.name != ".strtab"
            ],
        )


def inspect(path, digest):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    with path.open("rb") as f:
        elf = ELFFile(f)
        names = {s.name for s in elf.get_section_by_name(".symtab").iter_symbols()}
        assert not names.intersection(
            [
                "malloc",
                "_malloc_r",
                "__rust_alloc",
                "__rg_alloc",
                "_Znwj",
                "_Znaj",
                "calloc",
                "realloc",
            ]
        )
        return [
            sum(
                s.data_size
                for s in elf.iter_sections()
                if s["sh_flags"] & 2 and (s.name == ".bss") == ram
            )
            for ram in [False, True]
        ]


def main():
    if not __debug__:
        raise RuntimeError("assertions required")
    assert [r["exit"] for r in rows(OUT.parent / "attribution-run.csv")] == ["0"] * 3
    sdk = OUT.parent / "sdk"
    assert [r["exit"] for r in rows(OUT.parent / "repeat-run.csv")] == ["0"]
    repeats = rows(sdk / "repeat18.csv")
    assert len(repeats) == 3
    for i, r in enumerate(repeats):
        assert r["build"] == f"repeat18-{i}"
        root = sdk / r["build"]
        m = report(root / "gateway.elf")
        assert m["sha256"] == r["sha256"]
        assert [m["flash"], m["static_ram"], m["kernel"], *m["users"]] == [
            int(r[k]) for k in ("flash", "static_ram", "msp")
        ] + list(map(int, r["users"].split()))
        assert json.loads((root / "gateway.json").read_bytes()) == json.loads(
            (sdk / "sdk-package/gateway.json").read_bytes()
        )
    with (sdk / "package-delta.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["task", "flash", "static_ram", "msp", "max_task"])
        for a, b in zip(
            rows(
                (
                    PRIOR
                    if OUT.parent == R21
                    else R19 if OUT.parent == R20 else R18 if OUT.parent == R19 else R17
                )
                / "sdk/images.csv"
            ),
            rows(sdk / "images.csv"),
            strict=True,
        ):
            assert (a["build"], a["task"]) == (b["build"], b["task"])
            if a["build"] == "sdk-package":
                w.writerow(
                    [
                        a["task"],
                        *[
                            int(b[k]) - int(a[k])
                            for k in ("flash", "static_ram", "msp")
                        ],
                        max(map(int, b["users"].split()))
                        - max(map(int, a["users"].split())),
                    ]
                )
    history = rows(OUT / "history.csv")
    assert len(history) == 18 and {
        (r["queue"], r["protocol"], r["version"]) for r in history
    } == {(*k, v) for k in TABLE for v in ("manual", "dynamic", "checked")}
    assert all(
        (r["words"], r["serials"], r["differences"]) == ("262144", "65535", "0")
        for r in history
    )
    costs = rows(OUT / "cost.csv")
    keys = [
        (*k, v)
        for k in TABLE
        for v in ("endpoint", "table", *VARIANTS)
        if v != "early" or k[1] != "Tagged"
    ]
    diffs = []
    for (q, p, v), r in zip(keys, costs, strict=True):
        assert [q, p, v] == [r[x] for x in ("queue", "protocol", "version")]
        root = OUT / f"{q}-{p}-{v}"
        image = root / "monitor.elf"
        inspect(image, r["sha256"])
        s = report(image)
        fields = "flash static_ram msp task".split()
        cost = [int(r[k]) for k in fields]
        assert cost == [s["flash"], s["static_ram"], s["kernel"], s["users"][0]]
        assert 0 < cost[2] < 2048 and 0 < cost[3] < 1024 and int(r["build_us"]) > 0
        log = json.loads((root / "frames.json").read_bytes())
        peer = Replay(log)
        assert log == (stale(peer) if v == "early" else exercise(peer, p, False, 1))
        assert not peer.items
        if v == "manual" and p != "Tagged":
            guard = json.loads((root / "protected.json").read_bytes())
            guard_peer = Replay(guard)
            assert guard == stale(guard_peer, p) and not guard_peer.items
            early = json.loads((OUT / f"{q}-{p}-early" / "frames.json").read_bytes())
            assert [a for a, b in early] == [a for a, b in guard[:6]]
        codes = [bytes.fromhex(b)[0] for a, b in log]
        counts = [codes.count(i) for i in [1, 2, 16, 18, 20]]
        assert counts == [
            int(r[k]) for k in "accepted busy data cancelled timeout".split()
        ]
        assert int(r["lost"]) == counts[0] - sum(counts[2:]) == 0
        if v == "endpoint":
            digest = r["sha256"]
        if v == "table":
            assert r["sha256"] == digest
        if v in ("checked", "dynamic", "early", "endpoint"):
            base = next(
                x
                for x in costs
                if x["queue"] == q and x["protocol"] == p and x["version"] == "manual"
            )
            diffs.append([q, p, v, *[int(r[k]) - int(base[k]) for k in fields]])
    with (OUT / "vs-manual.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["queue", "protocol", "version", *fields])
        w.writerows(diffs)
    folder = OUT.parent / "fifo"
    metrics = json.loads((folder / "metrics.json").read_bytes())
    assert set(metrics) == {v + n for v in ["cpp", "rust", "pre"] for n in "24"} | {
        "local2",
        "domain2",
        "borrow2",
        "cell2",
    }
    for name, m in metrics.items():
        assert inspect(folder / (name + ".elf"), m["sha256"]) == [
            m["flash"],
            m["static_ram"],
        ]
        seq = json.loads((folder / (name + ".json")).read_bytes())
        assert len(seq) == m["steps"]
        if name.startswith(("pre", "rust", "cpp")):
            n = name[-1]
            assert seq == json.loads((folder / f"cpp{n}.json").read_bytes()) and len(
                seq
            ) == 14 * int(n)
            if OUT.parent == R21:
                assert fifo_image(folder / f"rust{n}.elf") == fifo_image(
                    folder / f"pre{n}.elf"
                )
            else:
                assert metrics["rust" + n]["sha256"] == metrics["pre" + n]["sha256"]
        else:
            assert seq == [
                [
                    i,
                    (
                        1
                        if name == "local2"
                        else int(i % 2 == 0) if name == "domain2" else i ^ (i + 1)
                    ),
                ]
                for i in range(32)
            ]
        for i, peak in enumerate(m["msp"], 1):
            raw = (folder / f"{name}-{i}.ram").read_bytes()
            assert (
                len(raw) == 8192 and 0 < peak == len(raw[-2048:].lstrip(b"\xa5")) < 2048
            )
        assert len(m["msp"]) == 3
    print(
        "R18 PASS: 34 UART images including four early reuse controls, 18 histories, 30 FIFO/probe boots"
    )


if __name__ == "__main__":
    main()
