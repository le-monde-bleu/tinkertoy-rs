"""Recompute the R28 tables and check all controlled inputs and traces."""

import csv, gzip, hashlib, io, json, re, struct, sys, subprocess, tempfile, shutil
from pathlib import Path
from variants import ROOT, PIN, CASES, FACTORS, asm, e, b
import runpy

BASE = runpy.run_path("tools/r28/run.py")["BASE"]
import run26, run24, run23, measure26
from compare23 import measure, read
from collections import Counter
from measure import ELFFile, layout, BASE as SRAM

REG = ROOT / "regression"
MATCH = ROOT / "matched"
FINAL = "nz-enum-pair"
RECORD = "--record" in sys.argv


def put(path, data):
    if RECORD:
        path.write_text(data, encoding="utf8", newline="\n")
    assert path.read_text(encoding="utf8") == data, path


def save(name, rows):
    stream = io.StringIO()
    csv.writer(stream, lineterminator="\n").writerows(rows)
    put(ROOT / name, stream.getvalue())


def peak(folder, image):
    compressed = (folder / "edges.gz").read_bytes()
    raw = gzip.decompress(compressed)
    total, counts = measure26.segments(raw)
    assert 11 in counts and 22 in counts
    lo, hi = layout(image)[3][0]
    points = [
        (psp, i, pc, irq)
        for i, _, pc, _, _, psp, irq in struct.iter_unpack("<Q6I", raw[:-8])
        if psp
    ]
    assert points and all(SRAM + lo <= p <= SRAM + hi for p, _, _, _ in points)
    p, i, pc, irq = min(points)
    return [SRAM + hi - p, i, hex(pc), irq, total]


def attribution():
    roll = [
        "case flash static msp psp_water psp_register run_function run_frame memcpy all_code other_flash extra_at_peak".split()
    ]
    edges = ["case boot peak_B instruction pc exception total".split()]
    paths = {c: MATCH / "arm" / c for c in ["D", "Q", "E"]}
    paths.update({c: FACTORS / "arm" / c for c in CASES})
    totals = {}
    for case, path in paths.items():
        image = path / "monitor.elf"
        assert (path / "system.toml").read_text() == Path(
            "apps/edge/system.toml"
        ).read_text()
        (code, frame, copy, func), body = asm(image)
        put(path / "run.asm", body + "\n")
        water = []
        peaks = []
        for i in range(3):
            folder = path / f"trace{i}"
            log = json.loads((folder / "uart.json").read_bytes())
            assert len(log) == 116
            e.drive(None, e.stack(image, "arm"), 1024, True, True, log)
            point = peak(folder, image)
            edges.append([case, i, *point])
            peaks.append(point[0])
            with tempfile.TemporaryDirectory(dir="target") as d:
                local = Path(d) / "monitor.elf"
                shutil.copyfile(image, local)
                shutil.copyfile(folder / "monitor.ram", local.with_suffix(".ram"))
                flash, ram, msp, task = measure(local, "arm")
                water.append((msp, task))
        assert len(set(water)) == 1, water
        # switch saves R4-R11 below the PSP via a separate pointer.
        dis = subprocess.check_output(
            [b.ARM / "arm-none-eabi-objdump.exe", "-Cd", image]
        ).decode()
        switch = dis.split("<switch>:", 1)[1].split("\n\n")[0]
        assert re.search(
            r"mrs\s+r0, PSP\s+\w+:.*stmdb\s+r0!, \{r4, r5, r6, r7, r8, r9, sl, fp\}",
            switch,
        )
        assert all(
            pt[5] == 11 and int(pt[4], 16) == int(switch.split(":")[0], 16)
            for pt in edges[-3:]
        )
        assert len(set(peaks)) == 1 and max(peaks) + 32 == water[0][1], (
            case,
            peaks,
            water,
        )
        row = [
            flash,
            ram,
            *water[0],
            max(peaks),
            code,
            frame,
            copy,
            func,
            flash - func,
            max(peaks) - frame,
        ]
        totals[case] = row
        roll.append([case, *row])
    assert totals[FINAL] == totals["E"]
    assert totals["E"][0] < totals["base"][0] and totals["E"][3] < totals["base"][3]
    assert totals["E"][7] == 0 and totals["base"][7] > 0
    sizes = {r["case"]: int(r["dual"]) for r in read(ROOT / "types.csv")}
    assert sizes == {"base": 180, "nz": 164, "enum": 164, FINAL: 148, "D": 24, "Q": 48}
    assert all(r[-1] == 136 for r in totals.values())
    assert "#176" in (paths["base"] / "run.asm").read_text()
    save("attribution.csv", roll)
    save("peaks.csv", edges)


