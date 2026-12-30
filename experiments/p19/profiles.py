"""Additional ARM stack traces of the release payloads and Sampler code attribution."""

from common import *
import capstone as cs


def more(w):
    r.pin = pin
    r.prepare(w)
    for name in ["Cargo.toml", "Cargo.lock"]:
        shutil.copyfile(name, w / name)
    for folder in ("apps", "systems/sampler", "systems/mixed", "systems/workloads"):
        shutil.copytree(
            folder,
            w / folder,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("target"),
        )
    streams = []
    for name, pkg in [("water", "tt-irrigation"), ("work", "tt-workloads")]:
        sp.run(
            [
                "cargo",
                "build",
                "--frozen",
                "--release",
                "-p",
                pkg,
                "--features",
                "boot",
                "--bins",
                "--target",
                arm,
            ],
            cwd=w,
            env=r.env,
            check=True,
        )
        for row in r.read(dest / (name + ".json")):
            if row["target"] != arm:
                continue
            if name == "work":
                row.update(
                    variant="p9", rx=row["output"].encode().hex(), tx=[], fragments=[]
                )
            path = w / "target" / arm / "release" / row["role"]
            assert r.sha(path) == row["sha256"], row["role"]
            streams.append(row)
    r.write(w / "out/p9.json", dict(results=streams))
    report = (
        P("experiments/tools/active_report.py")
        .read_text()
        .replace('lifecycle = meta.get("role") == "lifecycle"', "lifecycle = False")
        .replace(
            '("pipeline", "jobs", "sampler")',
            '("pipeline", "jobs", "sampler","edge","thermal","lifecycle")',
        )
    )
    (w / "active_report.py").write_text(report)
    src = (
        P("experiments/p10/trace.py")
        .read_text()
        .replace('["experiments/tools", str(deps.parent', '[str(root),"experiments/tools", str(deps.parent')
        .replace(
            'take(16 if role == "monitor" else 8)',
            'take(len(rx) if not row["tx"] else (16 if role=="monitor" else 8))',
        )
        .replace(
            "    regions = {",
            """    if role in ("thermal","edge"):
        with image.open("rb") as f:
            section=m.ELFFile(f).get_section_by_name(".stacks")
            assert section["sh_size"]==2064
            start=section["sh_addr"]-m.BASE
        users=[(start+16,start+2064)]
    regions = {""",
        )
    )
    sp.run([sys.executable, "-B", "-", w], input=src.encode(), check=True)
    for row in streams:
        for ext in ("json", "gz"):
            shutil.copyfile(
                w / ("out/p9-" + row["role"] + "." + ext),
                dest / (row["role"] + "-sp." + ext),
            )


def breakdown(w):
    import sample

    sample.prepare(w)
    sample.machine(w, inspect_sampler)


def inspect_sampler(w, label):
    if label == "Manual":
        return
    sp.run(
        [
            "cargo",
            "build",
            "--frozen",
            "--release",
            "-p",
            "tt-sampler",
            "--features",
            "boot",
            "--bin",
            "sampler",
            "--target",
            arm,
        ],
        cwd=w,
        env=r.env,
        check=True,
    )
    path = w / "target" / arm / "release/sampler"
    row = next(
        row
        for row in r.read(dest / "sampler.json")
        if row["recipe"] == label and row["target"] == arm
    )
    assert r.sha(path) == row["sha256"]
    with path.open("rb") as f:
        elf = ELFFile(f)
        symbols = elf.get_section_by_name(".symtab")
        text = elf.get_section_by_name(".text")
        md = cs.Cs(cs.CS_ARCH_ARM, cs.CS_MODE_THUMB | cs.CS_MODE_MCLASS)
        spans = {}
        for s in symbols.iter_symbols():
            size = s["st_size"]
            if not size or s["st_info"]["type"] != "STT_FUNC":
                continue
            a = s["st_value"] & ~1
            offset = a - text["sh_addr"]
            if size < 44:
                continue
            prologue = [
                f"{i.mnemonic} {i.op_str}".strip()
                for i in md.disasm(text.data()[offset : offset + min(22, size)], a)
            ]
            spans[hex(a)] = [size, s.name, prologue]
        r.write(dest / (label + "-map.json"), spans)


if __name__ == "__main__":
    for job in sys.argv[1:] or ["more", "breakdown"]:
        with tempfile.TemporaryDirectory(prefix="tt-p19-profile-", dir=P.home()) as tmp:
            globals()[job](P(tmp) / "work")
