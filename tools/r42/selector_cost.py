"""Recreate R41 and R42 selectors from reviewed inputs. Compare final ELFs."""

import io, subprocess as sp, tempfile, hashlib, json
from pathlib import Path
import scenario_image as build
from audit42 import OUT, OLD, table
from certificate import ELFFile, require, inspect_image
from replay import BASE


def measure(d, arch, policy, v, expected):
    p = d / "client.rs"
    p.write_text(
        Path("tools/r42/policy.rs")
        .read_text()
        .replace("tt_foundation::rotate", policy),
        newline="\n",
    )
    elf = d / "firmware.elf"
    build.LIB = d / "src/foundation" if v == 41 else build.ROOT / "src/foundation"
    build.build(p, arch, elf)
    raw = elf.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    require(
        digest == expected,
        "selector ELF differs from archived boot " + str(v) + " " + arch + " " + policy,
    )
    if v == 42:
        inspect_image(raw, arch + "-" + policy.split("::")[-1])
    e = ELFFile(io.BytesIO(raw))
    sections = [s for s in e.iter_sections() if s["sh_flags"] & 2]
    return [
        sum(s["sh_size"] for s in sections if s["sh_type"] != "SHT_NOBITS"),
        sum(s["sh_size"] for s in sections if s["sh_flags"] & 1),
    ]


if __name__ == "__main__":
    rows = []
    with tempfile.TemporaryDirectory() as name:
        d = Path(name)
        for f in sp.check_output(
            ["git", "ls-tree", "--name-only", "-r", BASE, "src/foundation"], text=True
        ).splitlines():
            p = d / f
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(sp.check_output(["git", "show", BASE + ":" + f]))
        for x, y in zip(
            *[
                json.loads((root / "selection.json").read_bytes())
                for root in (OLD, OUT)
            ],
            strict=True
        ):
            require(
                all(x[k] == y[k] for k in ("arch", "policy", "trace", "source")),
                "unmatched workload",
            )
            args = [x["arch"], x["policy"]]
            a, b = [measure(d, *args, v, r["image"]) for v, r in [(41, x), (42, y)]]
            rows.append(args + [a[0], b[0], b[0] - a[0], a[1], b[1], b[1] - a[1]])
            print(rows[-1], flush=True)
    table(
        "selector-cost.csv",
        "arch policy r41_initialized r42_initialized delta_initialized r41_writable r42_writable delta_writable",
        rows,
    )
