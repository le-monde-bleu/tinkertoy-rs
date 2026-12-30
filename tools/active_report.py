"""Replay compressed SP changes without QEMU. All sizes are bytes."""

import argparse, csv, hashlib, io, json, struct, zipfile
from pathlib import Path

TABLE = {
    "monitor": {"cpp": (84, 208), "freertos": (112, 360), "zephyr": (176, 592)},
    "actuator": {"cpp": (88, 192), "freertos": (116, 412), "zephyr": (96, 584)},
    "gateway": {"cpp": (88, 1056), "freertos": (112, 1160), "zephyr": (96, 1456)},
}
SYSTEMS = ["cpp", "rust", "freertos", "zephyr"]
RECORD = struct.Struct("<Q6I")
DEFAULT = Path("results/2026-12-18-active")


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def replay(meta, raw):
    stacks = meta["stacks"]
    irq, n = stacks["irq"]
    top = irq + n
    users = {k: a + h for k, (a, h) in stacks.items() if k not in ("irq", "main")}
    table = [(stacks[k][0], end, k) for k, end in users.items()]
    lifecycle = meta.get("role") == "lifecycle"
    if lifecycle:
        # Leave spare slots outside the active map so a switch to one
        # fails the PSP validation rather than inflating the task count.
        users = {k: users[k] for k in ("parent", "child")}
        table = [row for row in table if row[2] in users]
    depth = {}
    peaks = {k: 0 for k in users}
    raw_max = peaks.copy()
    witness = {}
    started = 0
    kernel = joint = together = 0
    prev_seq = 0
    saves = 0
    save = meta["save"]
    last_psp = None
    name = None
    extra = 0
    counts = {}
    previous_exception = 0
    check(
        len(raw) == meta["records"] * 32 + 8
        and int.from_bytes(raw[-8:], "little") == meta["instructions"],
        "truncated trace",
    )
    for seq, prev, pc, sp, msp, psp, x in RECORD.iter_unpack(memoryview(raw)[:-8]):
        if seq <= prev_seq or x not in (0, 11, 14, 15, 22):
            raise ValueError((seq, x))
        prev_seq = seq
        if psp != last_psp:
            name = next((k for a, b, k in table if a < psp <= b), None)
            last_psp = psp
            extra = 0
        if not started:
            if x or sp != psp or name is None:
                continue
            started = seq
        if not (name and irq < msp <= top and sp == (msp if x else psp)):
            raise ValueError(
                ("unexpected register bank", seq, hex(sp), hex(msp), hex(psp), x)
            )
        if x != previous_exception and x:
            counts[str(x)] = counts.get(str(x), 0) + 1
        previous_exception = x
        if prev == save:
            # The STMDB is after MRS R0,PSP. R0 moves, PSP does not.
            check(x and pc == save + 4, ("software save", seq))
            extra = 32
            saves += 1
        if not x:
            extra = 0
        observed = users[name] - psp
        if observed > raw_max[name]:
            raw_max[name] = observed
        value = observed + extra
        if value >= stacks[name][1]:
            raise ValueError(("stack exhausted", name, seq))
        depth[name] = value
        if value > peaks[name]:
            peaks[name] = value
            witness[name] = [seq, hex(pc), x, extra]
        k = top - msp
        if k > kernel:
            kernel = k
            witness["irq"] = [seq, hex(pc), x, 0]
        # Suspended stacks retain their last saved depth. A stack is included only
        # once seen. Do not guess synthetic frames belonging to unstarted tasks.
        if len(depth) == len(users):
            current = sum(depth.values())
            if current > together:
                together = current
            if current + k > joint:
                joint = current + k
                witness["joint"] = [seq, hex(pc), x, k, depth.copy()]
    check(
        started
        and prev_seq <= meta["instructions"]
        and min(peaks.values()) > 0
        and joint > 0
        and kernel > 0,
        "incomplete trace",
    )
    check(
        (saves > 0) == (meta["system"] != "zephyr")
        and counts.get("11" if lifecycle or meta.get("role") in ("pipeline", "jobs", "sampler") else "22", 0) > 0,
        "missing IRQ or software saves",
    )
    user = sum(peaks.values())
    check(joint <= kernel + user and together <= user, "inconsistent totals")
    return dict(
        kernel=kernel,
        user=user,
        total=kernel + user,
        joint=joint,
        concurrent_user=together,
        raw_psp_sum=sum(raw_max.values()),
        raw_peaks=raw_max,
        peaks=peaks,
        first=started,
        exception_entries=counts,
        saves=saves,
        witness=witness,
    )


def sha(data):
    return hashlib.sha256(data).hexdigest()