def side_effects():
    # Multiple fmt instantiations have the same base name. Aggregate rather
    # than overwriting them when stripping Rust symbol hashes.
    def inspect(path):
        with path.open("rb") as f:
            elf = ELFFile(f)
            symbols = Counter()
            for s in elf.get_section_by_name(".symtab").iter_symbols():
                if s["st_info"]["type"] == "STT_FUNC":
                    name = re.sub(r"17h[0-9a-f]{16}E$", "", s.name)
                    symbols["debug" if "fmt..Debug" in name else "rest"] += s["st_size"]
            return [
                elf.get_section_by_name(".text")["sh_size"],
                symbols["debug"],
                symbols["rest"],
            ]

    out = [
        [
            "arch",
            "case",
            "text_delta",
            "debug_delta",
            "other_functions_delta",
            "residual",
        ]
    ]
    for arch in ("arm", "ia32"):
        for name in ("pipeline", "pipeline-builtin", "gateway"):
            x, y = [
                inspect(p / "regression/platforms" / arch / name / "monitor.elf")
                for p in [BASE, ROOT]
            ]
            t, d, r = [j - i for i, j in zip(x, y, strict=True)]
            out.append([arch, name, t, d, r, t - d - r])
    save("symbols.csv", out)


def compare_uart(arch, case, phase, boot, old, new):
    moved = 0
    stride = {"arm": 200, "ia32": 144}[arch]
    for a, z in zip(old, new, strict=True):
        assert a["tx"] == z["tx"]
        x = bytearray.fromhex(a["rx"])
        y = bytes.fromhex(z["rx"])
        if x == y:
            continue
        assert case == "E"
        offsets = {(41, 8): [4], (42, 32): [4, 8, 20, 24]}[(x[0], len(x))]
        for offset in offsets:
            before = struct.unpack_from("<I", x, offset)[0]
            struct.pack_into("<I", x, offset, before + stride)
        assert x == y
        moved += 1
    assert moved == (8 if case == "E" else 0)
    return [arch, case, phase, boot, len(old), moved, stride if moved else 0]


def paired():
    uart = [
        ["arch", "case", "phase", "boot", "frames", "address_only", "address_shift"]
    ]
    rows = [["arch", "case", "metric", "r27", "r28", "delta"]]
    for arch in ("arm", "ia32"):
        for case in "BCDQE":
            series = []
            for base in (BASE, ROOT):
                obj = base / "matched" / arch / case
                image = obj / "monitor.elf"
                assert (obj / "system.toml").read_text() == Path(
                    "apps/edge/system.toml"
                ).read_text()
                series.append(measure(image, arch))
                for i in range(3):
                    for phase in ["trace", "time"]:
                        log = json.loads((obj / f"{phase}{i}/uart.json").read_bytes())
                        if base == ROOT:
                            old = json.loads(
                                (
                                    BASE
                                    / "matched"
                                    / arch
                                    / case
                                    / f"{phase}{i}/uart.json"
                                ).read_bytes()
                            )
                            uart.append(compare_uart(arch, case, phase, i, old, log))
                        assert len(log) == 116
                        e.drive(
                            None,
                            e.stack(image, arch),
                            1024 if arch == "arm" else 4096,
                            True,
                            True,
                            log,
                        )
            for k, x, y in zip(
                ["file", "static_or_loaded", "msp", "task"], *series, strict=True
            ):
                if x != "":
                    rows.append([arch, case, k, x, y, y - x])
    save("paired.csv", rows)
    save("frames.csv", uart)
    rows = [["arch", "case", "metric", "r27", "r28", "delta"]]
    for arch in ("arm", "ia32"):
        for name in ("1-preempt", "2-preempt", "1-cooperative", "2-cooperative"):
            x, y = [
                measure(p / "edge" / arch / name / "monitor.elf", arch)
                for p in [BASE, ROOT]
            ]
            for k, a, b in zip(
                ["file", "static_or_loaded", "msp", "task"], x, y, strict=True
            ):
                if a != "":
                    rows.append([arch, name, k, a, b, b - a])
    save("edge.csv", rows)


