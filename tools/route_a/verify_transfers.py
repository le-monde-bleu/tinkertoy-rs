"""Verify archived R14 measurements without running a VM."""

import csv, json, sys
from pathlib import Path
import stage as archive_stage
import os

sys.path.insert(0, "tools")
from measure import report

OUT = Path("results/2026-12-22-lifecycle")
if "--r15" in sys.argv:
    OUT = Path("results/2026-12-22-modules")
if os.getenv("ROUTE_R16"):
    OUT = archive_stage.OUT


def rows(name):
    with (OUT / name).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def main():
    if not __debug__:
        raise RuntimeError("assertions required")
    paired = rows("paired.csv")
    model = rows("model.csv")
    configurations = {
        (m, q) for m in ["tagged", "single", "drain"] for q in ["ring", "shift"]
    }
    assert (
        len(model) == 6 and {(r["mode"], r["queue"]) for r in model} == configurations
    )
    for r in model:
        assert int(r["depth"]) == 6 and int(r["words"]) == int(r["recovered"]) == 9**6
        assert int(r["steps"]) == 6 * 9**6 and int(r["divergences"]) == 0
        assert min(int(r[k]) for k in ("cancelled_writes", "busy", "commits")) > 0
    assert len(paired) == 8 and {
        (r["mode"], r["queue"]) for r in paired
    } == configurations | {("legacy", "ring"), ("legacy", "shift")}
    for r in paired:
        assert int(r["host_words"]) == 4**8 and int(r["external_buffer_B"]) == int(
            r["mode"] != "legacy"
        )
        assert min(int(r[k]) for k in ("object_B", "flash_B")) > 0
    path = OUT / "probe"
    stats = report(path / "lifecycle.elf")
    assert stats == json.loads((path / "report.json").read_bytes())
    assert (
        path / "uart.txt"
    ).read_text() == "R14 PASS\n" + "start parent resume exit\n" * 6 + "PASS\n"
    assert 0 < max(stats["users"]) < 1024 and 0 < stats["kernel"] < 2048
    assert (OUT / "retirement.csv").read_text() == (
        Path("results") / "2026-12-21-owners/retirement.csv"
    ).read_text()
    diagnostics = rows("negative.csv")
    assert [r["observed"] for r in diagnostics if r["module"] == "transfer"] == [
        "E0382",
        "E0499",
    ]
    assert all(r["observed"] == r["expected"] for r in diagnostics)
    for key in ["default", "fmt-http", "all"]:
        tests = [r for r in rows("host.csv") if r["configuration"] == key]
        assert any(r["suite"] == "transfer" and int(r["passed"]) >= 6 for r in tests)
        print(key, sum(int(r["passed"]) for r in tests))
    print("R14 model, client probes, negative diagnostics and QEMU evidence PASS")


if __name__ == "__main__":
    main()
