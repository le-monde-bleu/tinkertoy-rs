"""Read-only validation of the published R38 evidence. No emulator required."""

from pathlib import Path
import hashlib, json, re
from audit38 import OUT, read


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def verify():
    manifest = json.loads((OUT / "sha256.json").read_bytes())
    assert manifest == {
        p.relative_to(OUT).as_posix(): digest(p)
        for p in OUT.rglob("*")
        if p.is_file() and p.name != "sha256.json"
    }
    for name in ("driver.csv", "inputs.csv"):
        for row in read(OUT / name):
            assert digest(Path(row["path"])) == row["lf_sha256"], row["path"]
    approved = json.loads(Path("tools/r38/clients.json").read_bytes())
    assert approved == {
        p.name: digest(p) for p in Path("tools/r38/clients").glob("*.rs")
    }
    cmds = read(OUT / "commands.csv")
    assert (
        len(cmds) == 59
        and len({r["group"] for r in cmds}) == 18
        and all(r["exit"] == "0" for r in cmds)
    )
    assert len(json.loads((OUT / "rejections.json").read_bytes())) == 10
    assert len(json.loads((OUT / "pins.json").read_bytes())) == 19
    for f, n in [("images", 16), ("cost", 34), ("active", 3), ("matrix", 20)]:
        rows = read(OUT / (f + ".csv"))
        assert len(rows) == n
        for r in rows:
            for k, d in r.items():
                if k.startswith("delta_") and d:
                    field = k[6:]
                    assert int(r["r38_" + field]) - int(r["r37_" + field]) == int(d)
                    if f != "matrix" or r["arch"] == "arm":
                        assert int(d) == 0
    sections = read(OUT / "sections.csv")
    assert len(sections) == 10
    for s in sections:
        assert all(int(s[k]) == 0 for k in ["text_delta", "data_delta", "bss_delta"])
        assert s["old_paths"] == s["new_paths"]
        (row,) = [
            r
            for r in read(OUT / "matrix.csv")
            if r["arch"] == "ia32" and r["case"] == s["case"]
        ]
        assert row["delta_file_B"] == s["rodata_delta"]
    linked = read(OUT / "linked.csv")
    for arch, expected in [
        ("arm", {"boot", "handle", "reset", "switch"}),
        ("ia32", {"setup", "route", "_start"}),
    ]:
        for mode, trace in [
            ("event", "SAMPLE,ALARM,DONE"),
            ("thread", "A1,B1,A2,B2,B3,DONE"),
        ]:

            def matches(r):
                return r["arch"] == arch and r["mode"] == mode

            (row,) = filter(matches, read(OUT / "external.csv"))
            assert row["serial"] == trace
            assert expected <= {r["symbol"] for r in filter(matches, linked)}
    total = 0
    for p in (OUT / "miri").glob("*.txt"):
        text = p.read_text(encoding="utf8")
        assert "FAILED" not in text
        total += sum(
            map(
                int,
                re.findall(
                    r"test result: ok\. (\d+) passed; 0 failed; 0 ignored;", text
                ),
            )
        )
    assert total == 50
    print("R38 readback PASS", len(manifest), "files, 59 commands, 50 Miri, 4 boots")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    verify()
