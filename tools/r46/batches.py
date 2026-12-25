"""Run inside the inner clean build after both machine.py builds."""

from pathlib import Path
import sys, zipfile, json, hashlib, csv, tempfile

sys.path.insert(0, "tools")
import active_trace as trace
import active_report as report


def sample(archive, role):
    with zipfile.ZipFile(archive) as z:
        raw = z.read(role + ".elf")
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        d = Path("target") / Path(tmp).name
        (d / (role + ".elf")).write_bytes(raw)
        run = d / "sp"
        trace.run("rust", role, run, True, d.name)
        meta = json.loads((run / "meta.json").read_bytes())
        assert meta["sha256"] == hashlib.sha256(raw).hexdigest()
        peaks = report.replay(meta, (run / "changes.bin").read_bytes())
        return [
            meta["sha256"],
            meta["icount"],
            meta["instructions"],
            meta["records"],
            peaks["kernel"],
            peaks["user"],
            peaks["joint"],
        ]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    role = sys.argv[1]
    assert role in ("monitor", "actuator", "gateway")
    files = [
        ("r36", "target/compare46/before.zip"),
        ("r46", "results/paper/r35/regression/after.zip"),
    ]
    with Path("target/compare46/" + role + ".csv").open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "role batch order version hash icount instructions records kernel users joint".split()
        )
        for batch in range(31):
            for order, (version, z) in enumerate(files[:: 1 if batch % 2 == 0 else -1]):
                w.writerow([role, batch, order, version, *sample(z, role)])
                f.flush()
