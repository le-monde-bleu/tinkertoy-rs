"""Repeat N19 and N20 ARM pair ELFs. Cross-build a matched IA-32 single-task pair."""

from pathlib import Path as P
import gzip, io, json, shutil, subprocess as sp, sys, tarfile, tempfile

sys.path.insert(0, "tools/n18")
from station import obs, board, sha

assert __debug__
root = P("results/open-assembly")
out = root / "n20"
baseline = "8facad23ac28fa5ece2712a185f614edd054432f"
rows = {}
for tag, checkout in zip(["n19", "n20"], map(P, sys.argv[1:]), strict=True):
    ref = json.loads(
        (
            root / "n19/arm-pair.json"
            if tag == "n19"
            else checkout / root / "n18/arm-pair.json"
        ).read_bytes()
    )
    src = checkout / "target/n18-arm-pair/monitor.elf"
    assert sha(src) == ref["sha"]
    work = P("target") / ("n20-repeat-" + tag)
    work.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(src, work / "monitor.elf")
    rows[tag] = []
    for i in range(3):
        meta = ref["meta"].copy()
        probe = obs.at.Trace(work, meta)
        with board.device(work.name, "monitor", probe=probe) as sock:
            sock.settimeout(35)
            board.receive(sock, bytes.fromhex(ref["serial"]))
        raw = probe.path.read_bytes()
        meta.update(
            records=len(raw) // 32, instructions=int.from_bytes(raw[-8:], "little")
        )
        assert obs.sequence(meta, raw) == ref["sequence"]
        active = obs.ar.replay(meta, raw)
        rows[tag].append(dict(meta=meta, active=active))
        (out / f"{tag}-repeat-{i}.gz").write_bytes(gzip.compress(raw, mtime=0))
        print(tag, i, active["joint"], flush=True)


def measure(elf):
    with elf.open("rb") as h:
        e = board.ELFFile(h)
        return dict(
            sections={
                s.name: s.data_size for s in e.iter_sections() if s["sh_flags"] & 2
            },
            functions={
                s.name: s["st_size"]
                for s in e.get_section_by_name(".symtab").iter_symbols()
                if s["st_info"]["type"] == "STT_FUNC"
            },
            sha=sha(elf),
        )


rows["same_path"] = {}
with tempfile.TemporaryDirectory(dir=P("target").resolve(), prefix="pair20-") as tmp:
    kit = P(tmp)
    stream = sp.check_output(
        [
            "git",
            "archive",
            baseline,
            "Cargo.toml",
            "Cargo.lock",
            "src",
            "assembly",
            "components",
            "platforms",
            "examples/n17/station",
            "board.ld",
            "firmware.ld",
        ]
    )
    with tarfile.open(fileobj=io.BytesIO(stream)) as t:
        t.extractall(kit, filter="data")
    project = kit / "examples/n17/station"
    for tag in ("n19", "n20"):
        if tag == "n20":
            for f in json.loads((out / "commands.json").read_bytes())["overlay"]:
                shutil.copyfile(f, kit / f)
        target = "i686-unknown-linux-gnu"
        sp.run(
            [
                "cargo",
                "build",
                "--frozen",
                "--release",
                "--features",
                "single",
                "--target",
                target,
                "--target-dir",
                kit / tag,
            ],
            cwd=project,
            check=True,
        )
        elf = kit / tag / target / "release/station"
        v = measure(elf)
        ref = json.loads((root / "n19/ia32-single.json").read_bytes())
        with board.pc("pipeline", elf) as sock:
            sock.settimeout(35)
            v["serial"] = board.receive(sock, bytes.fromhex(ref["serial"])).hex()
        rows["same_path"][tag] = v
        print(tag, v["sections"], flush=True)
(out / "recheck.json").write_text(
    json.dumps(rows, indent=2, sort_keys=True) + "\n", newline="\n"
)
