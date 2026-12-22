"""P7 clean rebuild and historical comparisons."""
from pathlib import Path
import csv
import io
import json
import sys

import p1
import p2
import p2_baseline
import p3
import p4
import p6
from p7_clean import manifest, REV
from ia32_abi import check

OUT = Path("results/architecture-p7")


def images(write):
    """Distinguish metric equality from executable identity."""
    stream = io.StringIO()
    rows = csv.writer(stream, lineterminator="\n")
    rows.writerow(["group", "profile", "same_elf", "changed_allocated_sections"])
    for group, history in [("before", p1.OUT / "before"),
                           ("controlled", p1.OUT / "after"),
                           ("after", p6.OUT / "after")]:
        folder = OUT / group
        current = sorted(folder.rglob("*.elf"))
        assert len(current) == 20
        for path in current:
            name = path.relative_to(folder)
            old = history / name
            if group == "controlled" and name.parts[0] == "ia32":
                old = p2.OUT / "p1-lto" / path.name
            same = path.read_bytes() == old.read_bytes()
            if group != "after":
                assert same, path

            def sections(file):
                with file.open("rb") as f:
                    return {s.name: (s["sh_addr"], s.data()) for s in p1.ELFFile(f).iter_sections()
                            if s["sh_flags"] & 2}

            a, b = sections(old), sections(path)
            changed = [k for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)]
            rows.writerow([group, name.as_posix(), int(same), " ".join(changed)])
    report = OUT / "identity.csv"
    if write:
        report.write_text(stream.getvalue(), newline="\n")
    assert report.read_text() == stream.getvalue()


def verify(write):
    record = OUT / "inputs.json"
    if write:
        p1.capture(OUT)
        record.write_text(json.dumps(manifest(), indent=2) + "\n")
    assert json.loads(record.read_bytes()) == manifest()
    p1.compare(write, OUT, p1.BASE, labels=("main_B", "p7_B"))
    for label, base, source in [("p1", p2.BASE, OUT / "controlled"),
                                ("p6", REV, p6.OUT / "after")]:
        dest = OUT / label
        if write:
            dest.mkdir(exist_ok=True)
            env = json.loads((OUT / "environment.json").read_bytes())
            env["base"] = base
            (dest / "environment.json").write_text(json.dumps(env, indent=2) + "\n")
        p1.compare(write, dest, base, source, (label + "_B", "p7_B"), after_dir=OUT / "after")
    images(write)
    check(OUT / "after/ia32")
    p4.symbols(write, OUT, "P7")
    p3.acceptance(write, OUT, "P7")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    if sys.argv[1:] == ["baseline"]:
        p2_baseline.main(OUT / "controlled")
    elif sys.argv[1:] in (["capture"], ["check"]):
        verify(sys.argv[1] == "capture")
    else:
        raise SystemExit("baseline, capture or check")
