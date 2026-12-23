"""Recompute R23 paired resource tables and validate downstream traces."""

import csv, hashlib, io, json, sys
from pathlib import Path
from downstream23 import OUT, ROLES, reference, message, stack, report, ELFFile

ROOT = OUT.parent
RUN = ROOT / "regression"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(path):
    return list(csv.DictReader(path.read_text().splitlines()))


def measure(image, arch):
    if arch == "arm":
        s = report(image)
        assert s["kernel"] < 2048 and max(s["users"]) < 1024
        return [s["flash"], s["static_ram"], s["kernel"], max(s["users"])]
    with image.open("rb") as f:
        loads = [s for s in ELFFile(f).iter_segments() if s["p_type"] == "PT_LOAD"]
        assert loads
        return [sum(s[k] for s in loads) for k in ("p_filesz", "p_memsz")] + ["", ""]


def rows():
    baseline = {
        (r["suite"], r["case"], r["arch"]): r
        for r in read(ROOT.parent / "r22/metrics.csv")
    }
    for suite, table in [
        ("platforms", "matrix.csv"),
        ("model", "summary.csv"),
        ("downstream", None),
    ]:
        cases = (
            read(RUN / suite / table)
            if table
            else [dict(case=r, arch=a) for r in ROLES for a in ("arm", "ia32")]
        )
        assert len(cases) == {"platforms": 20, "model": 30, "downstream": 4}[suite]
        for item in cases:
            name, arch = item["case"], item["arch"]
            if suite == "model":
                image = RUN / suite / name / arch / "lifecycle.elf"
                old = baseline[suite, name, arch]
                assert item["cycle"] == next(
                    r["cycle"]
                    for r in read(Path(old["image"]).parents[2] / table)
                    if (r["case"], r["arch"]) == (name, arch)
                )
            else:
                image = (RUN / suite if table else OUT) / arch / name / "monitor.elf"
                old = baseline[
                    "client" if name == "thermal" else "platforms", name, arch
                ]
                frames = json.loads(image.with_name("frames.json").read_bytes())
                if table:
                    prior = Path(old["image"])
                    assert sha(prior) == old["sha256"]
                    frozen = json.loads(prior.with_name("frames.json").read_bytes())
                    if name.startswith("gateway") or (
                        arch == "ia32" and name.startswith("pipeline")
                    ):
                        assert frames == frozen
                    else:
                        for stream, elf in [(frames, image), (frozen, prior)]:
                            assert stream[0] == [
                                "",
                                message(
                                    int(name.startswith("actuator")), stack(elf, arch)
                                ).hex(),
                            ]
                        assert frames[1:] == frozen[1:], (name, arch)
                else:
                    header = message(15 if name == "thermal" else 0, stack(image, arch))
                    assert frames == [["", header.hex()]] + reference(name, arch)
            values = measure(image, arch)
            if table:
                assert sha(image) == item["sha256"]
            row = [suite, name, arch, old["version"]]
            for k, v in zip(
                ("flash_or_filesz", "static_or_memsz", "msp", "psp_max"), values
            ):
                b = old[k]
                assert bool(b) == (v != "")
                row.extend([b, v, v - int(b) if b else ""])
            yield row + [old["sha256"], sha(image)]


def main():
    assert __debug__
    s = io.StringIO()
    writer = csv.writer(s, lineterminator="\n")
    writer.writerow(
        ["suite", "case", "arch", "base"]
        + [
            m + "_" + p
            for m in ("flash_or_filesz", "static_or_memsz", "msp", "psp_max")
            for p in ("before", "after", "delta")
        ]
        + ["baseline_sha256", "sha256"]
    )
    data = list(rows())
    assert len({tuple(r[:3]) for r in data}) == 54
    writer.writerows(data)
    path = ROOT / "comparison.csv"
    if "--check" in sys.argv:
        assert path.read_text() == s.getvalue()
    else:
        path.write_text(s.getvalue(), newline="\n")
    for r in data:
        if any(r[6:16:3]) or r[0] == "downstream":
            print(*r[:16])
    print("R23 paired images PASS", len(data))


if __name__ == "__main__":
    main()
