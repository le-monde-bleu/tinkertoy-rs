"""Perturb only excluded source units, then require the exact original load image."""

import sys, json, hashlib, subprocess as sp
from pathlib import Path as P

sys.path.insert(0, "tools/n10")
import external as ext
from boot import board

assert __debug__
root = P("results/open-assembly/n22")


def modules(r, a):
    needs = {
        "monitor": "identity events kernel runtime",
        "actuator": "identity events kernel runtime",
        "thermal": "identity urgent",
        "pipeline": "fifo fixed pool scan table request tickets transfer modules",
        "sampler": "interaction request modules",
        "edge": "control request tickets transfer modules",
        "lifecycle": "guards scheduler assembly memory attributes controller task",
        "gateway": "kernel runtime",
    }
    return set(needs[r].split()) | (
        {"wire"} if r != "lifecycle" and (r != "pipeline" or a == "arm") else set()
    )


def unit(path):
    p = P(path)
    return p.parts[1] if p.name == "lib.rs" else p.stem


def digest(image):
    with image.open("rb") as stream:
        return {
            s.name: [
                s["sh_addr"],
                s["sh_flags"],
                s.data_size,
                hashlib.sha256(s.data()).hexdigest(),
            ]
            for s in board.ELFFile(stream).iter_sections()
            if s["sh_flags"] & 2
        }


def run(a):
    w = P("target/defaults22-" + a).resolve()
    src = w / "source"
    manifest = root / "markers" / a / "sites.json"
    sites = json.loads(manifest.read_bytes())["sites"]
    files = sorted(
        set(
            s.split(":")[0]
            for s in sites.values()
            if s.startswith(("src/", "components/"))
        )
    )
    exe = P("tools/n22/probe/target/debug/n22-probe.exe").resolve()
    lines = sp.check_output([exe, *files], cwd=src, text=True).splitlines()
    original = {p: (src / p).read_bytes() for p in files}
    assert all(P(p).read_bytes() == b for p, b in original.items())
    changes = {p: [] for p in files}
    for line in lines:
        if line.startswith("@"):
            path = line[1:]
            continue
        row, col, kind, name = line.split()
        if kind == "body":
            changes[path].append((int(row) - 1, int(col)))
    target = ext.targets[a]
    for r in (
        sys.argv[2:]
        or "pipeline actuator monitor gateway sampler edge thermal lifecycle".split()
    ):
        before = digest(w / ("default-" + r + ".elf"))
        altered = {p: len(changes[p]) for p in files if unit(p) not in modules(r, a)}
        try:
            for path in altered:
                lines = original[path].decode().splitlines(keepends=True)
                for row, col in sorted(changes[path], reverse=True):
                    text = lines[row]
                    assert text[col] == "{"
                    lines[row] = (
                        text[: col + 1]
                        + " core::hint::black_box(733000733u32); "
                        + text[col + 1 :]
                    )
                (src / path).write_bytes("".join(lines).encode())
            ext.cargo(
                src / "examples/n15" / r,
                "build",
                "--release",
                "--frozen",
                "--target",
                target,
                extra={"CARGO_TARGET_DIR": str(w / "cache")},
            )
            after = digest(w / "cache" / target / "release/node")
            print(
                a,
                r,
                sum(altered.values()),
                [k for k in before if before[k] != after.get(k)],
                flush=True,
            )
            (root / "markers" / a / (r + ".json")).write_text(
                json.dumps(
                    dict(perturbed=altered, original=before, rebuilt=after), indent=2
                )
                + "\n",
                newline="\n",
            )
        finally:
            for path in altered:
                (src / path).write_bytes(original[path])
        assert before == after, r


if __name__ == "__main__":
    run(sys.argv[1])