def process(archive):
    lines = io.StringIO()
    w = csv.writer(lines, lineterminator="\n")
    w.writerow(
        [
            "role",
            "system",
            "run",
            "instructions",
            "records",
            "kernel",
            "user",
            "total",
            "joint",
            "concurrent_user",
            "raw_psp_sum",
            "paper_kernel",
            "paper_user",
            "paper_total",
            "delta_kernel",
            "delta_user",
            "delta_total",
        ]
    )
    results = {}
    for role, ref in TABLE.items():
        results[role] = {}
        for system in SYSTEMS:
            runs = []
            for trial in range(1, 4):
                base = f"{system}-{role}/{trial}"
                meta = json.loads(archive.read(base + ".json"))
                check((meta["system"], meta["role"]) == (system, role), base)
                # Store instruction deltas instead of the absolute index for compression.
                raw = bytearray(archive.read(base + ".bin"))
                index = 0
                for pos in range(0, len(raw) - 8, 32):
                    index += struct.unpack_from("<Q", raw, pos)[0]
                    struct.pack_into("<Q", raw, pos, index)
                check(sha(raw) == meta["trace_sha256"], base)
                m = replay(meta, raw)
                paper = list(ref.get(system, ref["cpp"]))
                paper.append(sum(paper))
                nums = [
                    m[k]
                    for k in (
                        "kernel",
                        "user",
                        "total",
                        "joint",
                        "concurrent_user",
                        "raw_psp_sum",
                    )
                ]
                w.writerow(
                    [
                        role,
                        system,
                        trial,
                        meta["instructions"],
                        meta["records"],
                        *nums,
                        *paper,
                        *[a - b for a, b in zip(nums, paper)],
                    ]
                )
                runs.append(dict(**meta, **m))
            check(len({r["sha256"] for r in runs}) == 1, "mixed ELFs")
            results[role][system] = runs
            print(
                role,
                system,
                [(r["kernel"], r["user"], r["joint"], r["raw_psp_sum"]) for r in runs],
                runs[0]["peaks"],
                flush=True,
            )
    return lines.getvalue(), json.dumps(results, indent=2) + "\n"


def package(source, dest):
    paths = json.loads(source.read_text())
    dest.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(
        dest / "execution.zip", "x", zipfile.ZIP_DEFLATED, compresslevel=6
    ) as z:
        for name, entries in paths.items():
            check(len(entries) == 3 and len(set(entries)) == 3, name)
            for i, folder in enumerate(entries, 1):
                p = source.parent / folder / name
                meta = json.loads((p / "meta.json").read_text())
                data = bytearray((p / "changes.bin").read_bytes())
                meta.update(trace_sha256=sha(data), source=folder)
                last = 0
                for pos in range(0, len(data) - 8, 32):
                    seq = struct.unpack_from("<Q", data, pos)[0]
                    struct.pack_into("<Q", data, pos, seq - last)
                    last = seq
                z.writestr(f"{name}/{i}.bin", data)
                z.writestr(f"{name}/{i}.json", json.dumps(meta))
                z.write(p / "end.regs", f"{name}/{i}.regs")
    (dest / "sha256.txt").write_text(sha((dest / "execution.zip").read_bytes()) + "\n")


def verify_experiment(root, results):
    selection = json.loads((root / "selection.json").read_text())
    for role, systems in results.items():
        for system, runs in systems.items():
            name = f"{system}-{role}"
            version = "ia32" if system in ("cpp", "rust") else "ports"
            prior = json.loads(
                (root.parent / f"2026-12-18-{version}" / "summary.json").read_text()
            )
            check([r["source"] for r in runs] == selection[name], name)
            check(
                all(
                    r["sha256"] == prior[system][role]["sha256"] and r["original"]
                    for r in runs
                ),
                name,
            )
            check(
                all(
                    r["icount"]
                    == (
                        "shift=5,sleep=off"
                        if role == "gateway"
                        else "shift=8,sleep=off"
                    )
                    for r in runs
                ),
                name,
            )
    with zipfile.ZipFile(root / "timeouts.zip") as failures:
        check(failures.testzip() is None, "timeout CRC")
        rows = list(csv.DictReader((root / "timeouts.csv").read_text().splitlines()))
        check(len(rows) == 7 and len(failures.namelist()) == 14, "timeout count")
        for row in rows:
            base = row["attempt"] + "/" + row["case"] + "/"
            check(row["attempt"] not in selection[row["case"]], "timeout selected")
            raw = failures.read(base + "changes.bin")
            regs = failures.read(base + "end.regs").decode()
            check(
                sha(raw) == row["trace_sha256"]
                and int.from_bytes(raw[-8:], "little") == int(row["instructions"]),
                base,
            )
            check(
                int.from_bytes(raw[-40:-32], "little") == int(row["last_change"]), base
            )
            for reg, key, mask in [("R15", "pc", 0xFFFFFFFF), ("XPSR", "ipsr", 511)]:
                check(
                    int(regs.split(reg + "=")[1][:8], 16) & mask == int(row[key], 0),
                    base,
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack", type=Path)
    p.add_argument("--out", type=Path, default=DEFAULT)
    a = p.parse_args()
    if a.pack:
        package(a.pack, a.out)
    path = a.out / "execution.zip"
    check(
        sha(path.read_bytes()) == (a.out / "sha256.txt").read_text().strip(),
        "archive hash",
    )
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None, "archive CRC")
        data = process(z)
    for name, text in zip(["comparison.csv", "summary.json"], data):
        f = a.out / name
        if a.pack:
            f.write_text(text, newline="\n")
        check(f.read_text() == text, name)
    if a.out == DEFAULT:
        verify_experiment(a.out, json.loads(data[1]))
    print("PASS: 36 instruction traces and Table VIII deltas")
