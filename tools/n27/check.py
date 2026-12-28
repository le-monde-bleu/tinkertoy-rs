"""Verify the pinned N26 regression and replay N27 serial and pruning evidence."""

from pathlib import Path as P
import sys, tempfile

assert __debug__
sys.path.insert(0, "tools/n26")
src = P("tools/n26/check.py").read_text().rsplit('if __name__ == "__main__":', 1)[0]
for left, right in [
    ("tools/n26/prepare.py", "tools/n27/prepare.py"),
    ("target/n26run", "target/n27run"),
    ("audit26", "audit27"),
    ('root / "n25"', 'root / "n26"'),
    ("open-assembly/n25/manifest", "open-assembly/n26/manifest"),
    (
        "780de0162e1f33b23951d9162620cd6756fdc580",
        "18dc7bb011ae10a1e35b0047f3434d66aa1b7979",
    ),
    ("PASS N25 inputs", "PASS N26 inputs"),
    ('folder = out / "history"', 'folder = old / "history"'),
    (
        "assert sum(runs.values()) == 241",
        r'runs["ports"]=8\n    runs["mixed"]=2\n    assert sum(runs.values()) == 251',
    ),
]:
    assert src.count(left) == 1, left
    src = src.replace(left, right)
exec(compile(src, "N26 regression", "exec"))
from mixed import oracle, measure


def new_probes():
    events = P("tools/n27/probe/events.bin").read_bytes()
    assert (
        len(events) == 200000
        and verify.sha(events)
        == "256177db570ec7325e45aeb088b4d7a2f95c6e682885c1072597b0a6e8b81be5"
    )
    log = get(out / "ports.json")
    names = "crossed isolation late_ack orders prefix refill stale_before_live terminal_and_ticks".split()
    lines = ["test " + k + " ... ok" for k in names]
    assert log["miri"][:-1] == lines
    assert log["host"][:-1] == lines[:-1] + [
        "test stress ... Raw first=Some((1737, 1, 0)) refused=1",
        "Reset first=None refused=0",
        "NotifyOnly first=Some((2590, 69, 0)) refused=1",
        "Retry first=None refused=29",
        "ok",
        lines[-1],
    ]
    for k, n in [("host", 9), ("miri", 8)]:
        assert log[k][-1].startswith(f"test result: ok. {n} passed; 0 failed;")
    folder = out / "mixed"
    rows = get(folder / "records.json")
    for flag in (False, True):
        mode = "log" if flag else "plain"
        pairs = oracle(flag)
        frames = bytes.fromhex("".join(tx + rx for tx, rx in pairs))
        assert frames == P("tools/n27/client/" + mode + ".bin").read_bytes()
        assert (
            rows["host" + str(flag)]
            == rows["miri" + str(flag)]
            == ["test serial ... ok"]
        )
        for a in ("arm", "ia32"):
            key = a + "-" + mode
            row = rows[key]
            assert row["pairs"] == pairs
            data = gzip.decompress((folder / (key + ".elf.gz")).read_bytes())
            obj = audit.check_symbols(data, a, "mixed")
            assert obj["elf"] == row["sha"] and obj["loaded"] == row["loaded"]
            with tempfile.TemporaryDirectory() as temp:
                image = P(temp) / "monitor.elf"
                image.write_bytes(data)
                if a == "arm":
                    image.with_suffix(".ram").write_bytes(
                        gzip.decompress((folder / (key + ".ram.gz")).read_bytes())
                    )
                assert list(measure(image, a)) == row["sizes"]
            assert {s[2] for s in row["sites"]} == set(
                "submit give_back advance_device poll bytes stop".split()
            )
            assert (row["probe"] != row["loaded"]) == flag
            if flag:
                assert row["probe"][".text"] != row["loaded"][".text"]
            if a == "arm":
                x = get(folder / (key + ".json"))
                assert x["meta"]["sha256"] == row["sha"]
                verify.play(folder / (key + ".gz"), x)
    import scope

    downstream = {
        p.as_posix(): p.read_bytes().split(b"#[cfg(test)]")[0]
        for part in ("client", "writer", "node")
        for p in P("tools/n27", part).rglob("*.rs")
    }
    report = {"downstream": scope.metrics(downstream)}
    for a in ("arm", "ia32"):
        report[a] = verify.pair(rows[a + "-plain"]["sizes"], rows[a + "-log"]["sizes"])
        assert (
            len(rows[a + "-plain"]["pairs"]) == 44
            and len(rows[a + "-log"]["pairs"]) == 46
        )
        cases = [get(f) for f in (out / a).glob("sampler-*.json")]
        assert len(cases) == 48 and sum(x["result"] == "plan" for x in cases) == 40
    report["activity"] = verify.pair(
        *[
            [
                get(folder / ("arm-" + m + ".json"))["active"][k]
                for k in ("kernel", "user", "joint")
            ]
            for m in ("plain", "log")
        ]
    )
    emit("mixed-comparison.json", report)
    print(
        "PASS Endpoint, Channel, fifth-round controls, isolated mixed systems and pruning"
    )


if __name__ == "__main__":
    original()
    host()
    historical()
    new_probes()
    edge_tests()
    audit.proof()
    audit.symbols()
    pipeline()
    sp.run([sys.executable, "-B", "target/n27run/verify.py", *sys.argv[1:]], check=True)
    compare()
    verify.manifest()
    assert get(out / "manifest.json")["base"] == base
    print("PASS N27 full replay")
