"""Separate monitored and uninstrumented cold boots. No concurrent timing runs."""

from build26 import OUT, Path, shutil, sys, json, tempfile, sha
import edge24 as e
from active_trace import Trace, DLL, build
from measure import layout, ELFFile
import struct, gzip, statistics, math, io, csv

ORDERS = ["BCDQE", "QEBCD", "EDCBQ"]
WORK = Path("target/matched26")


def sample(arch, case, i, mode):
    src = OUT / arch / case
    work = WORK / arch
    work.mkdir(parents=True, exist_ok=True)
    folder = src / f"{mode}{i}"
    folder.mkdir(exist_ok=True)
    log = []
    image = work / "monitor.elf"
    shutil.copyfile(src / image.name, image)
    base = e.stack(image, arch)
    probe = None
    if mode == "trace" and arch == "arm":
        probe = Trace(work, dict(role="monitor", save=0xFFFFFFFF))
        probe.icount = "shift=3,sleep=off"
        probe.startup_delay = 0.01
    try:
        with (
            e.device(str(work.relative_to("target")), "monitor", probe=probe)
            if arch == "arm"
            else e.pc("edge", image)
        ) as sock:
            sock.settimeout(15)
            e.receive(sock, e.message(0, base))
            e.drive(sock, base, 1024 if arch == "arm" else 4096, True, True, log)
    except Exception as err:
        with (OUT / "failures.jsonl").open("a", newline="\n") as f:
            print(json.dumps([arch, case, i, mode, repr(err), log]), file=f)
        raise
    if probe:
        (folder / "edges.gz").write_bytes(
            gzip.compress(probe.path.read_bytes(), mtime=0)
        )
        shutil.copyfile(probe.snapshot, folder / "monitor.ram")
        if i == 0:
            shutil.copyfile(probe.snapshot, src / "monitor.ram")
    (folder / "uart.json").write_text(json.dumps(log, indent=1) + "\n", newline="\n")
    print(arch, mode, i, case, len(log), flush=True)


def segments(raw):
    (total,) = struct.unpack_from("<Q", raw, len(raw) - 8)
    samples = {}
    active = prev = start = 0
    for count, _, pc, sp, msp, psp, mode in struct.iter_unpack("<Q6I", raw[:-8]):
        assert prev < count <= total
        prev = count
        if active != mode:
            if active:
                samples.setdefault(active, []).append(count - start)
            active, start = mode, count
    assert samples
    return total, samples


def stats(a):
    return [
        len(a),
        statistics.median(a),
        sorted(a)[math.ceil(0.95 * len(a)) - 1],
        max(a),
    ]


def summary(record):
    tables = {
        "resources": [
            "arch case boot file static_or_loaded msp psp reserved_msp reserved_psp total_guest fmt_bytes general_heap_B sha256".split()
        ],
        "time": ["arch case event n median_us p95_us max_us".split()],
        "irq": ["case boot exception n median_insn p95_insn max_insn".split()],
    }
    inputs = None
    with tempfile.TemporaryDirectory(dir="target") as t:
        for arch in e.ARCHES:
            for case in "BCDQE":
                src = OUT / arch / case
                assert (src / "system.toml").read_text() == Path(
                    "apps/edge/system.toml"
                ).read_text()
                image = src / "monitor.elf"
                local = Path(t) / "monitor.elf"
                shutil.copyfile(image, local)
                with image.open("rb") as f:
                    syms = ELFFile(f).get_section_by_name(".symtab")
                    fmt = sum(
                        {
                            (s["st_value"], s["st_size"]): s["st_size"]
                            for s in syms.iter_symbols()
                            if s["st_info"]["type"] == "STT_FUNC" and "3fmt" in s.name
                        }.values()
                    )
                    assert fmt == 0
                    assert not any(
                        s.name in ("malloc", "__rust_alloc", "_Znwj")
                        for s in syms.iter_symbols()
                    )
                samples = {k: [] for k in ["alarm", "write", "cancel", "all"]}
                for i in range(len(ORDERS)):
                    for mode in ["trace", "time"]:
                        folder = src / f"{mode}{i}"
                        log = json.loads((folder / "uart.json").read_bytes())
                        tx = [r["tx"] for r in log]
                        if inputs is None:
                            inputs = tx
                        assert inputs == tx
                        alarms = e.drive(
                            None,
                            e.stack(image, arch),
                            1024 if arch == "arm" else 4096,
                            True,
                            True,
                            log,
                        )
                        if mode == "time":
                            samples["alarm"] += alarms
                            for r in log:
                                samples["all"].append(r["us"])
                                if r["tx"][:2] in ("02", "06"):
                                    samples[
                                        "write" if r["tx"][:2] == "02" else "cancel"
                                    ].append(r["us"])
                            continue
                        meta = ["", "", ""]
                        if arch == "arm":
                            shutil.copyfile(
                                folder / "monitor.ram", local.with_suffix(".ram")
                            )
                            _, _, k, u = layout(image)
                            total, irqs = segments(
                                gzip.decompress((folder / "edges.gz").read_bytes())
                            )
                            meta = [k[1] - k[0], sum(y - x for x, y in u), total]
                            for irq, a in sorted(irqs.items()):
                                tables["irq"].append([case, i, irq, *stats(a)])
                        tables["resources"].append(
                            [
                                arch,
                                case,
                                i,
                                *e.measure(local, arch),
                                *meta,
                                fmt,
                                0,
                                sha(image),
                            ]
                        )
                for k, a in samples.items():
                    tables["time"].append([arch, case, k, *stats(a)])
    for name, rows in tables.items():
        out = io.StringIO()
        csv.writer(out, lineterminator="\n").writerows(rows)
        p = OUT / (name + ".csv")
        if record:
            p.write_text(out.getvalue(), newline="\n")
        assert p.read_text() == out.getvalue()


if __name__ == "__main__":
    assert __debug__
    if "--trace" in sys.argv or "--time" in sys.argv:
        mode = "time" if "--time" in sys.argv else "trace"
        if mode == "trace" and not DLL.exists():
            build()
        for arch in e.ARCHES:
            if "--arm" in sys.argv and arch != "arm":
                continue
            for i, order in enumerate(ORDERS):
                for case in order:
                    if (
                        "--resume" in sys.argv
                        and (OUT / arch / case / f"{mode}{i}/uart.json").exists()
                    ):
                        continue
                    sample(arch, case, i, mode)
    else:
        summary("--record" in sys.argv)
