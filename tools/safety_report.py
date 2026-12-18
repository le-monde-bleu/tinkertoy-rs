"""Offline size and stack comparison against 6defedb. No simulator needed."""

import io, sys, json, zipfile, hashlib, subprocess
from pathlib import Path
import uart_trials
from measure import report, ELFFile
from active_report import replay

out = Path("results/2026-12-18-safe")
base = Path("results/2026-12-18-acceptance")


def read(path):
    return json.loads(path.read_text())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pc(data):
    elf = ELFFile(io.BytesIO(data))
    assert elf.header["e_machine"] == "EM_386"
    segments = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
    return [sum(s[field] for s in segments) for field in ("p_filesz", "p_memsz")]


def main():
    subprocess.run(
        [sys.executable, "tools/round12/arm.py", "--offline", "--safe"],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    old = read(base / "accept-apps/apps.json")["rust"]
    new = read(out / "apps/apps.json")["rust"]
    before = read(base / "active-final/summary.json")
    results = {"arm": {}, "ia32": {}}
    with zipfile.ZipFile(out / "pc.zip") as z:
        for name in z.namelist():
            phase, filename = name.split("/")
            data = z.read(name)
            results["ia32"].setdefault(Path(filename).stem, {})[phase] = pc(data)
    assert read(out / "policies.json") == read(
        Path("results/2026-12-18-ia32-dynamic/policies.json")
    )
    with zipfile.ZipFile(out / "trace.zip") as z:
        selection = json.loads(z.read("selection.json"))
        for role, stats in new.items():
            image = out / "apps" / ("rust-" + role + ".elf")
            observed = report(image)
            with image.open("rb") as f:
                data = ELFFile(f).get_section_by_name(".data")
                observed["flash"] += data.data_size if data else 0
            assert all(stats[k] == v for k, v in observed.items())
            traces = []
            task = "rust-" + role
            for boot in selection[task]:
                root = f"{boot}/{task}/"
                meta = json.loads(z.read(root + "meta.json"))
                assert meta["sha256"] == stats["sha256"]
                m = replay(meta, z.read(root + "changes.bin"))
                traces.append([m["kernel"], m["user"]])
            assert len(traces) == 3 and all(k <= 96 for k, u in traces)
            baseline = [[m["kernel"], m["user"]] for m in before[role]["rust"]]
            results["arm"][role] = dict(
                before=old[role],
                after=stats,
                active_before=baseline,
                active_after=traces,
            )
    uart_trials.VERSIONS = ("rust",)
    rows = uart_trials.report(out / "uart")
    assert len(rows) == 20 and all(r["result"] == "pass" for r in rows)
    with zipfile.ZipFile(out / "uart/uart.zip") as z:
        for role in new:
            assert digest(z.read(f"rust-{role}.elf")) == new[role]["sha256"]
    path = out / "comparison.json"
    if "--write" in sys.argv:
        path.write_text(json.dumps(results, indent=2) + "\n")
    assert read(path) == results
    print(results["ia32"])
    for key, m in results["arm"].items():
        print(key, m["active_before"], m["active_after"])


if __name__ == "__main__":
    main()
