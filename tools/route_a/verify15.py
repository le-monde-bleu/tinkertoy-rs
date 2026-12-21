"""Replay R15 downstream checks from the archive, without launching QEMU."""

import csv, itertools, json, sys
from modules15 import OUT, SRC, assembly, names

sys.path.insert(0, "tools")
from board import message
from measure import report, BASE, layout


def rows(file):
    return list(csv.DictReader((OUT / file).read_text().splitlines()))


def compare():
    if not __debug__:
        raise RuntimeError("assertions required")
    data = rows("modules.csv")
    assert len(data) == 35
    expected = set(itertools.product([0, 1], repeat=5))
    assert {tuple(int(r[n]) for n in names) for r in data[:32]} == expected
    assert all(r["pool_slots"] == r["queue_slots"] == "2" for r in data[:32])
    assert len({r["digest"] for r in data[:32]}) == 1
    assert all(all(r[k] == "1" for k in names) for r in data[32:])
    assert [(r["queue_slots"], r["pool_slots"]) for r in data[32:]] == [
        ("1", "2"),
        ("2", "1"),
        ("1", "1"),
    ]
    assert (
        len({r["digest"] for r in data}) == 3
        and data[-1]["digest"] == data[-2]["digest"]
    )
    assert all(
        int(r["words"]) == 7**5 and min(int(r[k]) for k in ("object_B", "flash_B")) > 0
        for r in data
    )
    (s,) = rows("scheduler.csv")
    assert (
        int(s["steps"]) == 5 * 12**5
        and s["divergences"] == "0"
        and int(s["rejected"]) > 0
    )
    assert [r["observed"] for r in rows("contracts15.csv")] == ["E0277"] * 4 + [
        "10 20 -> 20 10"
    ]
    for bit, d in enumerate(("builtin", "external")):
        path = OUT / d
        image = path / "monitor.elf"
        stats = report(image)
        assert stats == json.loads((path / "report.json").read_bytes())
        assert max(stats["users"]) < 1024 and stats["kernel"] < 2048
        assert (path / "uart.bin").read_bytes() == message(
            0, BASE + layout(image)[3][0][0]
        ) + b"R15 PASS\n"
        assert (path / "assembly.rs").read_text() == assembly([bit] * 5, 2, 2)
    cold = rows("cold.csv")
    assert [(int(r["round"]), r["version"], int(r["requests"])) for r in cold] == list(
        itertools.product(range(1, 4), ["cpp-uart", "rust", "fmt"], [1000])
    )
    for name, count in [
        ("arm", 15),
        ("host", 7),
        ("images", 3),
        ("routes", 2),
        ("extra", 2),
        ("modules", 2),
    ]:
        tests = rows(name + "-run.csv")
        assert len(tests) == count and all(t["exit"] == "0" for t in tests), name
    print("R15 matrix, scheduler, contracts, cold starts and ARM snapshots PASS")


if __name__ == "__main__":
    compare()
