"""Collect and replay the seventh round, separately from the historical ELFs."""

import argparse, json, zipfile, hashlib
from pathlib import Path
from active_report import replay, check, RECORD

OUT = Path("results/2026-12-18-stack")
WORK = Path("target/trace/seven")
CASES = [
    ("cpp-fixed", "actuator", 0, 3),
    ("cpp", "actuator", 4, 1),
    ("cpp-fixed", "actuator", 16, 1),
]
CASES += [
    (v, role, 0, n)
    for v, n in [("rust-split", 1), ("rust", 3)]
    for role in ("monitor", "actuator", "gateway")
]


def collect(work):
    from active_trace import build, run

    build()
    # The intermediate build is a frozen ablation, independent of current source.
    with zipfile.ZipFile(OUT / "traces.zip") as archived:
        for role in ("monitor", "actuator", "gateway"):
            dest = Path("target/rust-split", role + ".elf")
            if not dest.exists():
                dest.parent.mkdir(exist_ok=True)
                data = archived.read(f"rust-split-{role}.elf")
                expected = json.loads((OUT / "summary.json").read_text())[
                    f"rust-split-{role}-0"
                ][0]["sha256"]
                check(hashlib.sha256(data).hexdigest() == expected, role)
                dest.write_bytes(data)
    for variant, role, cycles, n in CASES:
        case = work / f"{variant}-{role}-{cycles}"
        for i in range(n):
            trial = case / str(i + 1)
            if (trial / "meta.json").exists():
                continue
            for j in range(12):
                attempt = case / f"{i+1}-attempt-{j+1}"
                if attempt.exists():
                    continue
                try:
                    run(variant.split("-")[0], role, attempt, True, variant, cycles)
                except TimeoutError:
                    print("timeout", attempt, flush=True)
                    continue
                attempt.rename(trial)
                break
            else:
                raise TimeoutError(case)


def pack(root, work):
    from measure import layout

    root.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(root / "traces.zip", "x", zipfile.ZIP_DEFLATED) as z:
        for v, role, cycles, n in CASES:
            name = f"{v}-{role}-{cycles}"
            image = Path("target", v, role + ".elf")
            if f"{v}-{role}.elf" not in z.namelist():
                z.write(image, f"{v}-{role}.elf")
            for i in range(1, n + 1):
                folder = work / name / str(i)
                m = json.loads((folder / "meta.json").read_text())
                if v.startswith("cpp"):
                    from measure import ELFFile

                    with image.open("rb") as stream:
                        m["wfi"] = (
                            ELFFile(stream)
                            .get_section_by_name(".symtab")
                            .get_symbol_by_name("_Z11idleHandlerv")[0]["st_value"]
                            & ~1
                        )
                m["flash"], m["ram"] = layout(image)[:2]
                base = f"{name}/{i}/"
                z.writestr(base + "meta.json", json.dumps(m))
                for f in ("end.regs", "changes.bin"):
                    z.write(folder / f, base + f)
            for attempt in (work / name).glob("*-attempt-*"):
                z.write(attempt / "end.regs", f"timeouts/{name}/{attempt.name}.regs")
    (root / "sha256.txt").write_text(
        hashlib.sha256((root / "traces.zip").read_bytes()).hexdigest() + "\n"
    )


def details(meta, raw):
    d = replay(meta, raw)
    top = sum(meta["stacks"]["irq"])
    seq = d["witness"]["irq"][0]
    path = []
    idle = []
    for num, prev, pc, sp, msp, psp, x in RECORD.iter_unpack(memoryview(raw)[:-8]):
        if num < d["first"]:
            continue
        if num <= seq:
            if not x:
                path = []
            elif not path or top - msp != path[-1][1]:
                path.append([hex(prev), top - msp])
        if meta["system"] == "cpp" and x == 22 and prev == meta["wfi"]:
            idle.append(sum(meta["stacks"]["shared"]) - psp)
    return dict(**meta, **d, msp_changes=path, idle_irq=idle)


def report(root):
    path = root / "traces.zip"
    check(
        hashlib.sha256(path.read_bytes()).hexdigest()
        == (root / "sha256.txt").read_text().strip(),
        "digest",
    )
    results = {}
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None, "CRC")
        results["timeouts"] = [k for k in z.namelist() if k.startswith("timeouts/")]
        for v, role, cycles, n in CASES:
            name = f"{v}-{role}-{cycles}"
            elf = z.read(f"{v}-{role}.elf")
            runs = []
            for i in range(1, n + 1):
                base = f"{name}/{i}/"
                m = json.loads(z.read(base + "meta.json"))
                check((m["variant"], m["role"], m["cycles"]) == (v, role, cycles), base)
                check(hashlib.sha256(elf).hexdigest() == m["sha256"], base)
                d = details(m, z.read(base + "changes.bin"))
                if v == "cpp-fixed":
                    check(
                        d["idle_irq"] and set(d["idle_irq"]) == {40},
                        ("idle drift", base),
                    )
                    if cycles:
                        check(len(d["idle_irq"]) >= 2 * cycles, base)
                if v == "cpp":
                    check(
                        m["original"]
                        and d["idle_irq"] == list(range(40, 40 + 72 * cycles * 2, 72)),
                        ("baseline drift", base),
                    )
                if v == "rust":
                    check(d["kernel"] <= 96, ("MSP regression", base))
                runs.append(d)
            results[name] = runs
            print(
                name,
                [(r["kernel"], r["user"], r["joint"]) for r in runs],
                runs[0]["idle_irq"],
                runs[0]["msp_changes"],
                runs[0]["flash"],
                flush=True,
            )
    for role in ("monitor", "actuator", "gateway"):
        mid = results[f"rust-split-{role}-0"][0]
        for run in results[f"rust-{role}-0"]:
            check(run["kernel"] <= mid["kernel"] and run["peaks"] == mid["peaks"], role)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--collect", action="store_true")
    p.add_argument("--pack", action="store_true")
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--work", type=Path, default=WORK)
    a = p.parse_args()
    if a.collect:
        if not a.pack:
            p.error("--collect requires --pack and a fresh --out")
        if a.out.exists():
            raise FileExistsError(a.out)
        collect(a.work)
    if a.pack:
        pack(a.out, a.work)
    data = report(a.out)
    summary = a.out / "summary.json"
    if a.pack:
        summary.write_text(json.dumps(data, indent=2) + "\n")
    check(data == json.loads(summary.read_text()), "summary")