def main():
    assert __debug__ and sys.argv[1:] in ([], ["--record"], ["--factors"])
    if "--factors" in sys.argv:
        return attribution()
    assert (REG / "baseline.txt").read_text().strip() == PIN
    groups = list(REG.glob("*-run.csv"))
    assert (
        len(groups) == 18 and [x["exit"] for p in groups for x in read(p)] == ["0"] * 59
    )
    for key in ("behavior.csv", "assembly.csv", "ablation.csv", "probes.csv"):
        assert read(ROOT / key) == read(BASE / key), key
    old = (BASE / "downstream/isolation.json").read_text()
    assert old.count("serial:2") == 1
    assert (ROOT / "downstream/isolation.json").read_text() == old.replace(
        "serial:2", "serial:core::num::NonZeroU32::new(2).unwrap()"
    )
    assert "3 passed" in (ROOT / "sessions.txt").read_text()
    for flag in ("all-features", "no-default-features"):
        text = (ROOT / (flag + ".txt")).read_text()
        assert text and all("ok." in s and "0 failed" in s for s in text.splitlines())
    assert [r["queue"] for r in read(ROOT / "pair.csv")] == ["Ring", "Shift"]
    assert all(
        r["digest"] == read(BASE / "behavior.csv")[0]["digest"]
        for r in read(ROOT / "pair.csv")
    )
    hist = json.loads((ROOT / "historical/boots.json").read_bytes())
    assert len(hist) == 12 and all(
        r[-1] == "pass" for r in hist if r[1] != "cpp" or r[2] == "gateway"
    )
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        exe = Path(tmp) / "tickets.exe"
        subprocess.run(
            [
                "rustc",
                "--edition=2021",
                "--test",
                "-O",
                "tools/r28/boundary.rs",
                "-o",
                exe,
            ],
            check=True,
        )
        tests = (
            subprocess.check_output([exe, "--test-threads=1"])
            .decode()
            .replace("\r", "")
        )
        assert "3 passed" in tests
        put(ROOT / "boundary.txt", tests.split("finished in")[0].strip() + "\n")
    run26.extensions(True)
    run24.ROOT, run24.PREV, run24.REG, run24.RECORD = ROOT, BASE, REG, RECORD
    run24.compare()
    measure26.summary(RECORD)
    paired()
    side_effects()
    attribution()
    run23.ROOT = ROOT
    run23.DIGEST = ROOT / "sha256.json"
    files = run23.manifest()
    for p in [
        *Path("tools/route_a").glob("*.py"),
        *Path("tools/r28").glob("*.py"),
        *Path("tools/r28").glob("*.rs"),
        Path("tools/paper/cases26/b.cpp"),
        BASE / "sha256.json",
    ]:
        files[p.as_posix()] = hashlib.sha256(
            p.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
    for k in files:
        if k.endswith(".asm"):
            files[k] = hashlib.sha256(
                Path(k).read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
    put(run23.DIGEST, json.dumps(files, sort_keys=True, indent=2) + "\n")
    print("R28 PASS", len(files), "entries")


if __name__ == "__main__":
    main()
