"""Archive or independently recompute the RTOS stack watermarks. Standard library only."""

import argparse, csv, hashlib, io, json, zipfile
from pathlib import Path

BASE = 0x20000000
DEFAULT = Path("results/2026-12-18-water")
STAGES = ("seed", "boot", "reset", "ready", "final")
FILES = [s + ".ram" for s in STAGES] + [
    "manifest.json",
    "probe.gdb",
    "debug.log",
    "final.regs",
]
APPS = {
    "monitor": ["input", "reader", "dry", "wet"],
    "actuator": ["input", "open", "empty", "close"],
    "gateway": ["input", "translator1", "translator2", "translator3"],
}


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def trials(pilot):
    for system in ("freertos", "zephyr"):
        for role in APPS:
            for trial in (0,) if pilot else (1, 2):
                for marker in (165, 90, 195):
                    name = f"{system}-{role}-{marker:02x}"
                    yield system, role, trial, marker, (
                        name if pilot else f"{name}-{trial}"
                    )


def water(data, marker):
    # Descending ARM stacks. Count the span down to the lowest modified byte.
    return len(data.lstrip(bytes([marker])))


def analyze(archive, pilot):
    reference = json.loads(Path("results/2026-12-18-ports/summary.json").read_text())
    rows = io.StringIO()
    writer = csv.writer(rows, lineterminator="\n")
    writer.writerow(
        [
            "system",
            "role",
            "trial",
            "marker",
            "stack",
            "address",
            "capacity",
            *STAGES,
            "peak",
            "untouched",
        ]
    )
    summary = {}
    for system, role, trial, marker, name in trials(pilot):

        def read(file):
            return archive.read(name + "/" + file)

        meta = json.loads(read("manifest.json"))
        if pilot:
            meta.setdefault("trial", 0)
        require(
            [meta[k] for k in ("system", "role", "trial", "marker")]
            == [system, role, trial, marker],
            name,
        )
        require(
            meta["original"] == (meta["sha256"] == reference[system][role]["sha256"]),
            name,
        )
        size = 8192 if system == "freertos" else 65536
        snapshots = [read(stage + ".ram") for stage in STAGES]
        require(all(len(s) == size for s in snapshots), name)
        regions = meta["regions"]
        capacities = dict.fromkeys(APPS[role], 1024)
        capacities.update(
            {"irq": 1024, "idle": 512}
            if system == "freertos"
            else {"irq": 2048, "idle": 256, "main": 1024}
        )
        require({k: v[1] for k, v in regions.items()} == capacities, name)
        group = summary.setdefault(system, {}).setdefault(
            role,
            dict(
                sha256=meta["sha256"],
                original=meta["original"],
                regions=regions,
                runs=[],
            ),
        )
        require(group["regions"] == regions and group["sha256"] == meta["sha256"], name)
        end = BASE
        peaks = {}
        for label, (addr, n) in sorted(regions.items(), key=lambda item: item[1][0]):
            require(
                end <= addr and addr + n <= BASE + size and addr % 4 == 0, (name, label)
            )
            end = addr + n
            values = [s[addr - BASE : end - BASE] for s in snapshots]
            marks = [water(v, marker) for v in values]
            seed, boot, reset, ready, final = marks
            if label == "irq":
                require(boot > 0 and reset == 0, (name, label, marks))
                peaks["irq_boot"] = boot
                peak = max(ready, final)
            else:
                require(seed == 0 and values[1] == values[2], (name, label, marks))
                peak = max(boot, ready, final)
            require(0 < peak < n and max(marks) < n, (name, label, marks))
            peaks[label] = peak
            writer.writerow(
                [
                    system,
                    role,
                    trial,
                    hex(marker),
                    label,
                    hex(addr),
                    n,
                    *marks,
                    peak,
                    n - peak,
                ]
            )
        peaks["app_sum"] = sum(peaks[k] for k in APPS[role])
        group["runs"].append(dict(trial=trial, marker=marker, **peaks))
    for groups in summary.values():
        for g in groups.values():
            g["ranges"] = {
                k: [min(r[k] for r in g["runs"]), max(r[k] for r in g["runs"])]
                for k in g["runs"][0]
                if k not in ("trial", "marker")
            }
    return rows.getvalue(), json.dumps(summary, indent=2) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--archive", type=Path, help="completed run directory to package"
    )
    parser.add_argument("--out", type=Path, default=DEFAULT)
    parser.add_argument(
        "--pilot", action="store_true", help="use the single preliminary series"
    )
    args = parser.parse_args()
    dest = args.out / "pilot" if args.pilot else args.out
    path = dest / "snapshots.zip"
    if args.archive:
        sources = [
            f"{name}/{file}"
            for *_, name in trials(args.pilot)
            for file in FILES
            if not (args.pilot and file == "debug.log")
        ]
        for rel in sources:
            require((args.archive / rel).is_file(), rel)
        dest.mkdir(parents=True, exist_ok=False)
        with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as z:
            for rel in sources:
                z.write(args.archive / rel, rel)
        (dest / "sha256.txt").write_text(
            hashlib.sha256(path.read_bytes()).hexdigest() + "\n"
        )
    require(
        hashlib.sha256(path.read_bytes()).hexdigest()
        == (dest / "sha256.txt").read_text().strip(),
        "snapshot digest",
    )
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None, "zip CRC")
        csv_data, json_data = analyze(z, args.pilot)
    for file, data in [("stacks.csv", csv_data), ("summary.json", json_data)]:
        if args.archive:
            (dest / file).write_text(data, encoding="utf8", newline="\n")
        require((dest / file).read_text(encoding="utf8") == data, file)
    for system, roles in json.loads(json_data).items():
        for role, result in roles.items():
            print(
                system,
                role,
                "original" if result["original"] else "rebuilt",
                result["ranges"],
            )
    count = len(list(trials(args.pilot)))
    print(
        f"PASS: {count} boots, {5*count} SRAM snapshots, {len(csv_data.splitlines())-1} stack observations"
    )


if __name__ == "__main__":
    main()
