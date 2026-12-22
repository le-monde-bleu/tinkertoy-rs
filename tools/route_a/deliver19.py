"""Generate and replay the R19 evidence bundle, including paper tables."""

import csv, hashlib, json, platform, subprocess as sp, sys, gzip
from pathlib import Path
import io, re, zipfile
from stage import R18, R19
from trace19 import ROOT, CASES, IRQ, summarize, segments

from measure import ELFFile

PAPER = R19 / "paper"
PIN = "ebb4d865347d8163c8aa159064131ad084471675"
CHECK = "--check" in sys.argv


def sha(path):
    data = path.read_bytes()
    if path.suffix in (
        ".py",
        ".rs",
        ".toml",
        ".md",
        ".csv",
        ".json",
        ".txt",
        ".ld",
        ".lock",
        ".c",
        ".cpp",
    ):
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def csvrows(path):
    return list(csv.DictReader(path.read_text(encoding="utf8").splitlines()))


def table(path, fields, rows):
    expected = [fields.split(), *[list(map(str, row)) for row in rows]]
    if CHECK or path.parent == ROOT:
        assert list(csv.reader(path.read_text().splitlines())) == expected, path
    else:
        with path.open("w", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(expected)


def manifests():
    for target, base, paths in [
        ("images-and-traces.json", R19, R19.rglob("*")),
        (
            "tools.json",
            Path("."),
            [
                Path("tools") / f
                for f in [
                    "trace_sp.rs",
                    "active_trace.py",
                    "board.py",
                    "measure.py",
                    "acceptance/run.py",
                ]
            ]
            + list(Path("tools/route_a").rglob("*.py"))
            + list(Path("tools/route_a").rglob("*.rs")),
        ),
    ]:
        result = {
            p.relative_to(base).as_posix(): sha(p)
            for p in paths
            if p.is_file()
            and (
                base != R19
                or p.suffix in {".elf", ".ram", ".bin", ".zip", ".json", ".gz"}
                and PAPER not in p.parents
            )
        }
        path = PAPER / target
        if CHECK:
            assert json.loads(path.read_bytes()) == result, target
        else:
            path.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
        print(target, len(result))


def versions():
    dest = PAPER / "versions.json"
    if not CHECK:

        def version(*cmd):
            return sp.check_output(cmd, text=True).splitlines()[0]

        info = dict(
            baseline=PIN,
            arch=platform.machine(),
            os=platform.system(),
            python=platform.python_version(),
            rustc=version("rustc", "--version"),
            cargo=version("cargo", "--version"),
            node=version("node", "--version"),
            gcc=version(
                next(Path("target").glob("xpack-arm-*/bin/arm-none-eabi-gcc.exe")),
                "--version",
            ),
            qemu=version(
                next(Path("target").glob("xpack-qemu-*/bin/qemu-system-arm.exe")),
                "--version",
            ),
            machine="lm3s811evb",
            cpu="cortex-m3",
            icount="shift=3,sleep=off",
            plugin="tools/trace_sp.rs",
            hardware=False,
            fifo=json.loads((R19 / "fifo/pins.json").read_bytes()),
        )
        dest.write_text(json.dumps(info, indent=2) + "\n")
    info = json.loads(dest.read_bytes())
    assert info["baseline"] == (R19 / "baseline.txt").read_text().strip() == PIN
    assert info["hardware"] is False and info["fifo"] == json.loads(
        (R19 / "fifo/pins.json").read_bytes()
    )


def compare_sections():
    rows = []

    def inspect(z, name):
        elf = ELFFile(io.BytesIO(z.read(name)))
        sections = {}
        for section in elf.iter_sections():
            if not section["sh_flags"] & 2:
                continue
            data = section.data()
            normalized = data
            if section.name == ".rodata":
                normalized = re.sub(
                    rb"(?<=target\\)tmp[a-z0-9_]{8}(?=\\src\\)", b"tmpXXXXXXXX", data
                )
            sections[section.name] = (
                section["sh_addr"],
                section.data_size,
                data,
                normalized,
            )
        return sections

    with zipfile.ZipFile(R19 / "before.zip") as a, zipfile.ZipFile(
        R19 / "after.zip"
    ) as b:
        names = sorted(n for n in a.namelist() if n.endswith(".elf"))
        assert len(names) == 16 and names == sorted(
            n for n in b.namelist() if n.endswith(".elf")
        )
        for name in names:
            x, y = inspect(a, name), inspect(b, name)
            assert x.keys() == y.keys() and ".text" in x
            for k in sorted(x):
                assert x[k][:2] == y[k][:2] and x[k][3] == y[k][3], (name, k)
                rows.append(
                    [
                        name,
                        k,
                        *x[k][:2],
                        int(x[k][2] == y[k][2]),
                        int(x[k][3] == y[k][3]),
                    ]
                )
    table(
        PAPER / "sections.csv",
        "image section address bytes raw_equal normalized_equal",
        rows,
    )


def layouts():
    rows = []
    for case in ["sdk-package", "repeat18-0", "repeat18-1", "repeat18-2"]:
        with (R19 / "sdk" / case / "gateway.elf").open("rb") as f:
            elf = ELFFile(f)
            text = elf.get_section_by_name(".text")
            for sym in elf.get_section_by_name(".symtab").iter_symbols():
                size = sym["st_size"]
                kind = sym["st_info"]["type"]
                start = sym["st_value"] & ~int(kind == "STT_FUNC")
                if size and text["sh_addr"] <= start < text["sh_addr"] + text.data_size:
                    rows.append([case, text.data_size, start, size, kind, sym.name])
    table(
        PAPER / "gateway-layout.csv",
        "build text_B address bytes kind symbol",
        sorted(rows),
    )


def run():
    if not __debug__:
        raise RuntimeError("assertions required")
    if not CHECK:
        PAPER.mkdir(exist_ok=True)
    for group, size in dict(
        baseline=2,
        images=3,
        host=7,
        arm=15,
        extra=2,
        routes=2,
        modules=2,
        history=1,
        uart=1,
        sdk=3,
        attribution=3,
        repeat=1,
        exceptions=1,
    ).items():
        assert [r["exit"] for r in csvrows(R19 / (group + "-run.csv"))] == [
            "0"
        ] * size, group
    versions()
    for k, (fields, rows) in summarize().items():
        table(ROOT / k, fields, rows)
    pooled = {}
    for p, v, d in CASES:
        raw = gzip.decompress((ROOT / f"{p}-{v}-{d}" / "edges.gz").read_bytes())
        _, _, samples = segments(raw)
        for k, x in samples.items():
            pooled.setdefault((p, v, IRQ[k]), []).extend(x)
    summary = []
    for key, x in sorted(pooled.items()):
        x.sort()
        n = len(x)
        summary.append([*key, n, x[0], x[(n - 1) // 2], x[(95 * n - 1) // 100], x[-1]])
    table(
        PAPER / "interrupts.csv",
        "protocol version exception calls min p50 p95 max",
        summary,
    )
    pairs = []
    for a, b in zip(
        csvrows(R18 / "pairs18/cost.csv"),
        csvrows(R19 / "pairs18/cost.csv"),
        strict=True,
    ):
        assert all(
            a[k] == b[k]
            for k in "queue protocol version accepted busy data cancelled timeout lost".split()
        )
        pairs.append(
            [
                b["queue"],
                b["protocol"],
                b["version"],
                *[int(b[k]) - int(a[k]) for k in "flash static_ram msp task".split()],
                int(a["sha256"] == b["sha256"]),
            ]
        )
    assert len(pairs) == 34
    table(
        PAPER / "uart-delta.csv",
        "queue protocol version flash static_ram msp task same_elf",
        pairs,
    )
    data = csvrows(R19 / "images.csv")
    assert len(data) == 32
    images = []
    for a, b in zip(data[:16], data[16:], strict=True):
        assert a["stage"] == "before" and b["stage"] == "after"
        assert (a["arch"], a["role"]) == (b["arch"], b["role"])
        images.append(
            [
                b["arch"],
                b["role"],
                a["file_B"],
                b["file_B"],
                a["static_or_loaded_B"],
                b["static_or_loaded_B"],
                int(a["sha256"] == b["sha256"]),
            ]
        )
    table(
        PAPER / "images.csv",
        "arch role before_file after_file before_static_or_loaded after_static_or_loaded same_image",
        images,
    )
    compare_sections()
    layouts()
    manifests()
    print(
        "R19 PASS: 18 boots, 36 recovery cases, 54 exception samplesets, 34 attribution pairs and 16 image pairs"
    )


if __name__ == "__main__":
    run()
