"""Run all original validation stages. Record the exact known strict-size failure separately."""

import sys, inspect, json, struct, re
from pathlib import Path

sys.path.insert(0, "tools/r35")
import verify35 as v
from elftools.elf.elffile import ELFFile


def parts(f):
    with f.open("rb") as fp:
        elf = ELFFile(fp)
        return {
            s.name: s.data() if s.name == ".rodata" else s["sh_size"]
            for s in elf.iter_sections()
            if s["sh_flags"] & 2
        }


def alignment(previous, current):
    file = "regression/platforms/ia32/gateway/monitor.elf"
    a, b = parts(previous / file), parts(current / file)
    old, new = a.pop(".rodata"), b.pop(".rodata")
    assert a == b and len(new) == len(old) + 4
    msg = b"called `Result::unwrap()` on an `Err` value"
    index = old.index(msg)
    assert new.index(msg) == index - 16
    block = old[index - 16 : index]
    assert new[index - 16 + len(msg) : index + len(msg) + 1] == b"\x00" + block
    assert new[885:888] == bytes(3) and old[874:884] == new[875:885]

    # Normalize only the checked-out directory in source paths. Verify the rest
    # of the two layouts by reconstructing the exact pointer displacements.
    def norm(blob):
        return re.sub(
            rb"tinkertoy-rs-[A-Za-z0-9_-]{9}(?=[/\\])", b"tinkertoy-rs-contracts", blob
        )

    expected = bytearray(norm(old))
    for offset, delta in [
        (212, 4),
        (228, 4),
        (244, 4),
        (884, 1),
        (1000, 4),
        (1016, 4),
        (1032, 4),
        (1048, 4),
        (1192, 4),
        (1220, 4),
        (1224, 4),
        (1228, 4),
    ]:
        val = struct.unpack_from("<I", expected, offset)[0]
        assert 0x100000 <= val < 0x102000
        struct.pack_into("<I", expected, offset, val + delta)
    expected[884:884] = bytes(3)
    expected[index - 16 : index + len(msg)] = msg + bytes(1) + block
    assert expected == norm(new)
    return dict(
        other=a,
        before=len(old),
        after=len(new),
        constant_bytes=len(block),
        message_bytes=len(msg),
        padding=[1, 3],
        file=file,
    )


def main():
    assert __debug__
    v.validate()
    strict = True
    try:
        v.migration()
    except AssertionError as exc:
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        src, line = inspect.getsourcelines(v.migration)
        if (
            tb.tb_frame.f_code is not v.migration.__code__
            or 'assert all(int(r["delta"]) == 0' not in src[tb.tb_lineno - line]
        ):
            raise
        strict = False
    changed = [
        (r["case"], r["arch"], r["metric"], int(r["delta"]))
        for r in v.rows(v.root / "platform_delta.csv")
        if int(r["delta"])
    ]
    assert strict == (not changed)
    report = dict(strict_zero=strict, changed=changed)
    if changed:
        assert changed == [
            ("gateway", "ia32", k, 4) for k in ("file_B", "static_or_loaded_B")
        ]
        report["verified"] = alignment(v.old, v.root)
        print("R35 strict zero FAIL. R36 verified 1+3 bytes of padding in Gateway.")
    out = Path("target/probes36/strict.json")
    if v.record:
        out.write_text(json.dumps(report, indent=2) + "\n", newline="\n")
    assert json.loads(out.read_bytes()) == json.loads(json.dumps(report))
    v.strong()
    v.evidence()
    from report35 import check

    check(v.table, v.measure)
    from recover35 import experiment

    experiment(False)
    groups = list(v.reg.glob("*-run.csv"))
    assert (
        len(groups) == 18
        and [r["exit"] for g in groups for r in v.rows(g)] == ["0"] * 59
    )
    assert (
        v.reg / "baseline.txt"
    ).read_text().strip() == "4d0539374e98483d898c76b872558e8a24eed9ba"
    print("18 groups, 59 commands PASS")
    v.snapshot()


if __name__ == "__main__":
    main()
